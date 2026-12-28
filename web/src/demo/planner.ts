import type { EventInfo, Plan, Problem, Run, Task } from '../data'
import { active, bands } from '../timeline'

export const key = (t: Task) => t.job + ':' + t.index
export const byKey = (tasks: Task[]) => new Map(tasks.map((t) => [key(t), t]))
type Window = [number, number]
const impossible = 'Có công đoạn dài hơn mọi khung làm việc trên các máy phù hợp.'

// Use the same half-open intervals for the chart, the solver and CSV.
export function planning(p: Problem, parent?: Run, event?: EventInfo, penalty = 15) {
  const now = event?.at ?? 0
  const events = [...(parent?.events ?? []), ...(event ? [event] : [])]
  const old = byKey(parent?.result.optimized.tasks ?? [])
  const recurring = p.shifts.length || p.breaks.length
  const horizon =
    Math.max(
      parent?.result.optimized.metrics.makespan ?? 0,
      ...p.jobs.map((j) => j.release),
      ...[...p.maintenance, ...events].map((e) => e.at + e.duration),
    ) +
    p.jobs
      .flatMap((j) => j.steps)
      .reduce((sum, s) => sum + Math.max(...Object.values(s.times)) + (recurring ? 1440 : 0), 0)
  const machines = Object.keys(p.machines)
  const closed = Object.fromEntries(
    machines.map((m) => [m, bands({ problem: p, events }, m, horizon)]),
  )
  const openings = new Map<string, Window[]>()
  function ranges(m: string, d: number) {
    const k = m + ':' + d
    if (!openings.has(k)) {
      let pos = 0
      const slots: Window[] = []
      for (const b of closed[m]) {
        if (b.a - pos >= d) slots.push([pos, b.a - d])
        pos = Math.max(pos, b.b)
      }
      if (horizon - pos >= d) slots.push([pos, horizon - d])
      openings.set(k, slots)
    }
    return openings.get(k)!
  }
  function earliest(m: string, d: number, t: number) {
    const slot = ranges(m, d).find(([, last]) => last >= t)
    return slot ? Math.max(slot[0], t) : Infinity
  }
  const fixed = new Map<string, Task>()
  for (const j of p.jobs)
    j.steps.forEach((step, i) => {
      const ref = old.get(j.id + ':' + i)
      if (!ref || ref.start >= now) return
      let left = step.times[ref.machine]
      for (const [a, b] of active({ ...ref, end: horizon }, closed[ref.machine])) {
        if (b - a >= left) {
          fixed.set(key(ref), { ...ref, end: a + left })
          return
        }
        left -= b - a
      }
      throw Error(impossible)
    })

  function audit(input: Task[]): Plan {
    const tasks = [...input].sort((a, b) => a.start - b.start || a.machine.localeCompare(b.machine))
    const index = byKey(tasks)
    const invalid = () => {
      throw Error('Lịch vi phạm thứ tự, thời lượng hoặc thời gian máy dừng.')
    }
    if (
      index.size !== tasks.length ||
      tasks.length !== p.jobs.reduce((n, j) => n + j.steps.length, 0)
    )
      invalid()
    const free: Record<string, number> = {}
    for (const t of tasks) {
      if ((free[t.machine] ?? 0) > t.start) invalid()
      free[t.machine] = t.end
    }
    let late_jobs = 0,
      tardiness = 0,
      weighted = 0,
      changes = 0,
      switches = 0,
      shifts = 0,
      makespan = 0
    for (const j of p.jobs) {
      let ready = j.release
      j.steps.forEach((step, i) => {
        const t = index.get(j.id + ':' + i)!
        if (!t || t.start < ready || !step.times[t.machine]) invalid()
        const kept = fixed.get(key(t))
        const ref = old.get(key(t))
        if (kept) {
          if (kept.start !== t.start || kept.end !== t.end || kept.machine !== t.machine) invalid()
        } else {
          if (t.start < now || t.end - t.start !== step.times[t.machine]) invalid()
          if (ref) {
            switches += Number(ref.machine !== t.machine)
            shifts += Number(ref.start !== t.start)
            changes += Number(ref.machine !== t.machine || ref.start !== t.start)
          }
        }
        const parts = active(t, closed[t.machine])
        if (
          parts[0]?.[0] !== t.start ||
          parts.at(-1)?.[1] !== t.end ||
          parts.reduce((n, [a, b]) => n + b - a, 0) !== step.times[t.machine]
        )
          invalid()
        ready = t.end
      })
      const delay = Math.max(0, ready - j.due)
      late_jobs += Number(delay > 0)
      tardiness += delay
      weighted += j.weight * delay
      makespan = Math.max(makespan, ready)
    }
    return {
      tasks,
      metrics: {
        late_jobs,
        tardiness,
        weighted,
        changes,
        shifts,
        switches,
        makespan,
        cost: 10 * weighted + makespan + penalty * changes,
      },
    }
  }

  function dispatch(policy: 'edd' | 'spt' | 'repair') {
    const tasks = [...fixed.values()]
    const free = Object.fromEntries(machines.map((m) => [m, now]))
    const ready = Object.fromEntries(p.jobs.map((j) => [j.id, Math.max(now, j.release)]))
    const pos = Object.fromEntries(p.jobs.map((j) => [j.id, 0]))
    for (const t of tasks) {
      free[t.machine] = Math.max(free[t.machine], t.end)
      ready[t.job] = Math.max(ready[t.job], t.end)
      pos[t.job]++
    }
    function append(job: string, machine: string, start: number, d: number) {
      if (!Number.isFinite(start)) throw Error(impossible)
      const end = start + d
      free[machine] = ready[job] = end
      tasks.push({ job, index: pos[job]++, machine, start, end })
    }
    if (policy === 'repair') {
      for (const t of [...old.values()].sort((a, b) => a.start - b.start)) {
        if (fixed.has(key(t))) continue
        const d = t.end - t.start
        append(
          t.job,
          t.machine,
          earliest(t.machine, d, Math.max(t.start, ready[t.job], free[t.machine])),
          d,
        )
      }
    } else {
      while (p.jobs.some((j) => pos[j.id] < j.steps.length)) {
        const choices = []
        for (const j of p.jobs) {
          const s = j.steps[pos[j.id]]
          if (!s) continue
          for (const [m, d] of Object.entries(s.times)) {
            const start = earliest(m, d, Math.max(ready[j.id], free[m]))
            if (Number.isFinite(start)) choices.push({ start, j, m, d })
          }
        }
        choices.sort(
          (a, b) =>
            a.start - b.start ||
            (policy === 'spt' ? a.d - b.d : 0) ||
            a.j.due - b.j.due ||
            b.j.weight - a.j.weight ||
            a.d - b.d ||
            a.j.id.localeCompare(b.j.id) ||
            a.m.localeCompare(b.m),
        )
        if (!choices.length) throw Error(impossible)
        const { start, j, m, d } = choices[0]
        append(j.id, m, start, d)
      }
    }
    return audit(tasks)
  }
  return { p, now, horizon, penalty, events, fixed, old, ranges, dispatch, audit }
}
export type Planning = ReturnType<typeof planning>
