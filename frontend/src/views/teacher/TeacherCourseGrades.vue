<template>
  <div class="page-container" v-loading="loading">
    <!-- Sub-Navigation Tabs -->
    <div class="subnav-tabs">
      <router-link :to="`/teacher/courses/${courseId}/quizzes`" class="subnav-item">
        组卷与测验管理
      </router-link>
      <router-link :to="`/teacher/courses/${courseId}/questions`" class="subnav-item">
        题库管理
      </router-link>
      <router-link :to="`/teacher/courses/${courseId}/grades`" class="subnav-item is-active">
        课程成绩统计看板
      </router-link>
    </div>

    <div class="page-header">
      <div>
        <h1 class="page-title">课程成绩统计看板</h1>
        <p class="page-subtitle">
          当前加权公式：作业 {{ Math.round((stats?.summary.effective_hw_weight ?? 0.4) * 100) }}% +
          测验 {{ Math.round((stats?.summary.effective_quiz_weight ?? 0.6) * 100) }}%（单项缺失自动折算 100%）
        </p>
      </div>
      <div class="header-actions">
        <el-select
          v-model="selectedClassId"
          placeholder="全部教学班级"
          clearable
          style="width: 180px"
          @change="loadStats"
        >
          <el-option
            v-for="c in stats?.class_stats || []"
            :key="c.class_id"
            :label="c.class_name"
            :value="c.class_id"
          />
        </el-select>
        <el-button plain @click="handleExport('csv')">导出 CSV</el-button>
        <el-button type="primary" @click="handleExport('xlsx')">
          <el-icon><Download /></el-icon>
          导出 XLSX
        </el-button>
      </div>
    </div>

    <!-- 4 KPI Cards -->
    <div class="kpi-grid">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">在修 / 已评人数</div>
          <div class="kpi-value">
            {{ stats?.summary.student_count ?? 0 }}
            <span class="kpi-slash">/ {{ stats?.summary.graded_count ?? 0 }}</span>
          </div>
          <div class="kpi-sub">已产生综合成绩学生数</div>
        </div>
        <div class="kpi-icon" style="background: #eaf0f8; color: #1b365d">
          <el-icon><User /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">课程平均分</div>
          <div class="kpi-value">{{ formatScore(stats?.summary.avg_score) }}</div>
          <div class="kpi-sub">
            最高 {{ formatScore(stats?.summary.max_score) }} · 最低 {{ formatScore(stats?.summary.min_score) }}
          </div>
        </div>
        <div class="kpi-icon" style="background: #e6f4ff; color: #2b6cb0">
          <el-icon><DataAnalysis /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">课程及格率</div>
          <div class="kpi-value">{{ stats?.summary.pass_rate ?? 0 }}%</div>
          <div class="kpi-sub">综合成绩 ≥ 60 分占比</div>
        </div>
        <div class="kpi-icon" style="background: #f0fdf4; color: #15803d">
          <el-icon><CircleCheck /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">课程优秀率</div>
          <div class="kpi-value">{{ stats?.summary.excellent_rate ?? 0 }}%</div>
          <div class="kpi-sub">综合成绩 ≥ 85 分占比</div>
        </div>
        <div class="kpi-icon" style="background: #fffbeb; color: #d97706">
          <el-icon><Trophy /></el-icon>
        </div>
      </div>
    </div>

    <!-- Dual ECharts Row -->
    <div class="charts-grid">
      <section class="surface-card">
        <div class="section-header">
          <h2 class="section-title">综合成绩分数段分布</h2>
        </div>
        <div ref="distChartRef" class="chart-box" />
      </section>

      <section class="surface-card">
        <div class="section-header">
          <h2 class="section-title">知识点测验平均得分率</h2>
        </div>
        <div v-show="stats?.knowledge_point_stats?.length" ref="kpChartRef" class="chart-box" />
        <el-empty
          v-if="!stats?.knowledge_point_stats?.length"
          description="暂无已判分测验答题数据"
          :image-size="76"
        />
      </section>
    </div>

    <!-- Class Summary Table -->
    <section class="surface-card" style="margin-bottom: 18px">
      <div class="section-header">
        <h2 class="section-title">分班级成绩汇总</h2>
      </div>
      <el-table :data="stats?.class_stats || []" stripe>
        <el-table-column prop="class_name" label="班级" width="140" />
        <el-table-column prop="major_name" label="所属专业" min-width="170" />
        <el-table-column prop="student_count" label="在修人数" width="100" />
        <el-table-column prop="graded_count" label="已评人数" width="100" />
        <el-table-column label="均分" width="100">
          <template #default="{ row }">{{ formatScore(row.avg_score) }}</template>
        </el-table-column>
        <el-table-column label="最高 / 最低" width="130">
          <template #default="{ row }">
            {{ formatScore(row.max_score) }} / {{ formatScore(row.min_score) }}
          </template>
        </el-table-column>
        <el-table-column label="及格率" width="100">
          <template #default="{ row }">{{ row.pass_rate }}%</template>
        </el-table-column>
        <el-table-column label="优秀率" width="100">
          <template #default="{ row }">{{ row.excellent_rate }}%</template>
        </el-table-column>
      </el-table>
    </section>

    <!-- Student Score Table -->
    <section class="surface-card">
      <div class="section-header">
        <h2 class="section-title">学生个人成绩明细</h2>
      </div>
      <el-table :data="stats?.students || []" stripe>
        <el-table-column prop="student_no" label="学号" width="110" />
        <el-table-column prop="real_name" label="姓名" width="110" />
        <el-table-column prop="class_name" label="班级" width="120" />
        <el-table-column prop="major_name" label="专业" min-width="160" />
        <el-table-column label="作业均分" width="120">
          <template #default="{ row }">{{ formatScore(row.avg_homework_score) }}</template>
        </el-table-column>
        <el-table-column label="测验均分" width="120">
          <template #default="{ row }">{{ formatScore(row.avg_quiz_score) }}</template>
        </el-table-column>
        <el-table-column label="综合成绩" width="120">
          <template #default="{ row }">
            <strong :style="{ color: (row.final_score ?? 100) < 60 ? '#dc2626' : '#1b365d' }">
              {{ formatScore(row.final_score) }}
            </strong>
          </template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { exportCourseGradesApi, getTeacherCourseGradeStatsApi } from '@/api/quiz'
