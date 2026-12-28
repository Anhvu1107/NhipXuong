"""Integer half-open intervals. Only a breakdown may interrupt work already started."""

from .domain import Incident, Problem, Task

Span = tuple[int, int]
DAY = 1440


def merge(spans: list[Span]) -> list[Span]:
    out = []
    for a, b in sorted(spans):
        if a >= b:
            continue
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def complement(spans: list[Span], end: int) -> list[Span]:
    result = []
    cursor = 0
    for a, b in merge(spans):
        if a > cursor:
            result.append((cursor, min(a, end)))
        cursor = max(cursor, b)
        if cursor >= end:
            break
    if cursor < end:
        result.append((cursor, end))
    return result


class Calendar:
    def __init__(self, p: Problem, events: list[Incident], last: int = 0):
        if any(e.machine not in p.machines for e in events):
            raise ValueError("Mã máy không có trong xưởng")
        latest = max(
            [
                last,
                *[j.release for j in p.jobs],
                *[e.at + e.duration for e in [*events, *p.maintenance]],
            ]
        )
        # Beyond the last special event, process a serial chain, waiting at most
        # one full day for each operation that fits a recurring opening.
        daily = bool(p.shifts or p.breaks)
        self.horizon = latest + sum(
            max(s.times.values()) + (DAY if daily else 0) for j in p.jobs for s in j.steps
        )

        def repeat(windows):
            return merge(
                [
                    (max(0, k + w.start), min(k + w.start + w.duration, self.horizon))
                    for k in range(-DAY, self.horizon, DAY)
                    for w in windows
                ]
            )

        self.off = complement(repeat(p.shifts), self.horizon) if p.shifts else []
        self.rest = repeat(p.breaks)
        self.open = {}
        self.blocked = {}
        self.domains = {}
        for m in p.machines:
            closed = [
                *self.off,
                *self.rest,
                *[(e.at, e.at + e.duration) for e in [*p.maintenance, *events] if e.machine == m],
            ]
            self.blocked[m] = merge(closed)
            self.open[m] = complement(closed, self.horizon)

    def starts(self, m: str, d: int):
        """Inclusive CP-SAT start ranges, also used by dispatchers."""
        if (m, d) not in self.domains:
            self.domains[m, d] = [(a, b - d) for a, b in self.open[m] if b - a >= d]
        return self.domains[m, d]

    def next_start(self, m: str, d: int, ready: int):
        return next((max(a, ready) for a, b in self.starts(m, d) if b >= ready), None)

    def resume(self, t: Task, duration: int) -> Task:
        """Reconsume active minutes from original start over the union of stops."""
        for a, b in self.open[t.machine]:
            a = max(a, t.start)
            if b <= a:
                continue
            if b - a >= duration:
                return t.model_copy(update={"end": a + duration})
            duration -= b - a
        raise ValueError("Không đủ thời gian tiếp tục công đoạn")

    def segments(self, t: Task) -> list[Span]:
        return [
            (max(a, t.start), min(b, t.end))
            for a, b in self.open[t.machine]
            if a < t.end and b > t.start
        ]
