<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import {
  Clock3,
  Timer,
  CircleCheck,
  ChartNoAxesColumn,
  ZoomIn,
  ZoomOut,
  X,
  BadgeCheck,
  Info,
  ChevronRight,
  TriangleAlert,
} from '@lucide/vue'
import { bands, active } from './timeline'
import { type Policy, type Plan, labels, type Run, type Task, time, palette } from './data'
const props = defineProps<{ run: Run; parent?: Run; selected: Policy }>()
const emit = defineEmits<{ select: [Policy] }>()
const focus = ref('')
const zoom = ref(1)
const p = computed(() => props.run.problem)
const r = computed(() => props.run.result)
const e = computed(() => props.run.incident)
const edd = computed(() => props.selected === 'edd')
const policies = computed(() => {
  const result = r.value
  const options: [Policy, Plan | null][] = [
    ['cost', result.weighted_search?.plan ?? result.optimized],
    ['late_jobs', result.late_first?.plan ?? null],
    ['edd', result.baseline],
    ['spt', result.spt],
    ['repair', result.repair],
  ]
  return options.flatMap(([key, plan]) => (plan ? [{ key, plan, label: labels[key] }] : []))
})
const plan = computed(
  () => policies.value.find((x) => x.key === props.selected)?.plan ?? r.value.optimized,
)
const search = computed(() =>
  props.selected === 'late_jobs'
    ? r.value.late_first
    : props.selected === 'cost'
      ? r.value.weighted_search
      : null,
)
const heuristic = computed(() => ['edd', 'spt', 'repair'].includes(props.selected))
const phaseName: Record<string, string> = {
  OPTIMAL: 'tối ưu',
  FEASIBLE: 'khả thi',
  SKIPPED: 'bỏ qua',
  UNKNOWN: 'hết giờ',
}
const closed = computed(() =>
  Object.fromEntries(
    Object.keys(p.value.machines).map((m) => [m, bands(props.run, m, columns.value * unit.value)]),
  ),
)
const items = computed(() => plan.value.tasks)
const current = computed(() => plan.value.metrics)
const base = computed(() => r.value.baseline.metrics)
const status = computed(
  () =>
    ({
      OPTIMAL: 'Đã chứng minh tối ưu',
      FEASIBLE: 'Có nghiệm khả thi',
      FALLBACK: 'Dùng lịch tham chiếu',
    })[search.value?.status ?? r.value.status],
)
const maxTime = computed(() =>
  Math.max(
    ...policies.value.map((x) => x.plan.metrics.makespan),
    ...props.run.events.map((x) => x.at + x.duration),
  ),
)
const unit = computed(
  () =>
    [5, 10, 15, 30, 60, 120, 240, 480, 720, 1440, 2880, 5760, 11520, 23040, 46080].find(
      (n) => maxTime.value <= n * 8,
    ) ?? 46080,
)
const columns = computed(() => Math.ceil(maxTime.value / unit.value))
const pct = (n: number) => (n / (columns.value * unit.value)) * 100 + '%'
const job = (id: string) => p.value.jobs.find((j) => j.id === id)!
const color = (id: string) => palette[p.value.jobs.findIndex((j) => j.id === id) % palette.length]
const choice = computed(() => p.value.jobs.find((j) => j.id === focus.value))
const onMachine = (m: string) => items.value.filter((t) => t.machine === m)
const onJob = (id: string) => items.value.filter((t) => t.job === id)
const differences = computed(() => {
  const event = e.value
  if (!props.parent || !event) return []
  return props.parent.result.optimized.tasks.flatMap((before) => {
    const after = items.value.find((t) => t.job === before.job && t.index === before.index)!
    if (
      before.start === after.start &&
      before.machine === after.machine &&
      before.end === after.end
    )
      return []
    return [
      {
        before,
        after,
        reason:
          before.start < event.at
            ? 'Tạm dừng'
            : before.machine === after.machine
              ? 'Đổi giờ'
              : 'Đổi máy',
      },
    ]
  })
})
function activity(m: string) {
  const work = onMachine(m).reduce((a, t) => a + job(t.job).steps[t.index].times[m], 0)
  return Math.round((100 * work) / current.value.makespan)
}
function toggle(id: string) {
  focus.value = focus.value === id ? '' : id
}
function pieces(t: Task) {
  return active(t, closed.value[t.machine])
}
function describe(t: Task) {
  return (
    t.job +
    ' · ' +
    job(t.job).name +
    ' / ' +
    job(t.job).steps[t.index].name +
    ' · ' +
    time(t.start) +
    ' – ' +
    time(t.end)
  )
}
const stats = computed(() => {
  const m = current.value,
    b = base.value
  return [
    {
      label: 'Giao đúng hạn',
      val: p.value.jobs.length - m.late_jobs,
      unit: '/ ' + p.value.jobs.length + ' đơn',
      delta: b.late_jobs - m.late_jobs,
      tag: 'đơn',
      icon: CircleCheck,
      good: 1,
    },
    {
      label: 'Tổng trễ',
      val: m.tardiness,
      unit: 'phút',
      delta: m.tardiness - b.tardiness,
      tag: 'phút',
      icon: Timer,
      good: -1,
    },
    {
      label: 'Hoàn tất lô',
      val: time(m.makespan),
      unit: '',
      delta: m.makespan - b.makespan,
      tag: 'phút',
      icon: Clock3,
      good: -1,
    },
    {
      label: 'Điểm mục tiêu',
      val: m.cost.toLocaleString('vi'),
      unit: '',
      delta: m.cost - b.cost,
      tag: 'điểm',
      icon: ChartNoAxesColumn,
      good: -1,
    },
  ]
})
watch(
  () => props.run.id,
  () => {
    focus.value = ''
    zoom.value = 1
  },
)
</script>
<template>
  <section v-if="e" class="alert-line">
    <TriangleAlert :size="18" /><span
      ><b>{{ p.machines[e.machine] }}</b> dừng từ {{ time(e.at) }} đến
      {{ time(e.at + e.duration) }}. Đã đổi giờ hoặc máy cho {{ current.changes }} công đoạn chưa
      chạy.</span
    >
  </section>
  <details v-if="parent && differences.length" class="panel differences">
    <summary>
      <ChevronRight :size="16" />Đối chiếu với lịch trước · {{ differences.length }} công đoạn bị
      ảnh hưởng
    </summary>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>Đơn</th>
            <th>Công đoạn</th>
            <th>Trước sự cố</th>
            <th>Sau sự cố</th>
            <th>Thay đổi</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="{ before, after, reason } in differences"
            :key="before.job + ':' + before.index"
          >
            <td>{{ before.job }}</td>
            <td>{{ job(before.job).steps[before.index].name }}</td>
            <td>{{ before.machine }} · {{ time(before.start) }} – {{ time(before.end) }}</td>
            <td>{{ after.machine }} · {{ time(after.start) }} – {{ time(after.end) }}</td>
            <td>{{ reason }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </details>
  <section class="metrics panel">
    <div v-for="s in stats" :key="s.label" class="metric">
      <div class="row subtle"><component :is="s.icon" :size="17" />{{ s.label }}</div>
      <div class="number">
        {{ s.val }} <small>{{ s.unit }}</small>
      </div>
      <div
        class="comparison"
        :class="!edd && s.delta ? (s.delta * s.good > 0 ? 'better' : 'worse') : ''"
      >
        <template v-if="edd">Lịch tham chiếu EDD</template>
        <template v-else-if="s.delta"
          ><b>{{ s.delta > 0 ? '+' : '−' }}{{ Math.abs(s.delta) }} {{ s.tag }}</b> so với
          EDD</template
        >
        <template v-else>Bằng lịch EDD</template>
      </div>
    </div>
  </section>
  <section class="panel schedule">
    <div class="panel-title">
      <h2>Phân bổ máy</h2>
      <div class="row actions">
        <div class="switch">
          <button
            v-for="opt in policies"
            :key="opt.key"
            :class="{ active: selected === opt.key }"
            @click="emit('select', opt.key)"
          >
            {{ opt.label }}
          </button>
        </div>
        <div class="row zoom">
          <button
            class="icon"
            aria-label="Thu nhỏ"
            title="Thu nhỏ"
            :disabled="zoom === 1"
            @click="zoom--"
          >
            <ZoomOut :size="17" />
          </button>
          <button
            class="icon"
            aria-label="Phóng to"
            title="Phóng to"
            :disabled="zoom === 4"
            @click="zoom++"
          >
            <ZoomIn :size="17" />
          </button>
        </div>
      </div>
    </div>
    <div class="scroll">
      <div class="grid" :style="{ width: zoom * 100 + '%' }">
        <div class="axis line">
          <div class="lane-name">Máy / Tải</div>
          <div class="track">
            <span v-for="n in columns" :key="n" :style="{ left: pct((n - 1) * unit) }">{{
              time((n - 1) * unit)
            }}</span>
            <span class="last">{{ time(columns * unit) }}</span>
          </div>
        </div>
        <div v-for="(name, m) in p.machines" :key="m" class="line">
          <div class="lane-name">
            <i>{{ m }}</i>
            <div>
              {{ name }}
              <div class="util">
                <div><b :style="{ width: activity(m) + '%' }"></b></div>
                {{ activity(m) }}%
              </div>
            </div>
          </div>
          <div class="track" :style="{ backgroundSize: pct(unit) + ' 100%' }">
            <template v-for="t in onMachine(m)" :key="t.job + '-' + t.index">
              <button
                v-for="[s, end] in pieces(t)"
                :key="s"
                class="block"
                :aria-label="describe(t)"
                :title="describe(t)"
                :class="{ dim: focus && focus !== t.job, selected: focus === t.job }"
                :style="{
                  left: pct(s),
                  width: pct(end - s),
                  '--fill': color(t.job)[0],
                  '--text': color(t.job)[1],
                  '--edge': color(t.job)[2],
                }"
                @click="toggle(t.job)"
              >
                <span>{{
                  ((end - s) / (unit * columns)) * zoom > 0.071 ? t.job : t.job.replace('DH-', '')
                }}</span>
              </button>
            </template>
            <div
              v-for="(band, i) in closed[m]"
              :key="i"
              :class="['band', band.kind]"
              :style="{ left: pct(band.a), width: pct(band.b - band.a) }"
              :title="band.title + ' · ' + time(band.a) + ' – ' + time(band.b)"
            >
              {{ band.title }}
            </div>
            <div v-if="e" class="mark" :style="{ left: pct(e.at) }"></div>
          </div>
        </div>
      </div>
    </div>
    <div class="legend">
      <button
        v-for="j in p.jobs"
        :key="j.id"
        :title="j.name"
        :class="{ muted: focus && focus !== j.id, chosen: focus === j.id }"
        @click="toggle(j.id)"
      >
        <i :style="{ background: color(j.id)[2] }"></i>{{ j.id }}
      </button>
    </div>
    <div v-if="choice" class="detail">
      <div class="row">
        <b>{{ choice.id }} · {{ choice.name }}</b> Hạn {{ time(choice.due) }}
        <button class="icon right" aria-label="Bỏ chọn" @click="focus = ''">
          <X :size="18" />
        </button>
      </div>
      <div class="route">
        <div v-for="t in onJob(choice.id)" :key="t.index">
          <strong>{{ choice.steps[t.index].name }} · {{ t.machine }}</strong
          >{{ time(t.start) }} – {{ time(t.end) }}
        </div>
      </div>
    </div>
  </section>
  <div class="solver">
    <span class="row"><BadgeCheck :size="17" />{{ heuristic ? labels[selected] : status }}</span>
    <span v-if="search"
      ><template v-for="(phase, i) in search.phases" :key="i"
        >{{ i ? ' · ' : '' }}{{ phase.objective === 'cost' ? 'Điểm' : 'Đơn trễ' }} ·
        {{ phaseName[phase.status] }} · cận {{ phase.bound }} · {{ phase.elapsed_ms }} ms</template
      ></span
    >
    <span v-else-if="heuristic">{{
      selected === 'repair'
        ? 'Giữ máy và thứ tự, chỉ dời muộn khi cần.'
        : selected === 'spt'
          ? 'Khi cùng giờ, ưu tiên việc có thời lượng ngắn nhất.'
          : 'Khi cùng giờ, ưu tiên đơn đến hạn trước.'
    }}</span>
    <span v-else>Cận dưới {{ r.lower_bound }} · {{ r.elapsed_ms }} ms</span>
    <details>
      <summary><Info :size="15" /> Cách tính điểm</summary>
      <p>
        Điểm càng thấp càng tốt. Mỗi phút trễ nhân hệ số ưu tiên của đơn và nhân 10. Cộng thêm số
        phút từ đầu ca đến khi xong lô và {{ r.penalty }} điểm mỗi lần đổi máy hoặc giờ bắt đầu của
        một công đoạn chưa chạy. Tải máy là tỷ lệ thời gian gia công trên thời gian hoàn tất lô.
      </p>
    </details>
  </div>
  <section class="panel compare">
    <div class="panel-title">
      <h2>So sánh phương án</h2>
      <span class="subtle">Đã chốt · {{ labels[r.priority] }}</span>
    </div>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>Phương án</th>
            <th>Đơn trễ</th>
            <th>Trễ (phút)</th>
            <th>Trễ có trọng số</th>
            <th>Đổi máy</th>
            <th>Đổi giờ</th>
            <th>Đổi bất kỳ</th>
            <th>Điểm</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="opt in policies" :key="opt.key" :class="{ picked: opt.key === selected }">
            <td>
              <button
                class="text-btn"
                @click="emit('select', opt.key)"
                :aria-label="'Xem ' + opt.label"
              >
                {{ opt.label }}
              </button>
            </td>
            <td
              v-for="n in [
                'late_jobs',
                'tardiness',
                'weighted',
                'switches',
                'shifts',
                'changes',
                'cost',
              ] as const"
              :key="n"
            >
              {{ opt.plan.metrics[n] }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
  <section class="panel">
    <div class="panel-title">
      <h2>Tiến độ đơn hàng</h2>
      <span class="subtle">{{ p.jobs.length }} đơn</span>
    </div>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>Mã đơn</th>
            <th>Sản phẩm</th>
            <th>Ưu tiên</th>
            <th>Hạn giao</th>
            <th>Hoàn tất</th>
            <th>Kết quả</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="j in p.jobs" :key="j.id">
            <td>
              <button class="legend-btn" @click="toggle(j.id)">
                <i :style="{ background: color(j.id)[2] }"></i>{{ j.id }}
              </button>
            </td>
            <td>{{ j.name }}</td>
            <td>×{{ j.weight }}</td>
            <td>{{ time(j.due) }}</td>
            <td>{{ time(onJob(j.id).at(-1)!.end) }}</td>
            <td>
              <span v-if="onJob(j.id).at(-1)!.end > j.due" class="pill late"
                >Trễ {{ onJob(j.id).at(-1)!.end - j.due }} phút</span
              ><span v-else class="pill">Đúng hạn</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