import type { TeacherCourseGradeStatsData } from '@/types'

const route = useRoute()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const selectedClassId = ref<number | undefined>(undefined)
const stats = ref<TeacherCourseGradeStatsData | null>(null)

const distChartRef = ref<HTMLDivElement | null>(null)
const kpChartRef = ref<HTMLDivElement | null>(null)
let distChart: echarts.ECharts | null = null
let kpChart: echarts.ECharts | null = null

function formatScore(v?: number | null) {
  return v === null || v === undefined ? '-' : Number(v).toFixed(1)
}

function renderCharts() {
  if (!stats.value) return
  if (distChartRef.value) {
    if (!distChart) distChart = echarts.init(distChartRef.value)
    const dist = stats.value.score_distribution || []
    distChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 40, right: 20, top: 24, bottom: 32 },
      xAxis: {
        type: 'category',
        data: dist.map((d) => d.label),
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisLabel: { color: '#475569' }
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } }
      },
      series: [
        {
          name: '人数',
          type: 'bar',
          barWidth: '42%',
          data: dist.map((d, idx) => ({
            value: d.count,
            itemStyle: {
              borderRadius: [6, 6, 0, 0],
              color: idx === 0 ? '#dc2626' : idx >= 3 ? '#1b365d' : '#3b82f6'
            }
          }))
        }
      ]
    })
  }

  if (kpChartRef.value && stats.value.knowledge_point_stats?.length) {
    if (!kpChart) kpChart = echarts.init(kpChartRef.value)
    const kps = stats.value.knowledge_point_stats
    kpChart.setOption({
      tooltip: { trigger: 'axis', valueFormatter: (val: unknown) => `${val}%` },
      grid: { left: 130, right: 32, top: 18, bottom: 26 },
      xAxis: {
        type: 'value',
        max: 100,
        axisLabel: { formatter: '{value}%', color: '#475569' },
        splitLine: { lineStyle: { color: '#e2e8f0', type: 'dashed' } }
      },
      yAxis: {
        type: 'category',
        data: kps.map((k) => k.knowledge_point_name),
        axisLabel: { color: '#334155', width: 115, overflow: 'truncate' }
      },
      series: [
        {
          name: '平均得分率',
          type: 'bar',
          barWidth: 16,
          data: kps.map((k) => ({
            value: k.score_rate,
            itemStyle: {
              borderRadius: [0, 6, 6, 0],
              color: k.score_rate < 60 ? '#dc2626' : k.score_rate < 80 ? '#d97706' : '#0d9488'
            }
          }))
        }
      ]
    })
  }
}

function handleResize() {
  distChart?.resize()
  kpChart?.resize()
}

async function loadStats() {
  if (!courseId.value) return
  loading.value = true
  try {
    stats.value = await getTeacherCourseGradeStatsApi(courseId.value, selectedClassId.value)
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

async function handleExport(fmt: 'csv' | 'xlsx') {
  try {
    await exportCourseGradesApi(courseId.value, fmt, selectedClassId.value)
    ElMessage.success(`成绩报表（${fmt.toUpperCase()}）已开始下载`)
  } catch {
    ElMessage.error('导出失败，请稍后重试')
  }
}

watch(courseId, () => {
  selectedClassId.value = undefined
  loadStats()
})

onMounted(() => {
  loadStats()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  distChart?.dispose()
  kpChart?.dispose()
})
</script>

<style scoped>
.subnav-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 18px;
  padding: 6px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  width: fit-content;
}

.subnav-item {
  padding: 7px 16px;
  border-radius: 7px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-secondary);
}

.subnav-item:hover {
  color: var(--navy-800);
  background: var(--navy-50);
}

.subnav-item.is-active {
  background: var(--navy-800);
  color: #ffffff;
}

.header-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.kpi-slash {
  font-size: 16px;
  font-weight: 500;
  color: var(--text-muted);
}

.charts-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
  margin-bottom: 18px;
}

.chart-box {
  width: 100%;
  height: 280px;
}

@media (max-width: 960px) {
  .charts-grid {
    grid-template-columns: 1fr;
  }
}
</style>
