import { z } from 'zod'
import type { Problem, Run, Policy, Replay, Plan, Task, Summary } from '../data'
import { active, bands } from '../timeline'
import { planning, byKey, key } from './planner'
import { optimize } from './solver'

const code = z.string().regex(/^[A-Z][A-Z0-9-]{0,11}$/)
const label = z.string().trim().min(1).max(60)
const mins = z.int().min(1).max(1440)
const period = z.strictObject({ start: z.int().min(0).max(1439), duration: mins })
const outage = z.strictObject({ machine: code, at: z.int().min(0).max(1000000), duration: mins })
const job = z.strictObject({
  id: code,
  name: label,
  due: z.int().min(1).max(10080),
  release: z.int().min(0).max(10080).default(0),
  weight: z.int().min(1).max(5).default(1),
  steps: z
    .array(z.strictObject({ name: label, times: z.record(code, mins) }))
    .min(1)
    .max(10),
})
const schema = z.strictObject({
  name: label,
  machines: z.record(code, label),
  jobs: z.array(job).min(1).max(32),
  shifts: z.array(period).max(8).default([]),
  breaks: z.array(period).max(8).default([]),
  maintenance: z
    .array(outage.extend({ at: z.int().min(0).max(10080) }))
    .max(30)
    .default([]),
})
const options = z.object({
  incident: outage.optional(),
  problem: z.unknown().optional(),
  budget_ms: z.int().min(100).max(10000).default(1500),
  priority: z.enum(['late_jobs', 'cost']).default('cost'),
  penalty: z.int().min(0).max(100).default(15),
})
function validate(input: unknown): Problem {
  const result = schema.safeParse(input)
  if (!result.success) {
    const issue = result.error.issues[0]
    throw Error(
      'Kiểm tra lại dữ liệu ' + issue.path.join('.') + '. Vui lòng dùng đúng định dạng của lô mẫu.',
    )
  }
  const p = result.data
  const machines = Object.keys(p.machines)
  if (!machines.length || machines.length > 12) throw Error('Cần từ 1 đến 12 máy.')
  if (new Set(p.jobs.map((j) => j.id)).size !== p.jobs.length) throw Error('Trùng mã đơn hàng.')
  const steps = p.jobs.flatMap((j) => j.steps)
  if (steps.length > 100) throw Error('Tối đa 100 công đoạn.')
  if (
    steps.some(
      (s) =>
        !Object.keys(s.times).length || Object.keys(s.times).some((m) => !machines.includes(m)),
    ) ||
    p.maintenance.some((m) => !machines.includes(m.machine))
  )
    throw Error('Kiểm tra máy bảo trì và máy đã chọn cho từng công đoạn.')
  return p
}

// Access only this demo's tab-specific storage key. No customer input goes to GitHub.
const storageKey = 'NhipXuong:pages:v1'
function restore(): Run[] {
  try {
    return JSON.parse(sessionStorage.getItem(storageKey) ?? '[]')
  } catch {
    return []
  }
}
let runs = restore()
function persist(run: Run) {
  runs.unshift(run)
  try {
    sessionStorage.setItem(storageKey, JSON.stringify(runs))
  } catch {
    // Keep working in memory if the browser blocks storage or the quota is full.
    try {
      sessionStorage.removeItem(storageKey)
    } catch {
      /* in-memory session */
    }
  }
  return run
}
function get(id: string) {
  const run = runs.find((r) => r.id === id)
  if (!run) throw Error('Không tìm thấy lịch trong phiên này.')
  return run
}
let sample: Run | undefined
async function initial() {
  if (!sample) {
    const response = await fetch('./initial.json')
    if (!response.ok) throw Error('Không tải được lịch mẫu.')
    sample = (await response.json()) as Run
  }
  return structuredClone(sample)
}
const initialId = 'lo-12'
export async function reset() {
  const first = await initial()
  first.created = new Date().toISOString()
  runs = []
  return persist(first)
}
async function schedule(input: unknown, parent?: Run): Promise<Run> {
  const parsed = options.safeParse(input)
  if (!parsed.success) throw Error('Kiểm tra thời điểm, thời gian dừng máy và tùy chọn lập lịch.')
  const { problem, incident, priority, budget_ms, penalty } = parsed.data
  const p = parent?.problem ?? validate(problem)
  if (parent) {
    if (
      !incident ||
      !p.machines[incident.machine] ||
      incident.at >= parent.result.optimized.metrics.makespan
    )
      throw Error('Chọn máy và thời điểm dừng trước lúc hoàn tất lô.')
    if (
      incident.at < (parent.incident?.at ?? 0) ||
      parent.events.some((e) => e.at === incident.at && e.machine === incident.machine)
    )
      throw Error('Sự cố trùng thời điểm trên cùng máy hoặc đến sai thứ tự.')
  }
  const ctx = planning(p, parent, incident, penalty)
  const baseline = ctx.dispatch('edd'),
    spt = ctx.dispatch('spt'),
    repair = parent ? ctx.dispatch('repair') : null
  const choices = repair ? [baseline, spt, repair] : [baseline, spt]
  const start = performance.now()
  const weighted_search = await optimize(ctx, choices, 'cost', budget_ms)
  const late_first = await optimize(ctx, choices, 'late_jobs', budget_ms)
  const chosen = priority === 'cost' ? weighted_search : late_first
  return persist({
    id: crypto.randomUUID(),
    parent: parent?.id ?? null,
    created: new Date().toISOString(),
    problem: p,
    incident: incident ?? null,
    events: ctx.events,
    result: {
      baseline,
      spt,
      repair,
      weighted_search,
      late_first,
      priority,
      penalty,
      optimized: chosen.plan,
      status: chosen.status,
      lower_bound: chosen.phases.at(-1)!.bound,
      budget_ms,
      elapsed_ms: Math.round(performance.now() - start),
    },
  })
}

