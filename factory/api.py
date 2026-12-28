"""Local single-workstation API. Each run stores its full input and both plans."""

import csv
import io
import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from .domain import Incident, Problem, Record, Result
from .engine import solve
from .samples import sample

ROOT = Path(__file__).resolve().parents[1]


class Request(Record):
    problem: Problem
    budget_ms: int = Field(default=1500, ge=100, le=10000)


class Disruption(Record):
    incident: Incident
    budget_ms: int = Field(default=1500, ge=100, le=10000)


class Run(Record):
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
            yield conn
    finally:
        conn.close()


def make_app(db: Path) -> FastAPI:
    api = FastAPI(title="Nhịp Xưởng", version="0.1.0")

    @api.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        err = exc.errors()[0]
        path = ".".join(str(x) for x in err["loc"][1:])
        return JSONResponse(status_code=422, content={"detail": f"{path} · {err['msg']}"})

    def save(p: Problem, ms: int, parent: Run | None = None, incident: Incident | None = None):
        try:
            result = solve(p, parent.result.optimized.tasks if parent else None, incident, ms)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        r = Run(
            id=uuid4().hex,
            created=datetime.now(UTC).isoformat(),
            problem=p,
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
        return r

    @api.get("/api/example")
    def example() -> Problem:
        return sample()

    @api.post("/api/validate")
    def validate(problem: Problem) -> Problem:
        return problem

    @api.post("/api/runs", status_code=201)
    def create(req: Request) -> Run:
        return save(req.problem, req.budget_ms)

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
        return Run.model_validate_json(row[0])

    @api.post("/api/runs/{run_id}/incident", status_code=201)
    def reschedule(run_id: str, req: Disruption) -> Run:
        parent = load(run_id)
        if parent.incident:
            raise HTTPException(409, "Mỗi nhánh hỗ trợ một sự cố. Hãy mở lịch gốc.")
        return save(parent.problem, req.budget_ms, parent, req.incident)

    @api.get("/api/runs/{run_id}/schedule.csv")
    def export(run_id: str, baseline: bool = False):
        r = load(run_id)
        plan = r.result.baseline if baseline else r.result.optimized
        jobs = {j.id: j for j in r.problem.jobs}
        event = r.incident
        buf = io.StringIO(newline="")
        writer = csv.writer(buf)
        writer.writerow(
            ["job", "step", "machine", "start_min", "end_min", "active_min", "due_min", "weight"]
        )
        for t in plan.tasks:
            job = jobs[t.job]
            segments = [(t.start, t.end)]
            if event and event.machine == t.machine and t.start < event.at < t.end:
                segments = [(t.start, event.at), (event.end, t.end)]
            for start, end in segments:
                writer.writerow(
                    [t.job, t.index + 1, t.machine, start, end, end - start, job.due, job.weight]
                )
        tag = "edd" if baseline else "plan"
        return Response(
            buf.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{tag}-{r.id[:8]}.csv"'},
        )

    if (ROOT / "web/dist").is_dir():
        api.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="web")
    return api


app = make_app(Path(os.environ.get("NHIP_DB", ROOT / "data" / "history.sqlite3")))
