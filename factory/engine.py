"""A dispatch rule, a bounded CP-SAT search and a common feasibility checker."""

from time import perf_counter

from ortools.sat.python import cp_model as cp

from .audit import CHANGE_COST, LATE_COST, evaluate
from .domain import Incident, Problem, Result, Task


def _dispatch(p: Problem, fixed: dict, now: int, outage: Incident | None) -> list[Task]:
    # Non-delay EDD. The next free machine breaks ties by earliest completion.
    tasks = list(fixed.values())
    free = {m: now for m in p.machines}
    if outage:
        free[outage.machine] = outage.end
    ready = {j.id: max(now, j.release) for j in p.jobs}
    pos = dict.fromkeys(ready, 0)
    for t in tasks:
        free[t.machine] = max(free[t.machine], t.end)
        ready[t.job] = max(ready[t.job], t.end)
        pos[t.job] += 1
    while True:
        choices = []
        for j in p.jobs:
            i = pos[j.id]
            if i < len(j.steps):
                for m, duration in j.steps[i].times.items():
                    start = max(ready[j.id], free[m])
                    choices.append((start, j.due, -j.weight, start + duration, j.id, m))
        if not choices:
            return tasks
        s, _, _, e, job, m = min(choices)
        tasks.append(Task(job=job, index=pos[job], machine=m, start=s, end=e))
        pos[job] += 1
        ready[job] = free[m] = e


def solve(
    p: Problem,
    previous: list[Task] | None = None,
    outage: Incident | None = None,
    budget_ms: int = 1500,
) -> Result:
    started = perf_counter()
    if (previous is None) != (outage is None):
        raise ValueError("Cần cả lịch gốc và sự cố")
    old = {t.key: t for t in previous or []}
    fixed = {}
    now = 0
    if outage:
        if outage.machine not in p.machines:
            raise ValueError("Mã máy không có trong xưởng")
        if outage.at >= evaluate(p, previous).metrics.makespan:
            raise ValueError("Thời điểm dừng phải nằm trước lúc kết thúc lịch gốc")
        now = outage.at
        for key, t in old.items():
            if t.start < now:
                pause = outage.duration if t.machine == outage.machine and t.end > now else 0
                fixed[key] = t.model_copy(update={"end": t.end + pause})
    baseline = evaluate(p, _dispatch(p, fixed, now, outage), previous, outage)
    hints = {t.key: t for t in baseline.tasks}
    # Serialize all processing after the last release or repair for a safe horizon.
    horizon = max([outage.end if outage else 0] + [j.release for j in p.jobs])
    horizon += sum(max(s.times.values()) for j in p.jobs for s in j.steps)
    model = cp.CpModel()
    lanes = {m: [] for m in p.machines}
    variables = {}
    finishes, penalties, moved = [], [], []
    for j in p.jobs:
        ready = j.release
        for i, step in enumerate(j.steps):
            key = (j.id, i)
            if key in fixed:
                t = fixed[key]
                lanes[t.machine].append(
                    model.new_fixed_size_interval_var(t.start, t.end - t.start, "")
                )
                ready = t.end
                continue
            hint = hints[key]
            start = model.new_int_var(now, horizon, "")
            end = model.new_int_var(now, horizon, "")
            model.add(start >= ready)
            model.add_hint(start, hint.start)
            model.add_hint(end, hint.end)
            use = {}
            for m, d in step.times.items():
                use[m] = model.new_bool_var("")
                model.add_hint(use[m], int(m == hint.machine))
                lanes[m].append(model.new_optional_interval_var(start, d, end, use[m], ""))
                if outage and m == outage.machine:
                    model.add(start >= outage.end).only_enforce_if(use[m])
            model.add_exactly_one(use.values())
            if outage:
                ref = old[key]
                change = model.new_bool_var("")
                model.add(start == ref.start).only_enforce_if(~change)
                model.add(use[ref.machine] == 1).only_enforce_if(~change)
                # A positive cost forces change=0 when both match.
                moved.append(change)
                model.add_hint(change, int((ref.start, ref.machine) != (hint.start, hint.machine)))
            variables[key] = start, end, use
            ready = end
        late = model.new_int_var(0, horizon, "")
        model.add_max_equality(late, [0, ready - j.due])
        penalties.append(j.weight * late)
        finishes.append(ready)
    for intervals in lanes.values():
        model.add_no_overlap(intervals)
    span = model.new_int_var(0, horizon, "")
    model.add_max_equality(span, finishes)
    cost = LATE_COST * sum(penalties) + span + CHANGE_COST * sum(moved)
    model.add(cost <= baseline.metrics.cost)
    model.minimize(cost)
    solver = cp.CpSolver()
    solver.parameters.max_time_in_seconds = budget_ms / 1000
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 11
    status = solver.solve(model)
    plan = baseline
    if status in (cp.OPTIMAL, cp.FEASIBLE):
        tasks = list(fixed.values())
        for (job, i), (s, e, use) in variables.items():
            machine = next(m for m, b in use.items() if solver.value(b))
            tasks.append(
                Task(job=job, index=i, machine=machine, start=solver.value(s), end=solver.value(e))
            )
        plan = evaluate(p, tasks, previous, outage)
        label = "OPTIMAL" if status == cp.OPTIMAL else "FEASIBLE"
    elif status == cp.UNKNOWN:
        label = "FALLBACK"
    else:
        raise RuntimeError("Mô hình từ chối một lịch tham chiếu đã được kiểm tra")
    return Result(
        baseline=baseline,
        optimized=plan,
        status=label,
        lower_bound=int(solver.best_objective_bound),
        budget_ms=budget_ms,
        elapsed_ms=round((perf_counter() - started) * 1000),
    )