function recover(leaf: Run): Replay {
  const history = [leaf]
  while (history[0].parent) {
    if (history.length >= runs.length) throw Error('Nhật ký không hợp lệ.')
    history.unshift(get(history[0].parent))
  }
  let previous: Run | undefined
  const steps = history.map((r) => {
    const ctx = planning(r.problem, previous, r.incident ?? undefined, r.result.penalty)
    const old = byKey(previous?.result.optimized.tasks ?? [])
    let changes = 0
    const tasks = r.result.optimized.tasks.map((t): Task => {
      const ref = old.get(key(t))
      const same = ref && ref.machine === t.machine && ref.start === t.start
      if (!same) changes++
      const kept = ctx.fixed.get(key(t))
      if (kept) return kept
      const { start, machine } = same ? ref : t
      const d = r.problem.jobs.find((j) => j.id === t.job)!.steps[t.index].times[machine]
      return { ...t, start, machine, end: start + d }
    })
    const plan = ctx.audit(tasks)
    const original = byKey(r.result.optimized.tasks)
    if (
      plan.tasks.some((t) => {
        const saved = original.get(key(t))!
        return t.start !== saved.start || t.end !== saved.end || t.machine !== saved.machine
      })
    )
      throw Error('Lịch dựng lại khác bản lưu.')
    previous = { ...r, result: { ...r.result, optimized: plan } }
    return { id: r.id, incident: r.incident, changes, metrics: plan.metrics }
  })
  return { verified: true, steps, plan: previous!.result.optimized }
}
export async function handle(path: string, input?: unknown): Promise<unknown> {
  const [route, query] = path.split('?')
  const [, id, operation] = route.split('/')
  if (route === 'example') return (await initial()).problem
  if (route === 'validate') return validate(input)
  if (route === 'runs' && input !== undefined) return schedule(input)
  if (route === 'runs') {
    if (!runs.length) await reset()
    const params = new URLSearchParams(query)
    const offset = Number(params.get('offset') ?? 0)
    return runs.slice(offset, offset + Number(params.get('limit') ?? 50)).map(
      (r): Summary => ({
        id: r.id,
        parent: r.parent,
        name: r.problem.name,
        created: r.created,
        cost: r.result.optimized.metrics.cost,
      }),
    )
  }
  if (operation === 'incident') return schedule(input, get(id))
  if (operation === 'replay') return recover(get(id))
  return get(id || initialId)
}

export function exportCsv(run: Run, policy: Policy) {
  const r = run.result
  const plan: Plan =
    {
      edd: r.baseline,
      spt: r.spt,
      repair: r.repair,
      cost: r.weighted_search?.plan,
      late_jobs: r.late_first?.plan,
    }[policy] ?? r.optimized
  const lines = ['job,step,machine,start_min,end_min,active_min,due_min,weight']
  const closed = Object.fromEntries(
    Object.keys(run.problem.machines).map((m) => [m, bands(run, m, plan.metrics.makespan)]),
  )
  for (const t of plan.tasks) {
    const j = run.problem.jobs.find((j) => j.id === t.job)!
    for (const [a, b] of active(t, closed[t.machine])) {
      lines.push([t.job, t.index + 1, t.machine, a, b, b - a, j.due, j.weight].join(','))
    }
  }
  const url = URL.createObjectURL(
    new Blob(['\uFEFF' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' }),
  )
  const a = document.createElement('a')
  a.href = url
  a.download = policy + '-' + run.id.slice(0, 8) + '.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
