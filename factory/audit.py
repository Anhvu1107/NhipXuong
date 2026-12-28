"""Independent plan audit. Never trust solver flags or the reported objective."""

from itertools import pairwise

from .calendar import Calendar
from .domain import Incident, Metrics, Plan, Problem, Task

LATE_COST = 10
CHANGE_COST = 15


def evaluate(
    problem: Problem,
    tasks: list[Task],
    previous: list[Task] | None = None,
    incident: Incident | None = None,
    *,
    history: tuple[Incident, ...] = (),
    penalty: int = CHANGE_COST,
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
    calendar = Calendar(
        problem, [*history, *([incident] if incident else [])], max(t.end for t in tasks)
    )
    lanes = {m: [] for m in problem.machines}
    changes = switches = shifts = late_jobs = tardiness = weighted = 0
    for job in problem.jobs:
        ready = job.release
        for i, step in enumerate(job.steps):
            t = by_key[job.id, i]
            if t.start < ready or t.machine not in step.times:
                raise ValueError("Vi phạm thứ tự, thời gian phát hành hoặc sai máy")
            locked = False
            if incident:
                ref = old[t.key]
                locked = ref.start < incident.at
                if locked:
                    if (t.start, t.machine) != (ref.start, ref.machine) or (
                        ref.end <= incident.at and t.end != ref.end
                    ):
                        raise ValueError("Làm thay đổi phần đã sản xuất")
                else:
                    if t.start < incident.at:
                        raise ValueError("Xếp việc mới vào quá khứ")
                    switches += ref.machine != t.machine
                    shifts += ref.start != t.start
                    changes += (ref.start, ref.machine) != (t.start, t.machine)
            segments = calendar.segments(t)
            if not segments or segments[0][0] != t.start or segments[-1][1] != t.end:
                raise ValueError("Bắt đầu hoặc kết thúc trong lúc máy dừng")
            if len(segments) > 1:
                first_stop = segments[0][1]
                if not (locked or history) or not any(
                    e.machine == t.machine and e.at == first_stop for e in [*history, incident] if e
                ):
                    raise ValueError("Công đoạn cắt qua khoảng cấm")
            if sum(b - a for a, b in segments) != step.times[t.machine]:
                raise ValueError("Thời lượng gia công sai")
            lanes[t.machine].append(t)
            ready = t.end
        delay = max(0, ready - job.due)
        late_jobs += delay > 0
        tardiness += delay
        weighted += delay * job.weight
    for lane in lanes.values():
        lane.sort(key=lambda t: t.start)
        if any(a.end > b.start for a, b in pairwise(lane)):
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
            switches=switches,
            shifts=shifts,
            cost=LATE_COST * weighted + makespan + penalty * changes,
        ),
    )
