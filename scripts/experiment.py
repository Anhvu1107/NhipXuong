"""Paired synthetic experiments. Run with python -m scripts.experiment."""

import csv
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median

from factory.domain import Incident
from factory.engine import solve
from factory.samples import sample


def rows(budget):
    for count in (5, 8, 12):
        for seed in range(10, 20):
            p = sample(seed, count)
            run = solve(p, budget_ms=budget)
            for event in (False, True):
                if event:
                    run = solve(
                        p, run.optimized.tasks, Incident(machine="U1", at=90, duration=60), budget
                    )
                a, b = run.baseline.metrics, run.optimized.metrics
                yield {
                    "jobs": count,
                    "seed": seed,
                    "incident": int(event),
                    "budget_ms": budget,
                    "status": run.status,
                    "edd_cost": a.cost,
                    "plan_cost": b.cost,
                    "lower_bound": run.lower_bound,
                    "edd_late": a.late_jobs,
                    "plan_late": b.late_jobs,
                    "edd_delay": a.tardiness,
                    "plan_delay": b.tardiness,
                    "edd_end": a.makespan,
                    "plan_end": b.makespan,
                    "edd_changed": a.changes,
                    "plan_changed": b.changes,
                    "elapsed_ms": run.elapsed_ms,
                }


def main():
    ap = ArgumentParser()
    ap.add_argument(
        "--ms", type=int, default=1000, choices=range(100, 10001), metavar="MILLISECONDS"
    )
    ap.add_argument("--out", type=Path, default=Path("docs/experiment.csv"))
    args = ap.parse_args()
    data = list(rows(args.ms))
    with args.out.open("w", encoding="utf8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    for n in [5, 8, 12]:
        for incident in [0, 1]:
            part = [r for r in data if r["jobs"] == n and r["incident"] == incident]
            gain = median(100 * (1 - r["plan_cost"] / r["edd_cost"]) for r in part)
            print(
                n,
                incident,
                round(gain, 1),
                *[
                    sum(r[k] for r in part)
                    for k in ["edd_late", "plan_late", "edd_delay", "plan_delay"]
                ],
                Counter(r["status"] for r in part),
            )
    print(
        "More late jobs:",
        [(r["jobs"], r["seed"], r["incident"]) for r in data if r["plan_late"] > r["edd_late"]],
    )


if __name__ == "__main__":
    main()
