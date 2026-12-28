"""Evaluate a schedule and reject infeasible plans without calling OR-Tools."""

import itertools

from .domain import Incident, Metrics, Plan, Problem, Task

LATE_COST = 10
CHANGE_COST = 15


def evaluate(
    problem: Problem,
    tasks: list[Task],
    previous: list[Task] | None = None,
    incident: Incident | None = None,
) -> Plan:
    if (incident is None) != (previous is None):
        raise ValueError("Cần lịch gốc kèm sự cố")
    old = {t.key: t for t in previous or []}
    by_key = {t.key: t for t in tasks}
    expected = {(j.id, i) for j in problem.jobs for i in range(len(j.steps))}
    if len(tasks) != len(expected) or by_key.keys() != expected:
        raise ValueError("Thiếu, thừa hoặc trùng công đoạn")
    if incident and old.keys() != expected:
        raise ValueError("Lịch gốc không tương thích")
    lanes: dict[str, list[Task]] = {m: [] for m in problem.machines}
    changes = late_jobs = tardiness = weighted = 0
    for job in problem.jobs:
        ready = job.release
        for i, step in enumerate(job.steps):
            t = by_key[job.id, i]
            if t.start < ready or t.machine not in step.times:
                raise ValueError("Vi phạm thứ tự, thời gian phát hành hoặc sai máy")
            processing = t.end - t.start
            if incident:
                ref = old[t.key]
                if ref.start < incident.at:
                    interrupted = ref.machine == incident.machine and ref.end > incident.at
                    expected_end = ref.end + (incident.duration if interrupted else 0)
                    if (t.start, t.machine, t.end) != (ref.start, ref.machine, expected_end):
                        raise ValueError("Làm thay đổi phần đã sản xuất")
                    if interrupted:
                        processing -= incident.duration
                else:
                    if t.start < incident.at:
                        raise ValueError("Xếp việc mới vào quá khứ")
                    if t.machine == incident.machine and t.start < incident.end:
                        raise ValueError("Máy đang dừng")
                    changes += (ref.start, ref.machine) != (t.start, t.machine)
            if processing != step.times[t.machine]:
                raise ValueError("Thời lượng gia công sai")
            lanes[t.machine].append(t)
            ready = t.end
        delay = max(0, ready - job.due)
        late_jobs += delay > 0
        tardiness += delay
        weighted += delay * job.weight
    for lane in lanes.values():
        lane.sort(key=lambda t: t.start)
        if any(a.end > b.start for a, b in itertools.pairwise(lane)):
            raise ValueError("Hai công đoạn chồng nhau trên cùng một máy")
    makespan = max(t.end for t in tasks)
    return Plan(
        tasks=sorted(tasks, key=lambda t: (t.start, t.machine)),
        metrics=Metrics(
            makespan=makespan,
            late_jobs=late_jobs,
            tardiness=tardiness,
            weighted=weighted,
            changes=changes,
            cost=LATE_COST * weighted + makespan + CHANGE_COST * changes,
        ),
    )
