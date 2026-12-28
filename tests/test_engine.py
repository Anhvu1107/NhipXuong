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


def oracle(p):
    # Independent enumeration of all 2^4 assignments and 4! priority lists.
    # With one step per job and a regular objective, left-shift each lane.
    scores = []
    for seq in itertools.permutations(p.jobs):
        for route in itertools.product(p.machines, repeat=len(seq)):
            free = {"A": 0, "B": 0}
            cost = 0
            for job, m in zip(seq, route, strict=True):
                end = max(job.release, free[m]) + job.steps[0].times[m]
                cost += 10 * job.weight * max(0, end - job.due)
                free[m] = end
            scores.append(cost + max(free.values()))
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
    assert r.baseline == r.optimized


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
