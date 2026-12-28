import pytest

from factory.audit import evaluate
from factory.calendar import Calendar
from factory.domain import Incident, Job, Maintenance, Problem, Step, Task, Window
from factory.engine import solve


def line():
    return Problem(
        name="Test",
        machines={"A": "A", "B": "B"},
        jobs=[
            Job(id=m, name="S", due=300, steps=[Step(name="S", times={m: 60})] * 3)
            for m in ("A", "B")
        ],
    )


def test_night_and_planned_stops():
    p = line()
    p.shifts = [Window(start=840, duration=480)]  # 22:00 to 06:00
    p.breaks = [Window(start=900, duration=30)]
    p.maintenance = [Maintenance(machine="A", at=975, duration=60)]
    r = solve(p)
    for plan in (r.optimized, r.late_first.plan, r.spt, r.baseline):
        for t in plan.tasks:
            assert 840 <= t.start < t.end <= 1320
            assert t.end <= 900 or t.start >= 930
            assert t.machine != "A" or t.end <= 975 or t.start >= 1035
    bad = [
        Task(job=t.job, index=t.index, start=0, end=60, machine=t.machine) if t.index == 0 else t
        for t in r.optimized.tasks
    ]
    with pytest.raises(ValueError):
        evaluate(p, bad)


def test_recurring_wrap_and_oversized():
    p = line()
    p.shifts = [Window(start=1380, duration=120)]
    r = solve(p)
    assert r.optimized.metrics.makespan == 1500
    p.shifts = [Window(start=0, duration=59)]
    with pytest.raises(ValueError):
        solve(p)


def test_overlapping_and_repeated_failures():
    p = line()
    parent = solve(p)
    events = []
    for m, at, d in [("A", 10, 30), ("B", 15, 20), ("A", 25, 20), ("A", 55, 20)]:
        e = Incident(machine=m, at=at, duration=d)
        r = solve(p, parent.optimized.tasks, e, history=tuple(events))
        for plan in [r.baseline, r.optimized, r.spt, r.repair, r.late_first.plan]:
            assert plan == evaluate(p, plan.tasks, parent.optimized.tasks, e, history=tuple(events))
        events.append(e)
        parent = r
    cal = Calendar(p, events)
    a, b = parent.optimized.tasks[:2]
    assert cal.segments(a) == [(0, 10), (45, 55), (75, 115)]
    assert cal.segments(b) == [(0, 15), (35, 80)]
    with pytest.raises(ValueError, match="thứ tự"):
        solve(
            p,
            parent.optimized.tasks,
            Incident(machine="B", at=30, duration=5),
            history=tuple(events),
        )


def test_pause_across_break():
    p = line()
    p.breaks = [Window(start=65, duration=20)]
    e = Incident(machine="A", at=45, duration=25)
    r = solve(p, solve(p).optimized.tasks, e)
    assert Calendar(p, [e]).segments(r.optimized.tasks[0]) == [(0, 45), (85, 100)]


def test_spt_and_preserve_order():
    from factory.samples import sample

    p = sample()
    root = solve(p)
    assert root.spt.tasks != root.baseline.tasks
    e = Incident(machine="C1", at=15, duration=90)
    r = solve(p, root.optimized.tasks, e, penalty=0)
    for m in p.machines:
        original = [t for t in root.optimized.tasks if t.machine == m]
        repaired = [t for t in r.repair.tasks if t.machine == m]
        assert [t.key for t in repaired] == [t.key for t in original]
        assert all(b.start >= a.start for a, b in zip(original, repaired, strict=True))
    q = r.optimized.metrics
    assert q.cost == 10 * q.weighted + q.makespan
