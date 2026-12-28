import type { IntVar, BoolVar, IntervalVar, LinearExprLike } from 'cp-sat-wasm'
import type { Plan, Task, Search, Phase, Objective } from '../data'
import { type Planning, byKey } from './planner'

type Solver = typeof import('cp-sat-wasm')
let library: Promise<Solver> | undefined

// Keep Emscripten's module-relative worker and runtime file layout intact.
export function runtime(): Promise<Solver> {
  const url = new URL('./solver/browser/cp-sat.js', document.baseURI).href
  return (library ??= import(/* @vite-ignore */ url))
}

export async function optimize(
  ctx: Planning,
  candidates: Plan[],
  mode: Objective,
  budget: number,
): Promise<Search> {
  const { CpSat, CpModel, Domain, LinearExpr } = await runtime()
  const { p, now, horizon, fixed, old, penalty } = ctx
  const lex = mode === 'late_jobs'
  function compare(a: Plan, b: Plan) {
    return (lex ? a.metrics.late_jobs - b.metrics.late_jobs : 0) || a.metrics.cost - b.metrics.cost
  }
  let best = [...candidates].sort(compare)[0]
  const model = new CpModel()
  const lanes: Record<string, IntervalVar[]> = Object.fromEntries(
    Object.keys(p.machines).map((m) => [m, []]),
  )
  const decisions: Array<{
    job: string
    index: number
    start: IntVar
    end: IntVar
    use: Map<string, BoolVar>
  }> = []
  const ends: LinearExprLike[] = [],
    costs: LinearExprLike[] = [],
    flags: BoolVar[] = []
  for (const j of p.jobs) {
    let ready: number | IntVar = j.release
    for (const [i, step] of j.steps.entries()) {
      const id = j.id + ':' + i
      const kept = fixed.get(id)
      if (kept) {
        lanes[kept.machine].push(model.newFixedSizeIntervalVar(kept.start, kept.end - kept.start))
        ready = kept.end
        continue
      }
      const start = model.newIntVar(now, horizon),
        end = model.newIntVar(now, horizon)
      model.add(start.ge(ready))
      const use = new Map<string, BoolVar>()
      for (const [m, d] of Object.entries(step.times)) {
        const ranges = ctx.ranges(m, d)
        if (!ranges.length) continue
        const b = model.newBoolVar()
        use.set(m, b)
        lanes[m].push(model.newOptionalIntervalVar(start, d, end, b))
        if (ranges.length > 1 || ranges[0][0] !== 0 || ranges[0][1] !== horizon - d)
          model.addLinearExpressionInDomain(start, Domain.fromIntervals(ranges)).onlyEnforceIf(b)
      }
      model.addExactlyOne(use.values())
      const ref = old.get(id)
      if (ref && penalty) {
        const moved = model.newBoolVar()
        model.add(start.eq(ref.start)).onlyEnforceIf(moved.not())
        model.add(use.get(ref.machine)!.eq(1)).onlyEnforceIf(moved.not())
        costs.push(moved.times(penalty))
      }
      decisions.push({ job: j.id, index: i, start, end, use })
      ready = end
    }
    ends.push(ready)
    const delay = model.newIntVar(0, horizon)
    model.addMaxEquality(delay, [0, LinearExpr.from(ready).minus(j.due)])
    costs.push(delay.times(10 * j.weight))
    if (lex) {
      const flag = model.newBoolVar()
      model.add(delay.ge(1)).onlyEnforceIf(flag)
      model.add(delay.eq(0)).onlyEnforceIf(flag.not())
      flags.push(flag)
    }
  }
  for (const lane of Object.values(lanes)) if (lane.length) model.addNoOverlap(lane)
  const span = model.newIntVar(0, horizon)
  model.addMaxEquality(span, ends)
  const score = LinearExpr.from(LinearExpr.sum([...costs, span]))
  const count = LinearExpr.from(LinearExpr.sum(flags))
  model.add(lex ? count.le(best.metrics.late_jobs) : score.le(best.metrics.cost))
  const phases: Phase[] = []
  let found = false
  let remaining = budget
  const goals: Objective[] = lex ? ['late_jobs', 'cost'] : ['cost']
  for (const objective of goals) {
    if (remaining <= 0 || (phases.length && phases[0].status !== 'OPTIMAL')) {
      phases.push({ objective, status: 'SKIPPED', bound: 0, elapsed_ms: 0 })
      continue
    }
    model.clearHints()
    const hint = byKey(best.tasks)
    for (const v of decisions) {
      const t = hint.get(v.job + ':' + v.index)!
      model.addHint(v.start, t.start)
      model.addHint(v.end, t.end)
      for (const [m, b] of v.use) model.addHint(b, Number(m === t.machine))
    }
    model.minimize(objective === 'cost' ? score : count)
    const start = performance.now()
    const r = await CpSat.solve(model, {
      executor: 'worker',
      numWorkers: 1,
      randomSeed: 11,
      maxTimeInSeconds: remaining / 1000,
    })
    const elapsed_ms = Math.round(performance.now() - start)
    remaining -= elapsed_ms
    const status = r.statusName()
    phases.push({ objective, status, bound: Math.floor(r.bestObjectiveBound ?? 0), elapsed_ms })
    if (status === 'UNKNOWN') continue
    if (status !== 'OPTIMAL' && status !== 'FEASIBLE')
      throw Error('Bộ giải không thể xử lý lịch này (' + status + ').')
    const tasks: Task[] = [...fixed.values()]
    for (const v of decisions) {
      const machine = [...v.use.entries()].find(([, b]) => r.booleanValue(b))![0]
      tasks.push({
        job: v.job,
        index: v.index,
        machine,
        start: Number(r.value(v.start)),
        end: Number(r.value(v.end)),
      })
    }
    const plan = ctx.audit(tasks)
    if (compare(plan, best) <= 0) best = plan
    found = true
    if (objective === 'late_jobs' && status === 'OPTIMAL') {
      model.add(count.eq(best.metrics.late_jobs))
      model.add(score.le(best.metrics.cost))
    }
  }
  return {
    plan: best,
    status: phases.every((x) => x.status === 'OPTIMAL')
      ? 'OPTIMAL'
      : found
        ? 'FEASIBLE'
        : 'FALLBACK',
    phases,
  }
}
