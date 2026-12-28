<script setup lang="ts">
import { ref, computed } from 'vue'
import { Plus, Trash2, Download, Upload, Play, FileJson, RotateCcw } from '@lucide/vue'
import { type Problem, type Objective, type Job, time, download, request } from './data'
const props = defineProps<{ source: Problem; busy: boolean }>()
const emit = defineEmits<{ solve: [Problem, number, Objective]; error: [string] }>()
const draft = ref<Problem>(JSON.parse(JSON.stringify(props.source)))
const budget = ref(1500)
const priority = ref<Objective>('cost')
const windows = ['shifts', 'breaks'] as const
const periodNames = { shifts: 'Ca làm việc', breaks: 'Giờ nghỉ' }
function clearWindows(){
  draft.value.shifts = []
  draft.value.breaks = []
  draft.value.maintenance = []
}
function night() {
  draft.value.shifts = [{ start: 840, duration: 480 }]
  draft.value.breaks = [{ start: 1020, duration: 30 }]
  draft.value.maintenance = [
    { machine: Object.keys(draft.value.machines)[0], at: 900, duration: 30 },
  ]
}
const index = ref(0)
const curr = computed(() => draft.value.jobs[index.value])
const file = ref<HTMLInputElement>()
function addJob() {
  let i = draft.value.jobs.length + 101
  while (draft.value.jobs.some((j) => j.id === 'DH-' + i)) i++
  const job: Job = JSON.parse(JSON.stringify(curr.value))
  job.id = 'DH-' + i
  job.name = 'Sản phẩm mới'
  index.value = draft.value.jobs.push(job) - 1
}
function removeJob() {
  if (draft.value.jobs.length > 1) {
    draft.value.jobs.splice(index.value, 1)
    index.value = Math.max(index.value - 1, 0)
  }
}
function load(p: Problem) {
  draft.value = p
  index.value = 0
  emit('error', '')
}
async function example() {
  try {
    load(await request<Problem>('example'))
  } catch (e) {
    emit('error', String(e))
  }
}
async function importData() {
  const f = file.value?.files?.[0]
  if (!f) return
  try {
    if (f.size > 1_000_000) throw new Error('Tệp vượt quá 1 MB')
    const p = JSON.parse(await f.text())
    load(await request<Problem>('validate', p))
  } catch (e) {
    emit('error', 'Không thể nhập lô. ' + String(e))
  } finally {
    if (file.value) file.value.value = ''
  }
}
</script>
<template>
  <form class="panel editor" @submit.prevent="emit('solve', draft, budget, priority)">
    <div class="panel-title">
      <h2>Thiết lập lô hàng</h2>
      <div class="row wrap">
        <input ref="file" hidden type="file" accept=".json" @change="importData" />
        <button type="button" class="btn" @click="example"><RotateCcw :size="16" />Lô mẫu</button>
        <button type="button" class="btn" @click="file?.click()">
          <Upload :size="16" />Nhập JSON
        </button>
        <button type="button" class="btn" @click="download('lo-hang.json', draft)">
          <Download :size="16" />Tải JSON
        </button>
      </div>
    </div>
    <div class="inputs main-inputs">
      <label>Tên lô<input v-model.trim="draft.name" maxlength="60" required /></label>
      <label
        >Giới hạn mỗi chế độ<select v-model="budget">
          <option :value="500">0,5 giây</option>
          <option :value="1500">1,5 giây</option>
          <option :value="5000">5 giây</option>
          <option :value="10000">10 giây</option>
        </select></label
      >
      <label
        >Chốt lịch theo<select v-model="priority">
          <option value="cost">Điểm thấp nhất</option>
          <option value="late_jobs">Ít đơn trễ trước</option>
        </select></label
      >
      <button type="submit" class="btn primary" :disabled="busy">
        <Play :size="16" />Lập lịch mới
      </button>
    </div>
    <details class="calendar">
      <summary>
        Ca làm việc, giờ nghỉ và bảo trì
        <span
          >{{ draft.shifts.length ? draft.shifts.length + ' ca' : '24 giờ' }} ·
          {{ draft.breaks.length }} giờ nghỉ · {{ draft.maintenance.length }} lần bảo trì</span
        >
      </summary>
      <div class="cal-body">
        <div class="row wrap">
          <button class="btn" type="button" @click="night">Mẫu ca đêm</button
          ><button
            class="btn"
            type="button"
            @click="clearWindows"
          >
            Làm liên tục
          </button>
        </div>
        <p class="hint">
          Các mốc là phút từ 08:00 ngày đầu. Ca và giờ nghỉ lặp mỗi ngày, bảo trì chỉ diễn ra một
          lần. Khi không khai báo ca, xưởng làm liên tục.
        </p>
        <div class="cal-cols">
          <section v-for="k in windows" :key="k">
            <h3>{{ periodNames[k] }}</h3>
            <div v-for="(w, i) in draft[k]" :key="i" class="period">
              <div class="inputs">
                <label
                  >Bắt đầu<input type="number" required min="0" max="1439" v-model.number="w.start"
                /></label>
                <label
                  >Số phút<input
                    type="number"
                    required
                    min="1"
                    max="1440"
                    v-model.number="w.duration"
                /></label>
                <button
                  type="button"
                  class="icon"
                  aria-label="Xóa khoảng"
                  @click="draft[k].splice(i, 1)"
                >
                  <Trash2 :size="15" />
                </button>
              </div>
              {{ time(Number(w.start)) }} – {{ time(Number(w.start) + Number(w.duration)) }}
            </div>
            <button
              type="button"
              class="text-btn"
              :disabled="draft[k].length >= 8"
              @click="
                draft[k].push({
                  start: k === 'shifts' ? 0 : 240,
                  duration: k === 'shifts' ? 540 : 60,
                })
              "
            >
              <Plus :size="15" />Thêm {{ periodNames[k].toLowerCase() }}
            </button>
          </section>
          <section>
            <h3>Bảo trì máy</h3>
            <div v-for="(w, i) in draft.maintenance" :key="i" class="period">
              <label
                >Chọn máy<select v-model="w.machine">
                  <option v-for="(n, m) in draft.machines" :key="m" :value="m">
                    {{ m }} · {{ n }}
                  </option>
                </select></label
              >
              <div class="inputs">
                <label
                  >Bắt đầu<input type="number" min="0" max="10080" required v-model.number="w.at"
                /></label>
                <label
                  >Số phút<input
                    type="number"
                    min="1"
                    max="1440"
                    required
                    v-model.number="w.duration"
                /></label>
                <button
                  type="button"
                  class="icon"
                  aria-label="Xóa bảo trì"
                  @click="draft.maintenance.splice(i, 1)"
                >
                  <Trash2 :size="15" />
                </button>
              </div>
              {{ time(Number(w.at)) }} – {{ time(Number(w.at) + Number(w.duration)) }}
            </div>
            <button
              type="button"
              class="text-btn"
              :disabled="draft.maintenance.length >= 30"
              @click="
                draft.maintenance.push({
                  at: 90,
                  duration: 30,
                  machine: Object.keys(draft.machines)[0],
                })
              "
            >
              <Plus :size="15" />Thêm bảo trì
            </button>
          </section>
        </div>
      </div>
    </details>
    <div class="edit-body">
      <aside>
        <button
          type="button"
          v-for="(j, i) in draft.jobs"
          :key="i"
          :class="{ active: index === i }"
          @click="index = i"
        >
          <b>{{ j.id }}</b> {{ j.name }}
        </button>
        <button type="button" class="text-btn" @click="addJob" :disabled="draft.jobs.length >= 32">
          <Plus :size="16" />Thêm đơn tương tự
        </button>
      </aside>
      <div class="edit-job">
        <div class="panel-title">
          <h3>Đơn {{ index + 1 }} / {{ draft.jobs.length }}</h3>
          <button
            type="button"
            class="text-btn danger"
            :disabled="draft.jobs.length === 1"
            @click="removeJob"
          >
            <Trash2 :size="15" />Xóa đơn
          </button>
        </div>
        <div class="inputs">
          <label
            >Mã đơn<input
              required
              v-model.trim="curr.id"
              maxlength="12"
              pattern="[A-Z][A-Z0-9\-]{0,11}"
              title="Bắt đầu bằng chữ in hoa, có thể thêm số, chữ in hoa và dấu gạch ngang"
          /></label>
          <label>Tên sản phẩm<input v-model.trim="curr.name" maxlength="60" required /></label>
          <label
            >Ưu tiên (1–5)<input
              type="number"
              v-model.number="curr.weight"
              min="1"
              max="5"
              required
          /></label>
          <label
            >Sẵn sàng · {{ time(Number(curr.release))
            }}<input type="number" v-model.number="curr.release" min="0" max="10080" required
          /></label>
          <label
            >Hạn giao · {{ time(Number(curr.due))
            }}<input type="number" v-model.number="curr.due" min="1" max="10080" required
          /></label>
        </div>
        <p class="hint">
          Mốc thời gian tính bằng phút từ 08:00. Ưu tiên càng cao, mỗi phút giao trễ càng bị phạt
          nặng.
        </p>
        <h3>Quy trình gia công</h3>
        <p class="hint">
          Chọn các máy có thể làm từng bước và nhập số phút gia công trên mỗi máy. Thứ tự từ trên
          xuống.
        </p>
        <div v-for="(step, i) in curr.steps" :key="i" class="step">
          <div class="row">
            <b>{{ i + 1 }}.</b
            ><input
              placeholder="Tên bước"
              aria-label="Tên công đoạn"
              v-model.trim="step.name"
              maxlength="60"
              required
            />
            <button
              type="button"
              class="icon right"
              aria-label="Xóa bước"
              :disabled="curr.steps.length === 1"
              @click="curr.steps.splice(i, 1)"
            >
              <Trash2 :size="16" />
            </button>
          </div>
          <div class="machines">
            <div v-for="(name, m) in draft.machines" :key="m">
              <label class="row"
                ><input
                  type="checkbox"
                  :checked="m in step.times"
                  @change="m in step.times ? delete step.times[m] : (step.times[m] = 30)"
                />{{ m }} · {{ name }}</label
              >
              <input
                v-if="m in step.times"
                v-model.number="step.times[m]"
                type="number"
                min="1"
                max="1440"
                required
                :aria-label="'Số phút trên ' + m"
              />
            </div>
          </div>
        </div>
        <button
          type="button"
          class="text-btn"
          :disabled="curr.steps.length >= 10"
          @click="curr.steps.push({ name: 'Bước mới', times: {} })"
        >
          <Plus :size="16" />Thêm công đoạn
        </button>
      </div>
    </div>
    <p class="hint input-foot">
      <FileJson :size="16" />Để đổi danh mục máy, chỉnh trường machines và times trong tệp JSON rồi
      nhập lại. Tối đa 12 máy, 32 đơn và 100 công đoạn.
    </p>
  </form>
</template>
