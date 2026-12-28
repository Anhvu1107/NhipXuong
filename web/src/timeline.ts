import type { Period, Run, Task } from './data'
type Band = { a: number; b: number; title: string; kind: string }
function daily(windows: Period[], end: number) {
  const ranges: number[][] = []
  for (let day = -1440; day < end; day += 1440)
    for (const w of windows) {
      const a = day + w.start,
        b = a + w.duration
      if (a < end && b > 0) ranges.push([Math.max(0, a), Math.min(b, end)])
    }
  return ranges.sort((x, y) => x[0] - y[0])
}
export function bands(run: Pick<Run, 'events' | 'problem'>, m: string, end: number) {
  const p = run.problem
  const result: Band[] = []
  if (p.shifts.length) {
    let pos = 0
    for (const [a, b] of daily(p.shifts, end)) {
      if (pos < a) result.push({ a: pos, b: a, kind: 'off', title: 'Ngoài ca' })
      pos = Math.max(b, pos)
    }
    if (pos < end) result.push({ a: pos, b: end, kind: 'off', title: 'Ngoài ca' })
  }
  for (const [a, b] of daily(p.breaks, end)) result.push({ a, b, kind: 'rest', title: 'Nghỉ' })
  for (const w of p.maintenance)
    if (w.machine === m && w.at < end)
      result.push({
        a: w.at,
        b: Math.min(w.at + w.duration, end),
        kind: 'maintenance',
        title: 'Bảo trì',
      })
  for (const w of run.events)
    if (w.machine === m)
      result.push({ a: w.at, b: w.at + w.duration, kind: 'stop', title: 'Dừng máy' })
  return result.sort((x, y) => x.a - y.a)
}
export function active(t: Task, closed: Band[]) {
  const ranges: number[][] = []
  let pos = t.start
  for (const w of closed) {
    if (w.a >= t.end) break
    if (w.b <= pos) continue
    if (w.a > pos) ranges.push([pos, w.a])
    pos = w.b
  }
  if (pos < t.end) ranges.push([pos, t.end])
  return ranges
}
