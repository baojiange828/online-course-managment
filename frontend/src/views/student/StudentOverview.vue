<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">学习概览</h1>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadOverview">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="router.push('/student/courses')">
          <el-icon><Reading /></el-icon>
          我的课程
        </el-button>
      </div>
    </div>

    <!-- Top 1-Row 4-Column Compact KPI Cards -->
    <div class="kpi-grid fx-wake-in">
      <div class="kpi-card border-beam-hover clickable" v-spotlight @click="router.push('/student/courses')">
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">已选课程数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.enrolled_course_count ?? 0" />
          </div>
          <div class="kpi-sub">本学期在修课程</div>
        </div>
        <div class="kpi-icon" style="background: rgba(234, 240, 248, 0.85); color: #1b365d">
          <el-icon><Reading /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">待提交作业</div>
          <div
            class="kpi-value"
            :style="{ color: (overview?.pending_homework_count ?? 0) > 0 ? '#dc2626' : '#1b365d' }"
          >
            <CountUp :value="overview?.pending_homework_count ?? 0" />
          </div>
          <div class="kpi-sub">待提交课程作业</div>
        </div>
        <div class="kpi-icon" style="background: rgba(254, 242, 242, 0.88); color: #dc2626">
          <el-icon><AlarmClock /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">平均学习进度</div>
          <div class="kpi-value">
            <CountUp :value="overview?.avg_progress_percent ?? 0" :decimals="1" suffix="%" />
          </div>
          <div class="kpi-sub">已完成课程资源占比</div>
        </div>
        <div class="kpi-icon" style="background: rgba(240, 253, 250, 0.88); color: #0d9488">
          <el-icon><TrendCharts /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">薄弱知识点</div>
          <div
            class="kpi-value"
            :style="{ color: (overview?.weak_kp_count ?? 0) > 0 ? '#d97706' : '#1b365d' }"
          >
            <CountUp :value="overview?.weak_kp_count ?? 0" />
          </div>
          <div class="kpi-sub">建议重点复习</div>
        </div>
        <div class="kpi-icon" style="background: rgba(255, 251, 235, 0.88); color: #d97706">
          <el-icon><Aim /></el-icon>
        </div>
      </div>
    </div>

    <!-- Main 60% / 40% Split Layout -->
    <div class="overview-split">
      <!-- Left 60%: Pending Homeworks -->
      <section class="surface-card pending-card">
        <div class="section-header">
          <h2 class="section-title">待提交作业总览</h2>
        </div>

        <div v-if="overview?.pending_homeworks?.length" class="hw-list">
          <div
            v-for="hw in overview.pending_homeworks"
            :key="hw.homework_id"
            class="hw-item"
            :class="{ 'is-urgent': hw.is_urgent || hw.is_overdue }"
          >
            <div class="hw-main">
              <div class="hw-top-row">
                <span class="hw-course-pill">{{ hw.course_title }}</span>
                <el-tag
                  v-if="hw.is_overdue"
                  type="danger"
                  effect="dark"
                  size="small"
                >
                  已逾期
                </el-tag>
                <el-tag
                  v-else-if="hw.is_urgent"
                  type="danger"
                  effect="light"
                  size="small"
                >
                  24h 临期预警
                </el-tag>
              </div>
              <div class="hw-title">{{ hw.homework_title }}</div>
              <div class="hw-meta">
                <span>截止时间：{{ formatDateTime(hw.deadline_at) }}</span>
                <span class="hw-countdown" :class="{ urgent: hw.is_urgent || hw.is_overdue }">
                  {{ formatRemainingTime(hw.remaining_seconds, hw.is_overdue) }}
                </span>
              </div>
            </div>

            <el-button
              :type="hw.is_urgent || hw.is_overdue ? 'danger' : 'primary'"
              plain
              size="small"
              @click="router.push(`/student/courses/${hw.course_id}/homeworks/${hw.homework_id}`)"
            >
              {{ hw.is_overdue ? '查看详情' : '去提交' }}
            </el-button>
          </div>
        </div>

        <el-empty v-else description="太棒了！当前暂无待提交的课程作业" :image-size="88" />
      </section>

      <!-- Right 40%: Course Progress + Weak Knowledge Points -->
      <div class="right-stack">
        <!-- Course Progress -->
        <section class="surface-card">
          <div class="section-header">
            <h2 class="section-title">各课实时学习进度</h2>
            <el-button link type="primary" size="small" @click="router.push('/student/courses')">
              全部课程
            </el-button>
          </div>

          <div v-if="overview?.course_progress?.length" class="progress-list">
            <div
              v-for="cp in overview.course_progress"
              :key="cp.course_id"
              class="progress-row"
              @click="router.push(`/student/courses/${cp.course_id}/resources`)"
            >
              <div class="progress-row-head">
                <div class="progress-course-name">
                  <span class="mini-code">{{ cp.course_code }}</span>
                  <span>{{ cp.title }}</span>
                </div>
                <span class="progress-num">
                  {{ cp.completed_resources }}/{{ cp.total_resources }} 节 · {{ formatPercent(cp.progress_percent) }}%
                </span>
              </div>
              <el-progress
                :percentage="Math.min(100, Math.round(cp.progress_percent || 0))"
                :stroke-width="8"
                :show-text="false"
                color="#1b365d"
              />
            </div>
          </div>

          <el-empty v-else description="暂未选修课程" :image-size="70">
            <el-button type="primary" size="small" @click="router.push('/student/recommendations')">
              浏览推荐课程
            </el-button>
          </el-empty>
        </section>

        <!-- Weak Knowledge Points -->
        <section class="surface-card">
          <div class="section-header">
            <h2 class="section-title">薄弱知识点提醒</h2>
          </div>

          <div v-if="overview?.weak_knowledge_points?.length" class="weak-list">
            <div
              v-for="kp in overview.weak_knowledge_points"
              :key="`${kp.course_id}-${kp.knowledge_point_id}`"
              class="weak-item"
            >
              <div class="weak-info">
                <div class="weak-name">{{ kp.knowledge_point_name }}</div>
                <div class="weak-sub">
                  {{ kp.course_title }} · 累计薄弱 {{ kp.weak_count }} 次
                </div>
              </div>
              <el-button
                link
                type="primary"
                size="small"
                @click="
                  router.push({
                    path: `/student/courses/${kp.course_id}/wrong-questions`,
                    query: { kpId: String(kp.knowledge_point_id) }
                  })
                "
              >
                去补习
              </el-button>
            </div>
          </div>

          <el-empty v-else description="暂无薄弱知识点，继续保持良好学习状态" :image-size="70" />
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import CountUp from '@/components/CountUp.vue'
import { getStudentOverviewApi } from '@/api/overview'
import type { StudentOverviewData } from '@/types'
import { formatDateTime, formatRemainingTime } from '@/utils/format'

