<template>
  <div class="page-container" v-loading="loading">
    <!-- Sub-Navigation Tabs -->
    <div class="subnav-tabs">
      <router-link :to="`/student/courses/${courseId}/quizzes`" class="subnav-item">
        在线测验列表
      </router-link>
      <router-link :to="`/student/courses/${courseId}/grades`" class="subnav-item is-active">
        个人课程成绩概况
      </router-link>
    </div>

    <div class="page-header">
      <div>
        <h1 class="page-title">个人课程成绩概况</h1>
        <p class="page-subtitle">
          当前加权公式：作业 {{ Math.round((grades?.effective_hw_weight ?? 0.4) * 100) }}% +
          测验 {{ Math.round((grades?.effective_quiz_weight ?? 0.6) * 100) }}%
        </p>
      </div>
      <el-button plain @click="loadGrades">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
    </div>

    <!-- KPI Cards -->
    <div class="kpi-grid">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">课程综合成绩</div>
          <div class="kpi-value">{{ formatScore(grades?.final_score) }}</div>
          <div class="kpi-sub">作业与测验加权实时汇总</div>
        </div>
        <div class="kpi-icon" style="background: #eaf0f8; color: #1b365d">
          <el-icon><Trophy /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">作业平均分</div>
          <div class="kpi-value">{{ formatScore(grades?.avg_homework_score) }}</div>
          <div class="kpi-sub">已发布 {{ grades?.published_homework_count ?? 0 }} 次作业</div>
        </div>
        <div class="kpi-icon" style="background: #e6f4ff; color: #2b6cb0">
          <el-icon><EditPen /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">测验平均分</div>
          <div class="kpi-value">{{ formatScore(grades?.avg_quiz_score) }}</div>
          <div class="kpi-sub">已判分 {{ grades?.graded_quiz_count ?? 0 }} 场测验</div>
        </div>
        <div class="kpi-icon" style="background: #f0fdfa; color: #0d9488">
          <el-icon><DocumentChecked /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">本课错题数</div>
          <div
            class="kpi-value"
            :style="{ color: (grades?.wrong_questions?.length ?? 0) > 0 ? '#dc2626' : '#1b365d' }"
          >
            {{ grades?.wrong_questions?.length ?? 0 }}
          </div>
          <div class="kpi-sub">测验自动沉淀错题记录</div>
        </div>
        <div class="kpi-icon" style="background: #fef2f2; color: #dc2626">
          <el-icon><Warning /></el-icon>
        </div>
      </div>
    </div>

    <!-- Homework & Quiz Tables (Full-Width Stacked to Prevent Column Clipping) -->
    <div class="tables-stack">
      <section class="surface-card">
        <div class="section-header">
          <h2 class="section-title">课程作业成绩明细</h2>
        </div>
        <el-table :data="grades?.homework_items || []" stripe empty-text="暂无作业记录">
          <el-table-column prop="title" label="作业名称" min-width="200" />
          <el-table-column label="关联知识点" width="160">
            <template #default="{ row }">{{ row.knowledge_point_name || '-' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'published' ? 'success' : row.status === 'unsubmitted' ? 'info' : 'warning'" size="small">
                {{ hwStatusText(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="得分" width="120">
            <template #default="{ row }">
              <strong>{{ formatScore(row.final_score) }}</strong> / {{ row.max_score }}
            </template>
          </el-table-column>
          <el-table-column prop="teacher_comment" label="教师评语" min-width="220" show-overflow-tooltip />
          <el-table-column label="操作" width="100" fixed="right">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                size="small"
                @click="router.push(`/student/courses/${courseId}/homeworks/${row.homework_id}`)"
              >
                查看详情
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <section class="surface-card">
        <div class="section-header">
          <h2 class="section-title">在线测验成绩明细</h2>
        </div>
        <el-table :data="grades?.quiz_items || []" stripe empty-text="暂无测验记录">
          <el-table-column prop="title" label="测验名称" min-width="220" />
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="row.status === 'graded' ? 'success' : row.status === 'not_started' ? 'info' : 'warning'" size="small">
                {{ qzStatusText(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="最高得分" width="120">
            <template #default="{ row }">
              <strong>{{ formatScore(row.best_score) }}</strong> / {{ row.total_score }}
            </template>
          </el-table-column>
          <el-table-column label="客观题 / 主观题" width="150">
            <template #default="{ row }">
              {{ formatScore(row.objective_score) }} / {{ formatScore(row.subjective_score) }}
            </template>
          </el-table-column>
          <el-table-column label="已用次数" width="110">
            <template #default="{ row }">{{ row.attempt_count }} / {{ row.max_attempts }}</template>
          </el-table-column>
          <el-table-column label="操作" width="110" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="row.latest_attempt_id && row.status !== 'in_progress'"
                link
                type="primary"
                size="small"
                @click="router.push(`/student/courses/${courseId}/quizzes`)"
              >
                前往测验
              </el-button>
              <span v-else style="color: var(--text-muted); font-size: 12px">-</span>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>

    <!-- Wrong Questions Section -->
    <section class="surface-card" style="margin-top: 18px">
      <div class="section-header">
        <h2 class="section-title">本课错题记录与解析</h2>
        <el-tag type="warning" effect="plain" size="small">自动关联章节知识点</el-tag>
      </div>

      <div v-if="grades?.wrong_questions?.length" class="wq-list">
        <div v-for="wq in grades.wrong_questions" :key="wq.id" class="wq-card">
          <div class="wq-top">
            <el-tag size="small" type="danger" effect="light">错 {{ wq.wrong_count }} 次</el-tag>
            <el-tag size="small" effect="plain">{{ wq.chapter_title }}</el-tag>
            <el-tag size="small" type="warning" effect="light">知识点：{{ wq.knowledge_point_name }}</el-tag>
          </div>
          <div class="wq-stem">{{ wq.stem }}</div>
          <div class="wq-ans">
            <span><strong>最近错答：</strong>{{ formatAnswer(wq.last_wrong_answer_json, wq.question_type) }}</span>
            <span><strong>标准答案：</strong>{{ formatAnswer(wq.answer_json, wq.question_type) }}</span>
          </div>
          <div v-if="wq.analysis" class="wq-analysis">解析：{{ wq.analysis }}</div>
        </div>
      </div>

      <el-empty v-else description="太棒了！本课程暂无未掌握错题记录" :image-size="76" />
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getMyCourseGradesApi } from '@/api/quiz'
import type { QuestionType, StudentCourseGradesData } from '@/types'

const route = useRoute()
const router = useRouter()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const grades = ref<StudentCourseGradesData | null>(null)

function formatScore(v?: number | null) {
  return v === null || v === undefined ? '-' : Number(v).toFixed(1)
}

function hwStatusText(s: string) {
  return { unsubmitted: '未提交', submitted: '待批改', ai_grading: '评阅中', ai_draft: '待发布', published: '已发布' }[s] || s
}

function qzStatusText(s: string) {
  return { not_started: '未作答', in_progress: '作答中', submitted: '待判主观', graded: '已判分' }[s] || s
}

function formatAnswer(val: unknown, t: QuestionType) {
  if (val === null || val === undefined || val === '') return '（未作答）'
  if (t === 'true_false') return val === true || val === 'true' ? '正确' : '错误'
  if (Array.isArray(val)) return val.join('、')
  return String(val)
}

async function loadGrades() {
  if (!courseId.value) return
  loading.value = true
  try {
    grades.value = await getMyCourseGradesApi(courseId.value)
  } finally {
    loading.value = false
  }
}

watch(courseId, loadGrades)
onMounted(loadGrades)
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

.tables-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.wq-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.wq-card {
  padding: 14px 16px;
  border: 1px solid #fed7aa;
  border-radius: 8px;
  background: #fffcf7;
}

.wq-top {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.wq-stem {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.wq-ans {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.wq-analysis {
  font-size: 12.5px;
  color: var(--navy-800);
}

@media (max-width: 960px) {
  .two-tables {
    grid-template-columns: 1fr;
  }
}
</style>
