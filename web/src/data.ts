export interface Step {
  name: string
  times: Record<string, number>
}
export interface Job {
  id: string
  name: string
  due: number
  weight: number
  release: number
  steps: Step[]
}
export interface Period {
  start: number
  duration: number
}
export interface Problem {
  shifts: Period[]
  breaks: Period[]
  maintenance: EventInfo[]
  name: string
  machines: Record<string, string>
  jobs: Job[]
}
export interface Task {
  job: string
  index: number
  machine: string
  start: number
  end: number
}
export interface EventInfo {
  machine: string
  at: number
  duration: number
}
export interface Plan {
  tasks: Task[]
  metrics: {
    makespan: number
    late_jobs: number
    tardiness: number
    weighted: number
    switches: number
    shifts: number
    changes: number
    cost: number
  }
}
export type Objective = 'cost' | 'late_jobs'
export type Policy = Objective | 'spt' | 'repair' | 'edd'
export interface Phase {
  status: string
  bound: number
  elapsed_ms: number
  objective: Objective
}
export interface Search {
  plan: Plan
  status: 'OPTIMAL' | 'FEASIBLE' | 'FALLBACK'
  phases: Phase[]
}
export interface Replay {
  verified: boolean
  plan: Plan
  steps: { id: string; incident: EventInfo | null; changes: number; metrics: Plan['metrics'] }[]
}
export const labels: Record<Policy, string> = {
  cost: 'CP-SAT',
  late_jobs: 'Ít đơn trễ',
  spt: 'Việc ngắn (SPT)',
  repair: 'Giữ thứ tự',
  edd: 'Ưu tiên hạn giao (EDD)',
}
export interface Run {
  events: EventInfo[]
  id: string
  created: string
  parent: string | null
  problem: Problem
  incident: EventInfo | null
  result: {
    priority: Objective
    penalty: number
    weighted_search: Search | null
    late_first: Search | null
    spt: Plan | null
    repair: Plan | null
    baseline: Plan
    optimized: Plan
    status: 'OPTIMAL' | 'FEASIBLE' | 'FALLBACK'
    lower_bound: number
    elapsed_ms: number
    budget_ms: number
  }
}
export interface Summary {
  id: string
  name: string
  created: string
  parent: string | null
  cost: number
}

export const pages = import.meta.env.MODE === 'pages'
export const studyFile = pages ? './study.csv' : '/api/study.csv'
export async function request<T>(path: string, data?: unknown): Promise<T> {
  if (pages) return (await import('./demo/session')).handle(path, data) as Promise<T>
  const resp = await fetch(
    '/api/' + path,
    data === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data),
        },
  )
  if (!resp.ok) {
    const error = await resp.json().catch(() => null)
    throw new Error(error?.detail || 'Máy chủ không trả về kết quả (' + resp.status + ')')
  }
  return resp.json()
}
export function time(minutes: number) {
  const total = minutes + 480
  const days = Math.floor(total / 1440)
  const pad = (n: number) => String(n).padStart(2, '0')
  return pad(Math.floor(total / 60) % 24) + ':' + pad(total % 60) + (days ? ' +' + days + 'N' : '')
}
export function download(filename: string, value: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }),
  )
  const a = document.createElement('a')
  a.download = filename
  a.href = url
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export const palette = [
  ['#cddffe', '#234faa', '#83a9fa'],
  ['#c8efe6', '#126453', '#62cbb0'],
  ['#ffdfbf', '#904715', '#ffad65'],
  ['#ded6ff', '#5b3cb1', '#ac92f8'],
  ['#ffcfdc', '#9b2e55', '#f691ad'],
  ['#c6ebfe', '#155d8c', '#69c1eb'],
  ['#e0edb5', '#496223', '#aecf59'],
  ['#f9e8ac', '#82570b', '#ebbf43'],
]
