"""Flexible job shop with EDD, SPT, right-shift repair and two CP-SAT objectives."""

from time import perf_counter

from ortools.sat.python import cp_model as cp

from .audit import CHANGE_COST, LATE_COST, evaluate
from .calendar import Calendar
from .domain import Incident, Phase, Problem, Result, Search, Task


def dispatch(p: Problem, fixed: dict, now: int, cal: Calendar, rule: str) -> list[Task]:
    tasks = list(fixed.values())
    free = dict.fromkeys(p.machines, now)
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
            if i >= len(j.steps):
                continue
            for m, duration in j.steps[i].times.items():
                s = cal.next_start(m, duration, max(ready[j.id], free[m]))
                if s is not None:
                    rank = (
                        (j.due, -j.weight, duration)
                        if rule == "edd"
                        else (duration, j.due, -j.weight)
                    )
                    choices.append((s, rank, j.id, m, duration))
        if not choices:
            if any(pos[j.id] != len(j.steps) for j in p.jobs):
                raise ValueError("Có công đoạn dài hơn mọi khung làm việc trên các máy phù hợp")
            return tasks
        s, _, job, m, d = min(choices)
        tasks.append(Task(job=job, index=pos[job], machine=m, start=s, end=s + d))
        pos[job] += 1
        ready[job] = free[m] = s + d


def repair(p: Problem, previous: list[Task], fixed: dict, cal: Calendar) -> list[Task]:
    """Right-shift in the parent's topological order, never pull any task forward."""
    tasks = []
    free = dict.fromkeys(p.machines, 0)
    ready = {j.id: j.release for j in p.jobs}
    for t in sorted(previous, key=lambda t: t.start):
        if t.key in fixed:
            u = fixed[t.key]
        else:
            d = t.end - t.start
            s = cal.next_start(t.machine, d, max(t.start, ready[t.job], free[t.machine]))
            if s is None:
                raise ValueError("Không thể giữ thứ tự lịch cũ")
            u = t.model_copy(update={"start": s, "end": s + d})
        tasks.append(u)
        free[t.machine] = ready[t.job] = u.end
    return tasks


def _search(p, cal, now, old, fixed, penalty, candidates, check, budget_ms, lex) -> Search:
    def rank(plan):
        m = plan.metrics
        return (m.late_jobs if lex else 0, m.cost)

    best = min(candidates, key=rank)
    hints = {t.key: t for t in best.tasks}
    horizon = cal.horizon
    model = cp.CpModel()
    lanes = {m: [] for m in p.machines}
    variables = {}
    finishes, penalties, moved, flags = [], [], [], []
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
                ranges = cal.starts(m, d)
                if not ranges:
                    continue
                use[m] = model.new_bool_var("")
                model.add_hint(use[m], int(m == hint.machine))
                lanes[m].append(model.new_optional_interval_var(start, d, end, use[m], ""))
                if cal.blocked[m]:
                    model.add_linear_expression_in_domain(
                        start, cp.Domain.from_intervals(ranges)
                    ).only_enforce_if(use[m])
            model.add_exactly_one(use.values())
            if old and penalty:
                ref = old[key]
                change = model.new_bool_var("")
                model.add(start == ref.start).only_enforce_if(~change)
                model.add(use[ref.machine] == 1).only_enforce_if(~change)
                moved.append(change)
                model.add_hint(change, int((ref.start, ref.machine) != (hint.start, hint.machine)))
            variables[key] = start, end, use
            ready = end
        late = model.new_int_var(0, horizon, "")
        model.add_max_equality(late, [0, ready - j.due])
        if lex:
            flag = model.new_bool_var("")
            model.add(late >= 1).only_enforce_if(flag)
            model.add(late == 0).only_enforce_if(~flag)
            flags.append(flag)
        penalties.append(j.weight * late)
        finishes.append(ready)
    for intervals in lanes.values():
        model.add_no_overlap(intervals)
    span = model.new_int_var(0, horizon, "")
    model.add_max_equality(span, finishes)
    cost = LATE_COST * sum(penalties) + span + penalty * sum(moved)
    if lex:
        model.add(sum(flags) <= best.metrics.late_jobs)
    else:
        model.add(cost <= best.metrics.cost)
    phases = []
    found = False
    deadline = perf_counter() + budget_ms / 1000
    for name in ["late_jobs", "cost"] if lex else ["cost"]:
        if phases and phases[-1].status != "OPTIMAL" or perf_counter() >= deadline:
            phases.append(Phase(objective=name, status="SKIPPED", bound=0, elapsed_ms=0))
            continue
        model.minimize(cost if name == "cost" else sum(flags))
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 11
        tick = perf_counter()
        solver.parameters.max_time_in_seconds = max(0, deadline - tick)
        status = solver.solve(model)
        phases.append(
            Phase(
                objective=name,
                status=solver.status_name(status),
                bound=int(solver.best_objective_bound),
                elapsed_ms=round((perf_counter() - tick) * 1000),
            )
        )
        if status == cp.UNKNOWN:
            continue
        if status not in (cp.OPTIMAL, cp.FEASIBLE):
            raise RuntimeError("Mô hình đã loại lịch gợi ý hợp lệ")
        found = True
        tasks = list(fixed.values())
        for (job, i), (s, e, use) in variables.items():
            machine = next(m for m, b in use.items() if solver.value(b))
            tasks.append(
                Task(job=job, index=i, machine=machine, start=solver.value(s), end=solver.value(e))
            )
        candidate = check(tasks)
        if rank(candidate) <= rank(best):
            best = candidate
        if name == "late_jobs" and status == cp.OPTIMAL:
            model.add(sum(flags) == best.metrics.late_jobs)
            model.add(cost <= best.metrics.cost)
            model.clear_hints()
            for t in best.tasks:
                if t.key in fixed:
                    continue
                s, e, use = variables[t.key]
                model.add_hint(s, t.start)
                model.add_hint(e, t.end)
                for m, b in use.items():
                    model.add_hint(b, int(t.machine == m))
    label = (
        "OPTIMAL"
        if all(x.status == "OPTIMAL" for x in phases)
        else "FEASIBLE"
        if found
        else "FALLBACK"
    )
    return Search(plan=best, status=label, phases=phases)


