"""Paired policy comparison on frozen synthetic histories, never on customer data."""

import csv
import json
from argparse import ArgumentParser
from pathlib import Path
from random import Random

from factory.audit import evaluate
from factory.domain import Incident, Task
from factory.engine import solve
from factory.samples import sample

PENALTIES = (0, 5, 15, 50, 100)
FIXTURES = Path("examples/decisions.json")


def freeze():
    data = []
    for size in (5, 8, 12):
        for seed in range(30, 38):
            p = sample(seed, size)
            e = Incident(machine="U1" if seed % 2 else "C1", at=90 if seed % 2 else 60, duration=60)
            root = solve(p, budget_ms=1000, compare=False)
            data.append(
                {
                    "seed": seed,
                    "size": size,
                    "event": e.model_dump(),
                    "tasks": [t.model_dump() for t in root.optimized.tasks],
                }
            )
    FIXTURES.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf8")


def execute(p, plan, parent, e, seed):
    """Synthetic duration errors, same latent multiplier per step across policies.
    Only future work deviates. Preserve machine orders and planned start lower bounds.
    The study fixtures have one outage and no planned closures.
    """
    assert not (p.shifts or p.breaks or p.maintenance)
    actual = p.model_copy(deep=True)
    factors = Random(seed + 2000)
    variations = {
        (j.id, i): factors.randint(80, 120) for j in actual.jobs for i in range(len(j.steps))
    }
    ready = {j.id: j.release for j in actual.jobs}
    free = dict.fromkeys(p.machines, 0)
    free[e.machine] = e.end
    jobs = {j.id: j for j in actual.jobs}
    simulated = []
    errors = []
    for t in sorted(plan.tasks, key=lambda t: t.start):
        if t.start < e.at:
            new = t
        else:
            start = max(t.start, ready[t.job], free[t.machine])
            times = jobs[t.job].steps[t.index].times
            nominal = times[t.machine]
            duration = max(1, round(nominal * variations[t.key] / 100))
            times[t.machine] = duration
            errors.append(duration - nominal)
            new = t.model_copy(update={"start": start, "end": start + duration})
        simulated.append(new)
        ready[t.job] = new.end
        free[t.machine] = max(free[t.machine], new.end)
    m = evaluate(actual, simulated, parent, e).metrics
    return {
        "sim_late": m.late_jobs,
        "sim_tardiness": m.tardiness,
        "duration_n": len(errors),
        "abs_error": sum(abs(err) for err in errors),
        "signed_error": sum(errors),
    }


def rows(data, ms):
    for case in data:
        p = sample(case["seed"], case["size"])
        parent = [Task.model_validate(t) for t in case["tasks"]]
        e = Incident.model_validate(case["event"])
        evaluate(p, parent)
        for penalty in PENALTIES:
            r = solve(p, parent, e, ms, penalty=penalty, compare=penalty == 15)
            policies = {"cost": r.optimized}
            if penalty == 15:
                policies.update(
                    edd=r.baseline, spt=r.spt, repair=r.repair, late_jobs=r.late_first.plan
                )
            for name, plan in policies.items():
                assert evaluate(p, plan.tasks, parent, e, penalty=penalty) == plan
                search = {"late_jobs": r.late_first, "cost": r.weighted_search}.get(name)
                phases = search.phases if search else []
                gap = ""
                if (
                    search
                    and (name == "cost" or phases[0].status == "OPTIMAL")
                    and phases[-1].status in ("OPTIMAL", "FEASIBLE")
                ):
                    gap = round(100 * (1 - phases[-1].bound / plan.metrics.cost), 3)
                yield {
                    "size": case["size"],
                    "seed": case["seed"],
                    "machine": e.machine,
                    "at": e.at,
                    "penalty": penalty,
                    "policy": name,
                    "budget_ms": ms,
                    "status": search.status if search else "RULE",
                    "phase1": phases[0].status if phases else "",
                    "phase2": phases[1].status if len(phases) == 2 else "",
                    "bound1": phases[0].bound if phases else "",
                    "bound2": phases[1].bound if len(phases) == 2 else "",
                    "gap_pct": gap,
                    "policy_ms": r.elapsed_by_policy[name],
                    "elapsed_ms": r.elapsed_ms,
                    **plan.metrics.model_dump(),
                    **execute(p, plan, parent, e, case["seed"]),
                }


def main():
    parser = ArgumentParser()
    parser.add_argument(
        "--freeze", action="store_true", help="Regenerate reference schedules before running"
    )
    parser.add_argument(
        "--ms", type=int, default=1000, choices=range(100, 10001), metavar="MILLISECONDS"
    )
    parser.add_argument("--out", type=Path, default=Path("results.csv"))
    args = parser.parse_args()
    if args.freeze:
        freeze()
    data = json.loads(FIXTURES.read_text(encoding="utf8"))
    results = list(rows(data, args.ms))
    with args.out.open("w", encoding="utf8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print(f"{len(results)} verified plans across {len(data)} histories")


if __name__ == "__main__":
    main()
