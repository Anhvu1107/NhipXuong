<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import {
  ChartGantt,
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
import { type Run, type Summary, type Problem, request, time } from './data'
import Board from './Board.vue'
import Editor from './Editor.vue'

const nav = [
  { icon: ChartGantt, name: 'Điều độ' },
  { icon: Database, name: 'Dữ liệu lô' },
  { icon: History, name: 'Lịch sử' },
]
const tab = ref(0)
const run = ref<Run>()
const parent = ref<Run>()
const error = ref('')
const busy = ref(false)
const edd = ref(false)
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
  edd.value = false
  tab.value = 0
  modal.value?.close()
  window.scrollTo(0, 0)
}
function solve(problem: Problem, ms: number) {
  void execute(() => show('runs', { problem, budget_ms: ms }))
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
  at.value = Math.min(90, Math.floor(run.value.result.optimized.metrics.makespan / 2))
  duration.value = 60
  machine.value = Object.keys(p.value.machines).includes('U1')
    ? 'U1'
    : Object.keys(p.value.machines)[0]
  error.value = ''
  modal.value?.showModal()
}
function reschedule() {
  void execute(() =>
    show('runs/' + run.value!.id + '/incident', {
      incident: { machine: machine.value, at: at.value, duration: duration.value },
      budget_ms: run.value!.result.budget_ms,
    }),
  )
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
        <span><i></i> Dữ liệu cục bộ</span
        ><a href="/docs" title="Tài liệu API" target="_blank" rel="noopener"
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
      <div class="hero">
        <div>
          <h1>{{ ['Lịch sản xuất', 'Dữ liệu lô', 'Lịch sử lập lịch'][tab] }}</h1>
          <p v-if="tab === 0">
            {{ p.name }} <span> / </span> {{ p.jobs.length }} đơn hàng <span> / </span>
            {{ run.result.optimized.tasks.length }} công đoạn
          </p>
          <p v-if="tab === 1">
            Lập lịch từ bản sao của lô hiện tại. Lịch cũ vẫn được lưu trong lịch sử.
          </p>
          <p v-if="tab === 2">Mỗi lần lập lịch và mô phỏng đều được lưu riêng trên máy này.</p>
        </div>
        <div v-if="tab === 0" class="row wrap">
          <a class="btn" :href="'/api/runs/' + run.id + '/schedule.csv?baseline=' + edd"
            ><ArrowDownToLine :size="17" />Xuất CSV</a
          >
          <button v-if="!run.parent" class="btn primary" @click="incident">
            <TriangleAlert :size="17" />Mô phỏng sự cố
          </button>
          <button v-else class="btn primary" @click="open(run.parent)">
            Về lịch gốc <ArrowRight :size="16" />
          </button>
        </div>
      </div>
      <Board v-if="tab === 0" :run="run" :parent="parent" :edd="edd" @select="edd = $event" />
      <Editor v-if="tab === 1" :source="p" :busy="busy" @solve="solve" @error="error = $event" />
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
              Từ lịch CP-SAT hiện tại, giữ nguyên phần đã làm và tiếp tục công đoạn bị ngắt khi máy
              hoạt động trở lại.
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
                  min="0"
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
            <div class="alert-line">
              <TriangleAlert :size="17" />Thời gian dừng {{ time(Number(at)) }} –
              {{ time(Number(at) + Number(duration)) }}
            </div>
            <p v-if="error" class="danger" role="alert">{{ error }}</p>
            <button class="btn primary" :disabled="busy">
              <Sparkles :size="16" />Xếp lại lịch
            </button>
          </div>
        </form>
      </dialog>
    </template>
    <div v-if="busy" class="loading"><LoaderCircle :size="20" />Đang xử lý…</div>
  </main>
</template>