def solve(
    p: Problem,
    previous: list[Task] | None = None,
    outage: Incident | None = None,
    budget_ms: int = 1500,
    *,
    history: tuple[Incident, ...] = (),
    penalty: int = CHANGE_COST,
    priority: str = "cost",
    compare: bool = True,
) -> Result:
    started = perf_counter()
    if (previous is None) != (outage is None) or (history and not outage):
        raise ValueError("Cần cả lịch gốc và sự cố")
    if not 0 <= penalty <= 100 or priority not in ("cost", "late_jobs"):
        raise ValueError("Cấu hình tối ưu không hợp lệ")
    old = {t.key: t for t in previous or []}
    fixed = {}
    now = 0
    last = 0
    if outage:
        if history and (
            outage.at < history[-1].at
            or any(e.at == outage.at and e.machine == outage.machine for e in history)
        ):
            raise ValueError("Sự cố đến sai thứ tự hoặc trùng máy và thời điểm")
        last = evaluate(p, previous, history=history).metrics.makespan
        if outage.at >= last:
            raise ValueError("Thời điểm dừng phải nằm trước lúc kết thúc lịch cha")
        now = outage.at
    cal = Calendar(p, [*history, *([outage] if outage else [])], last)
    for j in p.jobs:
        for i, step in enumerate(j.steps):
            t = old.get((j.id, i))
            if t and t.start < now:
                fixed[t.key] = cal.resume(t, step.times[t.machine])

    def check(tasks):
        return evaluate(p, tasks, previous, outage, history=history, penalty=penalty)

    timings = {}

    def timed(key, fn):
        tick = perf_counter()
        value = fn()
        timings[key] = round((perf_counter() - tick) * 1000, 4)
        return value

    baseline = timed("edd", lambda: check(dispatch(p, fixed, now, cal, "edd")))
    spt = timed("spt", lambda: check(dispatch(p, fixed, now, cal, "spt")))
    shifted = timed("repair", lambda: check(repair(p, previous, fixed, cal))) if previous else None
    candidates = [baseline, spt] + ([shifted] if shifted else [])

    def search(lex):
        return _search(p, cal, now, old, fixed, penalty, candidates, check, budget_ms, lex)

    weighted = timed("cost", lambda: search(False)) if compare or priority == "cost" else None
    first = timed("late_jobs", lambda: search(True)) if compare or priority == "late_jobs" else None
    picked = first if priority == "late_jobs" else weighted
    return Result(
        baseline=baseline,
        spt=spt,
        repair=shifted,
        weighted_search=weighted,
        late_first=first,
        priority=priority,
        penalty=penalty,
        optimized=picked.plan,
        status=picked.status,
        lower_bound=picked.phases[-1].bound,
        elapsed_by_policy=timings,
        budget_ms=budget_ms,
        elapsed_ms=round((perf_counter() - started) * 1000),
    )
