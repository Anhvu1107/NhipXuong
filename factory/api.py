"""Local single-workstation API. Each run stores its full input and both plans."""

import csv
import io
import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from .calendar import Calendar
from .domain import Incident, Problem, Record, Result
from .engine import solve
from .journal import Decision, encode, replay
from .samples import sample

ROOT = Path(__file__).resolve().parents[1]


class Options(Record):
    budget_ms: int = Field(default=1500, ge=100, le=10000)
    priority: Literal["cost", "late_jobs"] = "cost"
    penalty: int = Field(default=15, ge=0, le=100)


class Request(Options):
    problem: Problem


class Disruption(Options):
    incident: Incident


class Run(Record):
    events: list[Incident] = Field(default_factory=list)
    id: str
    created: str
    problem: Problem
    parent: str | None
    incident: Incident | None
    result: Result


@contextmanager
def connect(db: Path):
    db.parent.mkdir(exist_ok=True, parents=True)
    conn = sqlite3.connect(db, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS runs(
              id TEXT PRIMARY KEY, created TEXT NOT NULL, name TEXT NOT NULL,
              parent TEXT REFERENCES runs(id), cost INTEGER NOT NULL, payload TEXT NOT NULL)""")
            conn.execute("""CREATE TABLE IF NOT EXISTS decisions(
                id TEXT PRIMARY KEY REFERENCES runs(id), delta TEXT NOT NULL)""")
            yield conn
    finally:
        conn.close()


def make_app(db: Path) -> FastAPI:
    api = FastAPI(title="Nhịp Xưởng", version="1.0.0")

    @api.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        err = exc.errors()[0]
        path = ".".join(str(x) for x in err["loc"][1:])
        return JSONResponse(status_code=422, content={"detail": f"{path} · {err['msg']}"})

    def save(
        p: Problem, options: Options, parent: Run | None = None, incident: Incident | None = None
    ):
        history = parent.events if parent else []
        if incident and any(x.at == incident.at and x.machine == incident.machine for x in history):
            raise HTTPException(409, "Sự cố trùng máy và thời điểm")
        if incident and history and incident.at < history[-1].at:
            raise HTTPException(409, "Sự cố đến sai thứ tự. Hãy mở phiên bản trước đó.")
        old = parent.result.optimized.tasks if parent else None
        try:
            result = solve(
                p,
                old,
                incident,
                options.budget_ms,
                history=tuple(history),
                priority=options.priority,
                penalty=options.penalty,
            )
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        r = Run(
            id=uuid4().hex,
            created=datetime.now(UTC).isoformat(),
            problem=p,
            events=history + ([incident] if incident else []),
            parent=parent.id if parent else None,
            incident=incident,
            result=result,
        )
        with connect(db) as c:
            c.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?)",
                (
                    r.id,
                    r.created,
                    p.name,
                    r.parent,
                    r.result.optimized.metrics.cost,
                    r.model_dump_json(),
                ),
            )
            log = encode(old or [], result.optimized.tasks, incident, options.penalty)
            c.execute("INSERT INTO decisions VALUES (?,?)", (r.id, log.model_dump_json()))
        return r

    @api.get("/api/study.csv")
    def study():
        return Response(
            (ROOT / "docs/study.csv").read_bytes(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="study.csv"'},
        )

    @api.get("/api/example")
    def example() -> Problem:
        return sample()

    @api.post("/api/validate")
    def validate(problem: Problem) -> Problem:
        return problem

    @api.post("/api/runs", status_code=201)
    def create(req: Request) -> Run:
        return save(req.problem, req)

    @api.get("/api/runs")
    def history(limit: int = 50, offset: int = 0):
        with connect(db) as c:
            rows = c.execute(
                """SELECT id,created,name,parent,cost FROM runs
                ORDER BY rowid DESC LIMIT ? OFFSET ?""",
                (min(100, max(1, limit)), max(0, offset)),
            )
            return [dict(row) for row in rows]

    @api.get("/api/runs/{run_id}")
    def load(run_id: str) -> Run:
        with connect(db) as c:
            row = c.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy lịch")
        r = Run.model_validate_json(row[0])
        if r.incident and not r.events:
            r.events = [r.incident]  # pre-1.0 had at most one outage
        return r

    @api.post("/api/runs/{run_id}/incident", status_code=201)
    def reschedule(run_id: str, req: Disruption) -> Run:
        parent = load(run_id)
        return save(parent.problem, req, parent, req.incident)

    @api.get("/api/runs/{run_id}/replay")
    def recover(run_id: str):
        leaf = load(run_id)
        with connect(db) as c:
            rows = c.execute(
                """WITH RECURSIVE chain AS (
                SELECT id, parent, payload, 0 AS depth FROM runs WHERE id=?
                UNION ALL SELECT r.id,r.parent,r.payload,t.depth+1
                    FROM runs r JOIN chain t ON r.id=t.parent)
                SELECT chain.*,d.delta FROM chain LEFT JOIN decisions d USING(id)
                ORDER BY depth DESC""",
                (run_id,),
            ).fetchall()
        journal = []
        before = []
        for row in rows:
            if row["delta"]:
                journal.append(Decision.model_validate_json(row["delta"]))
            else:
                prior = Run.model_validate_json(row["payload"])
                journal.append(
                    encode(
                        before, prior.result.optimized.tasks, prior.incident, prior.result.penalty
                    )
                )
                before = prior.result.optimized.tasks
        try:
            plans = replay(leaf.problem, journal)
        except ValueError as exc:
            raise HTTPException(409, "Không thể phát lại nhật ký") from exc
        if plans[-1].tasks != leaf.result.optimized.tasks:
            raise HTTPException(409, "Lịch khôi phục không khớp bản lưu")
        return {
            "verified": True,
            "plan": plans[-1],
            "steps": [
                {
                    "id": row["id"],
                    "incident": entry.incident,
                    "changes": len(entry.changes),
                    "metrics": plan.metrics,
                }
                for row, entry, plan in zip(rows, journal, plans, strict=True)
            ],
        }

    @api.get("/api/runs/{run_id}/schedule.csv")
    def export(
        run_id: str,
        baseline: bool = False,
        policy: Literal["selected", "edd", "spt", "repair", "cost", "late_jobs"] = "selected",
    ):
        r = load(run_id)
        result = r.result
        tag = "edd" if baseline else policy
        plan = {
            "edd": result.baseline,
            "spt": result.spt,
            "repair": result.repair,
            "selected": result.optimized,
            "cost": result.weighted_search.plan if result.weighted_search else result.optimized,
            "late_jobs": result.late_first.plan if result.late_first else None,
        }[tag]
        if not plan:
            raise HTTPException(422, "Lịch không có phương án này")
        jobs = {j.id: j for j in r.problem.jobs}
        cal = Calendar(r.problem, r.events, plan.metrics.makespan)
        buf = io.StringIO(newline="")
        writer = csv.writer(buf)
        writer.writerow(
            ["job", "step", "machine", "start_min", "end_min", "active_min", "due_min", "weight"]
        )
        for t in plan.tasks:
            job = jobs[t.job]
            for start, end in cal.segments(t):
                writer.writerow(
                    [t.job, t.index + 1, t.machine, start, end, end - start, job.due, job.weight]
                )
        return Response(
            buf.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{tag}-{r.id[:8]}.csv"'},
        )

    if (ROOT / "web/dist").is_dir():
        api.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="web")
    return api


app = make_app(Path(os.environ.get("NHIP_DB", ROOT / "data" / "history.sqlite3")))
