<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { ArrowDownToLine } from '@lucide/vue'
import { studyFile, labels, type Policy } from './data'
const data = ref<Record<string, string>[]>([])
const error = ref('')
const size = ref('')
const machine = ref('')
const selected = ref(15)
const noisy = ref(false)
onMounted(async () => {
  try {
    const response = await fetch(studyFile)
    if (!response.ok) throw new Error()
    // The internal study schema contains only codes, numeric fields and blanks.
    const [header, ...rows] = (await response.text()).trim().split(/\r?\n/)
    const fields = header.split(',')
    data.value = rows.map((line) => {
      const values = line.split(',')
      return Object.fromEntries(fields.map((k, i) => [k, values[i]]))
    })
  } catch {
    error.value = 'Không tải được bảng thực nghiệm. Kiểm tra tệp docs/study.csv.'
  }
})
function summarize(policy: Policy, penalty: number) {
  const rows = data.value.filter(
    (x) =>
      (!size.value || size.value === x.size) &&
      (!machine.value || machine.value === x.machine) &&
      x.policy === policy &&
      Number(x.penalty) === penalty,
  )
  const sum = (k: string) => rows.reduce((a, x) => a + Number(x[k]), 0)
  const times = rows.map((r) => Number(r.policy_ms)).sort((a, b) => a - b)
  return {
    policy,
    penalty,
    n: rows.length,
    count: sum('size'),
    late: sum(noisy.value ? 'sim_late' : 'late_jobs'),
    delay: sum(noisy.value ? 'sim_tardiness' : 'tardiness'),
    weighted: sum('weighted'),
    changes: sum('changes'),
    p95: (times[Math.ceil(times.length * 0.95) - 1] ?? 0).toLocaleString('vi', {
      maximumFractionDigits: 2,
    }),
    opt: rows.filter((x) => x.status === 'OPTIMAL').length,
  }
}
const methods: Policy[] = ['cost', 'late_jobs', 'edd', 'spt', 'repair']
const table = computed(() => methods.map((m) => summarize(m, 15)))
const series = computed(() => [0, 5, 15, 50, 100].map((n) => summarize('cost', n)))
const maxX = computed(() => Math.max(...series.value.map((v) => v.changes), 1))
const maxY = computed(() => Math.max(...series.value.map((v) => v.weighted), 1))
const active = computed(() => series.value.find((v) => v.penalty === selected.value)!)
</script>
<template>
  <p v-if="error" class="alert-line">{{ error }}</p>
  <template v-else-if="data.length">
    <section class="panel experiments">
      <div class="panel-title">
        <div class="inputs">
          <label
            >Cỡ lô<select v-model="size">
              <option value="">Tất cả cỡ lô</option>
              <option v-for="n in [5, 8, 12]" :key="n" :value="String(n)">{{ n }} đơn</option>
            </select></label
          >
          <label
            >Máy dừng<select v-model="machine">
              <option value="">Tất cả sự cố</option>
              <option value="U1">U1 · 09:30</option>
              <option value="C1">C1 · 09:00</option>
            </select></label
          >
        </div>
        <a class="btn" :href="studyFile" download="study.csv"
          ><ArrowDownToLine :size="16" />Tải dữ liệu gốc</a
        >
      </div>
      <div class="panel-title">
        <h2>{{ table[0].n }} lịch gốc · {{ table[0].count }} đơn</h2>
        <div class="switch">
          <button :class="{ active: !noisy }" @click="noisy = false">Theo kế hoạch</button
          ><button :class="{ active: noisy }" @click="noisy = true">
            Thời lượng dao động ±20%
          </button>
        </div>
      </div>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>Phương án</th>
              <th>Đúng hạn</th>
              <th>Đơn trễ</th>
              <th>Tổng trễ (phút)</th>
              <th>p95 (ms)</th>
              <th>Chứng minh tối ưu</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="v in table"
              :key="v.policy"
              :class="{ picked: v.late === Math.min(...table.map((x) => x.late)) }"
            >
              <td>
                <b>{{ labels[v.policy] }}</b>
              </td>
              <td>{{ v.count - v.late }}</td>
              <td>{{ v.late }}</td>
              <td>{{ v.delay.toLocaleString('vi') }}</td>
              <td>{{ v.p95 }}</td>
              <td>
                {{
                  ['cost', 'late_jobs'].includes(v.policy) ? v.opt + ' / ' + v.n : 'Không áp dụng'
                }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="study-foot">
        Mức phạt 15 điểm mỗi lần đổi. Nền xanh đánh dấu phương án có ít đơn trễ nhất. p95 và chứng
        nhận tối ưu luôn tính lúc lập kế hoạch. Thử nghiệm dao động chỉ thay thời lượng các bước
        chưa chạy.
      </p>
    </section>
    <section class="panel trade">
      <div class="panel-title">
        <h2>Phí thay đổi và độ trễ</h2>
        <span class="subtle">CP-SAT · Theo kế hoạch</span>
      </div>
      <div class="trade-grid">
        <div>
          <div class="chart-key"><span>Thay đổi</span><span>Phút trễ có trọng số</span></div>
          <button
            v-for="v in series"
            :key="v.penalty"
            @click="selected = v.penalty"
            :class="{ picked: selected === v.penalty }"
          >
            <b>{{ v.penalty }} đ</b>
            <div>
              <div><i :style="{ width: (v.changes / maxX) * 100 + '%' }"></i>{{ v.changes }}</div>
              <div><i :style="{ width: (v.weighted / maxY) * 100 + '%' }"></i>{{ v.weighted }}</div>
            </div>
          </button>
        </div>
        <div class="insight">
          <h3>Phạt {{ active.penalty }} điểm mỗi lần đổi</h3>
          <p>
            {{ active.changes }} công đoạn đổi máy hoặc giờ bắt đầu. Tổng trễ có trọng số là
            {{ active.weighted.toLocaleString('vi') }} phút.
          </p>
          <p>
            Chọn một mức phạt để xem kết quả. Mỗi màu có thang đo riêng. Các mức cùng dùng một tập
            lịch trước sự cố.
          </p>
        </div>
      </div>
    </section>
  </template>
</template>
<style scoped>
.experiments {
  margin-bottom: 18px;
}
.inputs label {
  min-width: 126px;
}
.study-foot {
  font-size: 12px;
  color: var(--soft);
  padding: 16px 24px;
  border-top: 1px solid var(--line);
}
.trade-grid {
  display: grid;
  grid-template-columns: 2fr 1fr;
  align-items: center;
  padding: 0 24px 21px;
  gap: 32px;
}
.trade-grid button {
  display: flex;
  width: 100%;
  padding: 8px;
  border-radius: 8px;
  font-size: 12px;
  text-align: left;
}
.trade-grid button:hover {
  background: #f4f7ff;
}
.trade-grid b {
  width: 45px;
}
.trade-grid button > div {
  flex: 1;
}
.trade-grid button > div > div {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-right: 48px;
}
.trade-grid i {
  background: #4767ed;
  display: block;
  height: 9px;
  border-radius: 2px;
  flex-shrink: 0;
}
.trade-grid button > div > div + div i {
  background: #0b9983;
}
.chart-key {
  display: flex;
  gap: 14px;
  font-size: 11px;
  margin: 0 0 10px;
}
.chart-key span:before {
  content: '';
  display: inline-block;
  width: 10px;
  height: 10px;
  background: #4767ed;
  margin-right: 6px;
  border-radius: 2px;
}
.chart-key span + span:before {
  background: #0b9983;
}
.insight {
  background: #f2f6fd;
  padding: 22px;
  border-radius: 10px;
}
.insight p {
  font-size: 13px;
  color: #485b75;
  margin-top: 12px;
}
@media (max-width: 760px) {
  .trade-grid {
    grid-template-columns: 1fr;
    gap: 18px;
    padding: 0 14px 18px;
  }
  .inputs {
    width: 100%;
  }
  .inputs label {
    min-width: 108px;
  }
}
</style>
