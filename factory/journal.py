"""Fold dispatch deltas without depending on solver speed or tie breaking."""

from .audit import evaluate
from .calendar import Calendar
from .domain import Code, Incident, Plan, Problem, Record, Task


class Assignment(Record):
    job: Code
    index: int
    machine: Code
    start: int


class Decision(Record):
    incident: Incident | None
    penalty: int
    changes: list[Assignment]


def encode(old: list[Task], new: list[Task], incident: Incident | None, penalty: int) -> Decision:
    before = {t.key: (t.machine, t.start) for t in old}
    changed = [
        Assignment(job=t.job, index=t.index, machine=t.machine, start=t.start)
        for t in new
        if before.get(t.key) != (t.machine, t.start)
    ]
    return Decision(incident=incident, penalty=penalty, changes=changed)


def replay(p: Problem, log: list[Decision]) -> list[Plan]:
    if not log or log[0].incident:
        raise ValueError("Thiếu lịch ban đầu")
    times = {(j.id, i): step.times for j in p.jobs for i, step in enumerate(j.steps)}
    assignment = {}
    plans = []
    events = []
    for entry in log:
        e = entry.incident
        previous = plans[-1].tasks if plans else None
        if previous and (
            not e
            or e.at >= plans[-1].metrics.makespan
            or (events and e.at < events[-1].at)
            or any(x.at == e.at and x.machine == e.machine for x in events)
        ):
            raise ValueError("Sai thứ tự sự cố")
        for a in entry.changes:
            key = a.job, a.index
            if key not in times or a.machine not in times[key]:
                raise ValueError("Sai nhật ký máy")
            assignment[key] = a
        cal = Calendar(
            p, events + ([e] if e else []), max([a.start for a in assignment.values()], default=0)
        )
        tasks = []
        for key, a in assignment.items():
            d = times[key][a.machine]
            t = Task(job=a.job, index=a.index, machine=a.machine, start=a.start, end=a.start + d)
            tasks.append(cal.resume(t, d) if e and a.start < e.at else t)
        plans.append(evaluate(p, tasks, previous, e, history=tuple(events), penalty=entry.penalty))
        if e:
            events.append(e)
    return plans