const router = useRouter()
const loading = ref(false)
const overview = ref<StudentOverviewData | null>(null)
let tickTimer: number | null = null

function formatPercent(val?: number | null) {
  if (val === undefined || val === null || Number.isNaN(val)) return '0'
  return Number(val).toFixed(1).replace(/\.0$/, '')
}

async function loadOverview() {
  loading.value = true
  try {
    overview.value = await getStudentOverviewApi()
  } catch {
    // Error toast handled by interceptor
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadOverview()
  tickTimer = window.setInterval(() => {
    if (!overview.value?.pending_homeworks?.length) return
    overview.value.pending_homeworks.forEach((hw) => {
      if (!hw.is_overdue && hw.remaining_seconds > 0) {
        hw.remaining_seconds = Math.max(0, hw.remaining_seconds - 1)
        if (hw.remaining_seconds === 0) {
          hw.is_overdue = true
        } else if (hw.remaining_seconds <= 86400) {
          hw.is_urgent = true
        }
      }
    })
  }, 1000)
})

onBeforeUnmount(() => {
  if (tickTimer !== null) {
    window.clearInterval(tickTimer)
  }
})
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.clickable {
  cursor: pointer;
}

.overview-split {
  display: grid;
  grid-template-columns: 60% minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.pending-card {
  min-height: 440px;
}

.hw-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.hw-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid rgba(255, 255, 255, 0.85);
  background: var(--glass-inner-bg);
  box-shadow: 0 2px 10px rgba(27, 54, 93, 0.04);
  transition: all 0.18s ease;
}

.hw-item:hover {
  border-color: rgba(47, 90, 148, 0.35);
  background: rgba(255, 255, 255, 0.88);
}

.hw-item.is-urgent {
  border-color: #fca5a5;
  background: #fff8f8;
  box-shadow: inset 3px 0 0 #dc2626;
}

.hw-main {
  flex: 1;
  min-width: 0;
}

.hw-top-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.hw-course-pill {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 2px 8px;
  border-radius: 5px;
}

.hw-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 5px;
}

.hw-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.hw-countdown {
  font-weight: 600;
  color: var(--accent-blue);
}

.hw-countdown.urgent {
  color: #dc2626;
}

.right-stack {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.progress-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.progress-row {
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  background: var(--glass-inner-bg);
  cursor: pointer;
  transition: all 0.18s ease;
}

.progress-row:hover {
  border-color: rgba(47, 90, 148, 0.35);
  background: rgba(255, 255, 255, 0.88);
}

.progress-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.progress-course-name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-primary);
  min-width: 0;
}

.mini-code {
  font-size: 11px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 1px 6px;
  border-radius: 4px;
}

.progress-num {
  font-size: 12px;
  color: var(--text-secondary);
  white-space: nowrap;
}

.weak-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.weak-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #fffbeb;
  border: 1px solid #fde68a;
}

.weak-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-primary);
}

.weak-sub {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}

@media (max-width: 1080px) {
  .overview-split {
    grid-template-columns: 1fr;
  }
}
</style>
