import itertools
from random import Random

import pytest
from pydantic import ValidationError

from factory.audit import evaluate
from factory.domain import Incident, Job, Problem, Step, Task
from factory.engine import solve
from factory.samples import sample


def small(seed=10):
    rng = Random(seed)
    return Problem(
        name="Oracle",
        machines={"A": "A", "B": "B"},
        jobs=[
            Job(
                id=f"D{i}",
                name="S",
                weight=rng.randint(1, 3),
                release=rng.randint(0, 3),
                due=rng.randint(3, 11),
                steps=[Step(name="Cut", times={"A": rng.randint(2, 7), "B": rng.randint(2, 7)})],
            )
            for i in range(4)
        ],
    )


def oracle(p, lex=False):
    # Independent enumeration of all 2^4 assignments and 4! priority lists.
    # With one step per job and a regular objective, left-shift each lane.
    scores = []
    for seq in itertools.permutations(p.jobs):
        for route in itertools.product(p.machines, repeat=len(seq)):
            free = {"A": 0, "B": 0}
            cost = late = 0
            for job, m in zip(seq, route, strict=True):
                end = max(job.release, free[m]) + job.steps[0].times[m]
                cost += 10 * job.weight * max(0, end - job.due)
                free[m] = end
                late += end > job.due
            scores.append((late, cost + max(free.values())) if lex else cost + max(free.values()))
    return min(scores)


@pytest.mark.parametrize("seed", range(12))
def test_exact_against_enumeration(seed):
    p = small(seed)
    r = solve(p)
    assert r.status == "OPTIMAL"
    assert oracle(p) == r.optimized.metrics.cost == r.lower_bound


@pytest.mark.parametrize("seed", range(10, 17))
def test_reschedule(seed):
    p = sample(seed)
    r = solve(p, budget_ms=250)
    incident = Incident(machine="U1", at=90, duration=60)
    u = solve(p, r.optimized.tasks, incident, budget_ms=250)
    assert u.lower_bound <= u.optimized.metrics.cost <= u.baseline.metrics.cost
    for plan in [u.optimized, u.baseline]:
        assert evaluate(p, plan.tasks, r.optimized.tasks, incident) == plan
        for old in r.optimized.tasks:
            if old.start < 90:
                t = next(x for x in plan.tasks if x.key == old.key)
                assert (t.machine, t.start) == (old.machine, old.start)
                assert t.end == old.end + (60 if old.machine == "U1" and old.end > 90 else 0)


@pytest.mark.parametrize(("at", "expected"), [(0, (4, 14)), (5, (0, 14)), (10, (0, 10))])
def test_boundary(at, expected):
    p = Problem(
        name="Lô",
        machines={"A": "A"},
        jobs=[Job(id="J", name="J", due=35, steps=[Step(name="A", times={"A": 10})] * 2)],
    )
    r = solve(p)
    u = solve(p, r.optimized.tasks, Incident(machine="A", at=at, duration=4))
    first, last = u.optimized.tasks
    assert (first.start, first.end) == expected
    assert last.start == 14 and last.end == 24


def test_timeout_is_not_optimal():
    r = solve(sample(), budget_ms=0)
    assert r.status == "FALLBACK"
    assert r.optimized.metrics.cost == min(r.baseline.metrics.cost, r.spt.metrics.cost)
    assert r.late_first.status == "FALLBACK"
    assert all(x.status == "SKIPPED" for x in r.late_first.phases)


def test_invalid_problem():
    p = small().model_dump()
    p["jobs"][0]["steps"][0]["times"] = {"X": 30}
    with pytest.raises(ValidationError):
        Problem.model_validate(p)
    p = small().model_dump()
    p["jobs"][1]["id"] = p["jobs"][0]["id"]
    with pytest.raises(ValidationError):
        Problem.model_validate(p)


def test_checker_rejects_corruption():
    p = small()
    ts = solve(p).optimized.tasks
    for values in [ts[:-1], ts + ts[:1], [ts[0].model_copy(update={"end": 999}), *ts[1:]]]:
        with pytest.raises(ValueError):
            evaluate(p, values)
    clash = [
        Task(job=j.id, index=0, machine="A", start=4, end=4 + j.steps[0].times["A"]) for j in p.jobs
    ]
    with pytest.raises(ValueError, match="chồng"):
        evaluate(p, clash)
    with pytest.raises(ValueError):
        evaluate(p, ts, ts, Incident(machine=ts[0].machine, at=ts[0].start, duration=5))


def test_release_and_precedence():
    p = Problem(
        name="X",
        machines={"A": "A", "B": "B"},
        jobs=[
            Job(
                id="X",
                name="X",
                release=7,
                due=12,
                steps=[Step(name="A", times={"A": 3}), Step(name="B", times={"B": 2})],
            )
        ],
    )
    a, b = solve(p).optimized.tasks
    assert a.start == 7 and b.start == 10
    with pytest.raises(ValueError):
        evaluate(p, [a, b.model_copy(update={"start": 9, "end": 11})])
    with pytest.raises(ValueError):
        evaluate(p, [a.model_copy(update={"start": 6, "end": 9}), b])


@pytest.mark.parametrize("seed", range(12))
def test_two_phase_against_enumeration(seed):
    p = small(seed)
    r = solve(p, priority="late_jobs")
    m = r.optimized.metrics
    assert r.status == "OPTIMAL"
    assert (m.late_jobs, m.cost) == oracle(p, True)
    assert [x.bound for x in r.late_first.phases] == [m.late_jobs, m.cost]


@pytest.mark.parametrize(("due", "late"), [(7, 0), (6, 1)])
def test_due_edge(due, late):
    p = Problem(
        name="X",
        machines={"A": "A"},
        jobs=[Job(id="J", name="X", due=due, steps=[Step(name="A", times={"A": 7})])],
    )
    r = solve(p, priority="late_jobs")
    assert r.late_first.phases[0].bound == r.optimized.metrics.late_jobs == late


def test_tradeoff_no_weighted_cap():
    r = solve(sample(11, 5))
    assert r.late_first.plan.metrics.late_jobs == 1
    assert r.late_first.plan.metrics.cost > r.optimized.metrics.cost
    assert r.optimized.metrics.late_jobs == 3
    assert r.late_first.plan.metrics.tardiness == 75


def test_timeout_second_phase(monkeypatch):
    from factory import engine

    original = engine.cp.CpSolver.solve

    def solve_with_timeout(self, model):
        if model.proto.objective.vars and len(model.proto.objective.vars) > 4:
            self.parameters.max_time_in_seconds = 0
        return original(self, model)

    monkeypatch.setattr(engine.cp.CpSolver, "solve", solve_with_timeout)
    r = solve(small(), priority="late_jobs", compare=False)
    assert [p.status for p in r.late_first.phases] == ["OPTIMAL", "UNKNOWN"]
    assert r.status == "FEASIBLE"
    assert r.optimized.metrics.late_jobs == oracle(small(), True)[0]
