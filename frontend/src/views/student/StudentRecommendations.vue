<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">个性化课程推荐</h1>
      </div>
      <el-button plain @click="loadRecommendations">
        <el-icon><Refresh /></el-icon>
        刷新推荐
      </el-button>
    </div>

    <div v-loading="loading">
      <div v-if="items.length" class="rec-grid fx-wake-in">
        <div
          v-for="item in items"
          :key="item.course_id"
          class="rec-card border-beam-hover"
          v-spotlight="{ maxTilt: 2.4 }"
        >
          <span class="beam-ring" aria-hidden="true" />
          <div class="rec-card-top">
            <div class="rec-code-group">
              <span class="rec-code">{{ item.course_code }}</span>
              <span class="rec-hours">{{ item.credit ?? 0 }} 学分 · {{ item.total_hours ?? 0 }} 学时</span>
            </div>

            <div class="score-badge" :class="getScoreClass(item.match_score)">
              <span class="score-label">匹配分</span>
              <span class="score-num">{{ Number(item.match_score || 0).toFixed(1) }}</span>
            </div>
          </div>

          <h3 class="rec-title">{{ item.title }}</h3>
          <p class="rec-desc ellipsis-2">{{ item.description || '优质专业拓展课程，欢迎申请选修。' }}</p>

          <!-- Readable Reasons Box -->
          <div class="reason-box">
            <div class="reason-label">
              <el-icon><MagicStick /></el-icon>
              推荐理由
            </div>
            <div class="reason-text">{{ formatReasons(item.reasons) }}</div>
          </div>

          <div v-if="formatTeachers(item.teachers)" class="meta-line">
            <el-icon><User /></el-icon>
            <span>授课教师：{{ formatTeachers(item.teachers) }}</span>
          </div>

          <div class="tags-row">
            <el-tag
              v-for="major in item.target_majors || []"
              :key="`m-${major}`"
              size="small"
              type="primary"
              effect="light"
            >
              {{ major }}
            </el-tag>
            <el-tag
              v-for="tag in item.tags || []"
              :key="`t-${tag}`"
              size="small"
              effect="plain"
            >
              # {{ tag }}
            </el-tag>
          </div>

          <div class="rec-footer">
            <template v-if="item.enrollment_status === 'enrolled'">
              <el-button type="success" plain disabled style="width: 100%">
                <el-icon><CircleCheck /></el-icon>
                已注册该课程
              </el-button>
            </template>
            <template v-else-if="item.enrollment_status === 'pending'">
              <el-button type="warning" plain disabled style="width: 100%">
                <el-icon><Clock /></el-icon>
                已提交选课申请 · 待任课教师审核
              </el-button>
            </template>
            <template v-else>
              <el-button
                type="primary"
                style="width: 100%"
                :loading="applyingId === item.course_id"
                @click="handleApply(item)"
              >
                <el-icon><Plus /></el-icon>
                {{ item.enrollment_status === 'rejected' ? '重新申请选课' : '申请选课' }}
              </el-button>
            </template>
          </div>
        </div>
      </div>

      <div v-else class="surface-card">
        <el-empty description="当前所有可修课程均已注册，暂无新的推荐课程" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { requestEnrollCourseApi } from '@/api/course'
import { getRecommendedCoursesApi } from '@/api/recommendation'
import type { RecommendationCourseItem } from '@/types'

const loading = ref(false)
const items = ref<RecommendationCourseItem[]>([])
const applyingId = ref<number | null>(null)

function getScoreClass(score: number) {
  if (score >= 80) return 'score-high'
  if (score >= 60) return 'score-mid'
  return 'score-low'
}

function formatReasons(reasons: string | string[]) {
  if (Array.isArray(reasons)) {
    return reasons.filter(Boolean).join('；') || '全平台热门推荐课程'
  }
  return reasons || '全平台热门推荐课程'
}

function formatTeachers(teachers: RecommendationCourseItem['teachers']) {
  if (!teachers?.length) return ''
  return teachers
    .map((t) => (typeof t === 'string' ? t : t.real_name || t.name || ''))
    .filter(Boolean)
    .join('、')
}

async function loadRecommendations() {
  loading.value = true
  try {
    items.value = await getRecommendedCoursesApi()
  } finally {
    loading.value = false
  }
}

async function handleApply(item: RecommendationCourseItem) {
  applyingId.value = item.course_id
  try {
    await requestEnrollCourseApi(item.course_id)
    item.enrollment_status = 'pending'
    ElMessage.success(`已提交《${item.title}》选课申请，请等待任课教师审核`)
  } finally {
    applyingId.value = null
  }
}

onMounted(loadRecommendations)
</script>

<style scoped>
.rec-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 20px;
}

.rec-card {
  position: relative;
  background: var(--glass-surface-bg);
  backdrop-filter: blur(18px) saturate(175%);
  -webkit-backdrop-filter: blur(18px) saturate(175%);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--glass-shadow);
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: transform 0.22s ease, box-shadow 0.24s ease, background 0.24s ease;
}

.rec-card:hover {
  transform: translateY(-2px);
  background: var(--glass-surface-hover-bg);
  box-shadow: var(--glass-shadow-hover);
}

.rec-card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.rec-code-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rec-code {
  display: inline-block;
  align-self: flex-start;
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 3px 9px;
  border-radius: 6px;
}

.rec-hours {
  font-size: 12px;
  color: var(--text-muted);
}

.score-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 5px 12px;
  border-radius: 10px;
  min-width: 68px;
}

.score-high {
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #047857;
}

.score-mid {
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1d4ed8;
}

.score-low {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  color: #475569;
}

.score-label {
  font-size: 10px;
  font-weight: 600;
}

.score-num {
  font-size: 18px;
  font-weight: 800;
  line-height: 1.2;
}

.rec-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
}

.rec-desc {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.55;
}

.reason-box {
  background: var(--glass-inner-tint);
  border: 1px solid rgba(191, 219, 254, 0.55);
  border-radius: 10px;
  padding: 10px 12px;
}

.reason-label {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 4px;
}

.reason-text {
  font-size: 12.5px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.meta-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.rec-footer {
  margin-top: auto;
  padding-top: 8px;
}
</style>
