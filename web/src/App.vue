<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import {
  ChartGantt,
  ChartColumn,
  Database,
  History,
  BookOpen,
  ArrowDownToLine,
  TriangleAlert,
  X,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  LoaderCircle,
  ArrowRight,
} from '@lucide/vue'
import {
  type Run,
  type Summary,
  type Replay,
  type Policy,
  type Objective,
  type Problem,
  pages,
  request,
  time,
} from './data'
import Board from './Board.vue'
import Study from './Study.vue'
import Editor from './Editor.vue'

const nav = [
  { icon: ChartGantt, name: 'Điều độ' },
  { icon: Database, name: 'Dữ liệu lô' },
  { icon: History, name: 'Lịch sử' },
  { icon: ChartColumn, name: 'Thực nghiệm' },
]
const tab = ref(0)
const run = ref<Run>()
const parent = ref<Run>()
const error = ref('')
const busy = ref(false)
const selected = ref<Policy>('cost')
const priority = ref<Objective>('cost')
const penalty = ref(15)
const replay = ref<Replay>()
function verify() {
  void execute(async () => {
    replay.value = await request<Replay>('runs/' + run.value!.id + '/replay')
  })
}
const modal = ref<HTMLDialogElement>()
const machine = ref('')
const at = ref(90)
const duration = ref(60)
const history = ref<Summary[]>([])
const offset = ref(0)
const p = computed(() => run.value?.problem)
async function execute(fn: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await fn()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    busy.value = false
  }
}
async function show(path: string, data?: unknown) {
  const next = await request<Run>(path, data)
  parent.value = next.parent ? await request<Run>('runs/' + next.parent) : undefined
  run.value = next
  selected.value = priority.value = next.result.priority
  penalty.value = next.result.penalty
  replay.value = undefined
  tab.value = 0
  modal.value?.close()
  window.scrollTo(0, 0)
}
function solve(problem: Problem, ms: number, mode: Objective) {
  void execute(() => show('runs', { problem, budget_ms: ms, priority: mode }))
}
function open(id: string) {
  void execute(() => show('runs/' + id))
}
async function loadHistory(start: number) {
  history.value = await request<Summary[]>('runs?limit=21&offset=' + start)
  offset.value = start
}
function go(i: number) {
  error.value = ''
  if (i === 2) void execute(() => loadHistory(0))
  tab.value = i
}
function incident() {
  if (!p.value || !run.value) return
  const limit = run.value.result.optimized.metrics.makespan
  const previous = run.value.incident
  at.value = previous ? Math.min(limit - 1, previous.at + 30) : Math.min(90, Math.floor(limit / 2))
  priority.value = run.value.result.priority
  penalty.value = run.value.result.penalty
  duration.value = 60
  machine.value = Object.keys(p.value.machines).includes('U1')
    ? 'U1'
    : Object.keys(p.value.machines)[0]
  error.value = ''
  if (previous)
    machine.value =
      Object.keys(p.value.machines).find((m) => m !== previous.machine) ?? previous.machine
  modal.value?.showModal()
}
function reschedule() {
  void execute(() =>
    show('runs/' + run.value!.id + '/incident', {
      incident: { machine: machine.value, at: at.value, duration: duration.value },
      budget_ms: run.value!.result.budget_ms,
      priority: priority.value,
      penalty: penalty.value,
    }),
  )
}
function resetDemo() {
  if (!window.confirm('Xóa các lịch của phiên dùng thử trong thẻ này và mở lại lô mẫu?')) return
  void execute(async () => {
    const first = await (await import('./demo/session')).reset()
    await show('runs/' + first.id)
  })
}
async function csv() {
  if (run.value) (await import('./demo/session')).exportCsv(run.value, selected.value)
}
function start() {
  void execute(async () => {
    await loadHistory(0)
    if (history.value.length) await show('runs/' + history.value[0].id)
    else await show('runs', { problem: await request<Problem>('example') })
  })
}
onMounted(start)
</script>
<template>
  <header>
    <div class="shell nav">
      <div class="logo">
        <svg width="34" height="34" viewBox="0 0 34 34" fill="none" aria-hidden="true">
          <rect width="34" height="34" rx="9" fill="#4264ff" />
          <path d="M7 9h12v4H7zM13 15h14v4H13zM7 21h17v4H7z" fill="white" /></svg
        >Nhịp Xưởng
      </div>
      <nav>
        <button
          v-for="(it, i) in nav"
          :key="i"
          :class="{ active: i === tab }"
          :disabled="busy || !run"
          @click="go(i)"
        >
          <component :is="it.icon" :size="17" />{{ it.name }}
        </button>
      </nav>
      <div class="right row user">
        <span><i></i> {{ pages ? 'Bản dùng thử' : 'Dữ liệu cục bộ' }}</span>
        <a v-if="pages" href="https://github.com/Anhvu1107/NhipXuong" target="_blank" rel="noopener"
          ><BookOpen :size="16" />GitHub</a
        >
        <a v-else href="/docs" title="Tài liệu API" target="_blank" rel="noopener"
          ><BookOpen :size="16" />API</a
        >
      </div>
    </div>
  </header>
  <main class="shell">
    <div v-if="error && !modal?.open" class="alert-line error" role="alert">
      {{ error }}<button v-if="!run" class="btn" @click="start">Thử lại</button
      ><button v-else class="icon right" @click="error = ''"><X :size="17" /></button>
    </div>
    <template v-if="run && p">
      <div v-if="pages" class="demo-tip">
        <span
          >Dùng thử với dữ liệu mô phỏng. Lịch chỉ lưu trong thẻ này. Hãy thử
          <b>Mô phỏng sự cố</b> hoặc sửa <b>Dữ liệu lô</b>.</span
        >
        <button class="text-btn" :disabled="busy" @click="resetDemo">Đặt lại bản mẫu</button>
      </div>
      <div class="hero">
        <div>
          <h1>
            {{ ['Lịch sản xuất', 'Dữ liệu lô', 'Lịch sử lập lịch', 'So sánh chính sách'][tab] }}
          </h1>
          <p v-if="tab === 0">
            {{ p.name }} <span> / </span> {{ p.jobs.length }} đơn hàng <span> / </span>
            {{ run.result.optimized.tasks.length }} công đoạn
          </p>
          <p v-if="tab === 1">
            Lập lịch từ bản sao của lô hiện tại. Lịch cũ vẫn được lưu trong lịch sử.
          </p>
          <p v-if="tab === 3">
            Dữ liệu mô phỏng cố định · 24 lô · 200 đơn hàng · 216 lịch đã kiểm tra
          </p>
          <p v-if="tab === 2">
            {{
              pages
                ? 'Mỗi lần lập lịch và mô phỏng được giữ trong thẻ này. Đóng thẻ để kết thúc phiên.'
                : 'Mỗi lần lập lịch và mô phỏng đều được lưu riêng trên máy này.'
            }}
          </p>
        </div>
        <div v-if="tab === 0" class="row wrap">
          <button class="btn" v-if="pages" @click="csv">
            <ArrowDownToLine :size="17" />Xuất CSV
          </button>
          <a v-else class="btn" :href="'/api/runs/' + run.id + '/schedule.csv?policy=' + selected"
            ><ArrowDownToLine :size="17" />Xuất CSV</a
          >
          <button v-if="run.parent" class="btn" @click="verify">
            <History :size="16" />Phát lại nhật ký
          </button>
          <button class="btn primary" @click="incident">
            <TriangleAlert :size="17" />Mô phỏng sự cố
          </button>
          <button v-if="run.parent" class="btn" @click="open(run.parent)">
            {{ run.events.length === 1 ? 'Về lịch gốc' : 'Về lịch trước' }}
            <ArrowRight :size="16" />
          </button>
        </div>
      </div>
      <section v-if="replay && tab === 0" class="panel trail">
        <div class="panel-title">
          <h2>Đã khôi phục đúng lịch từ {{ replay.steps.length }} phiên bản</h2>
          <button class="icon" aria-label="Đóng nhật ký" @click="replay = undefined">
            <X :size="16" />
          </button>
        </div>
        <div class="trail-items">
          <button v-for="(entry, i) in replay.steps" :key="entry.id" @click="open(entry.id)">
            <b
              >{{ i + 1 }} ·
              {{
                entry.incident
                  ? entry.incident.machine + ' dừng lúc ' + time(entry.incident.at)
                  : 'Lịch gốc'
              }}</b
            ><span
              >{{ entry.metrics.late_jobs }} đơn trễ · {{ entry.metrics.changes }} thay đổi</span
            >
          </button>
        </div>
      </section>
      <Board
        v-if="tab === 0"
        :run="run"
        :parent="parent"
        :selected="selected"
        @select="selected = $event"
      />
      <Editor v-if="tab === 1" :source="p" :busy="busy" @solve="solve" @error="error = $event" />
      <Study v-if="tab === 3" />
      <section v-if="tab === 2" class="panel">
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th>Thời gian tạo</th>
                <th>Tên lô</th>
                <th>Phiên bản</th>
                <th>Điểm</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in history.slice(0, 20)" :key="row.id">
                <td>{{ new Date(row.created).toLocaleString('vi-VN') }}</td>
                <td>{{ row.name }}</td>
                <td>
                  <span class="pill" :class="{ late: row.parent }">{{
                    row.parent ? 'Có sự cố' : 'Lịch gốc'
                  }}</span>
                </td>
                <td>{{ row.cost }}</td>
                <td>
                  <button class="text-btn" @click="open(row.id)">
                    Mở lịch <ChevronRight :size="15" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="panel-title">
          <button
            class="btn"
            :disabled="offset === 0"
            @click="execute(() => loadHistory(offset - 20))"
          >
            <ChevronLeft :size="16" />Trước
          </button>
          Trang {{ offset / 20 + 1 }}
          <button
            class="btn"
            :disabled="history.length <= 20"
            @click="execute(() => loadHistory(offset + 20))"
          >
            Sau <ChevronRight :size="16" />
          </button>
        </div>
      </section>
      <dialog ref="modal" @close="error = ''">
        <form @submit.prevent="reschedule">
          <div class="panel-title">
            <h2>Mô phỏng dừng máy</h2>
            <button type="button" class="icon" aria-label="Đóng" @click="modal?.close()">
              <X :size="19" />
            </button>
          </div>
          <div class="modal-body">
            <p>
              Dùng lịch đã chốt ({{ run.result.priority === 'cost' ? 'CP-SAT' : 'Ít đơn trễ' }}).
              Công đoạn bị ngắt tiếp tục khi máy hoạt động trở lại.
            </p>
            <label
              >Máy gặp sự cố<select v-model="machine">
                <option v-for="(name, m) in p.machines" :key="m" :value="m">
                  {{ m }} · {{ name }}
                </option>
              </select></label
            >
            <div class="inputs">
              <label
                >Phút từ đầu ca<input
                  v-model.number="at"
                  type="number"
                  :min="run.incident?.at ?? 0"
                  required
                  :max="run.result.optimized.metrics.makespan - 1"
              /></label>
              <label
                >Dừng trong (phút)<input
                  v-model.number="duration"
                  type="number"
                  min="1"
                  max="1440"
                  required
              /></label>
            </div>
            <div class="inputs">
              <label
                >Chốt lịch mới theo<select v-model="priority">
                  <option value="cost">Điểm thấp nhất</option>
                  <option value="late_jobs">Ít đơn trễ trước</option>
                </select></label
              ><label
                >Phạt mỗi thay đổi<select v-model="penalty">
                  <option v-for="n in [0, 5, 15, 50, 100]" :key="n" :value="n">{{ n }} điểm</option>
                </select></label
              >
            </div>
            <div class="alert-line">
              <TriangleAlert :size="17" />Thời gian dừng {{ time(Number(at)) }} –
              {{ time(Number(at) + Number(duration)) }}
            </div>
            <p v-if="error" class="danger" role="alert">{{ error }}</p>
            <button class="btn primary" :disabled="busy">
              <Sparkles :size="16" />{{
                busy
                  ? pages
                    ? 'Đang tính, lần đầu cần tải bộ giải…'
                    : 'Đang so sánh…'
                  : 'Xếp lại lịch'
              }}
            </button>
          </div>
        </form>
      </dialog>
    </template>
    <div v-if="busy" class="loading">
      <LoaderCircle :size="20" />{{ pages && run ? 'Đang tính trên trình duyệt…' : 'Đang xử lý…' }}
    </div>
  </main>
</template>
