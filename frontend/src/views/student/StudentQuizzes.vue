<template>
  <div class="page-container" v-loading="loading">
    <!-- Sub-Navigation Tabs -->
    <div class="subnav-tabs">
      <router-link :to="`/student/courses/${courseId}/quizzes`" class="subnav-item is-active">
        在线测验列表
      </router-link>
      <router-link :to="`/student/courses/${courseId}/grades`" class="subnav-item">
        个人课程成绩概况
      </router-link>
      <router-link :to="`/student/courses/${courseId}/quiz-wrong-questions`" class="subnav-item">
        本课错题记录
      </router-link>
    </div>

    <div class="page-header">
      <div>
        <h1 class="page-title">在线测验</h1>
        <p class="page-subtitle">在规定开放窗口内限时参加课程测验，交卷后即时查看客观题得分与错题解析</p>
      </div>
      <el-button plain @click="loadQuizzes">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
    </div>

    <div class="surface-card">
      <div v-if="quizzes.length" class="quiz-list">
        <div v-for="qz in quizzes" :key="qz.id" class="quiz-card">
          <div class="quiz-main">
            <div class="quiz-tags">
              <el-tag v-if="qz.active_attempt_id" type="warning" effect="dark" size="small">作答进行中</el-tag>
              <el-tag v-else-if="qz.latest_status === 'graded'" type="success" effect="dark" size="small">
                已判分 · 最高 {{ qz.best_score }} / {{ qz.total_score }} 分
              </el-tag>
              <el-tag v-else-if="qz.latest_status === 'submitted'" type="primary" effect="light" size="small">
                已交卷 · 待教师评阅主观题
              </el-tag>
              <el-tag v-else-if="qz.is_ended" type="info" effect="dark" size="small">已结束</el-tag>
              <el-tag v-else-if="qz.is_not_started_yet" type="info" effect="plain" size="small">尚未开放</el-tag>
              <el-tag v-else type="success" effect="light" size="small">开放作答中</el-tag>

              <el-tag v-if="qz.chapter_title" size="small" effect="plain">{{ qz.chapter_title }}</el-tag>
              <el-tag size="small" type="info" effect="plain">
                共 {{ qz.question_count }} 题 · 满分 {{ qz.total_score }} 分
              </el-tag>
            </div>

            <div class="quiz-title">{{ qz.title }}</div>
            <p v-if="qz.description" class="quiz-desc">{{ qz.description }}</p>

            <div class="quiz-meta">
              <span>开放时间：{{ formatDateTime(qz.start_at) }} ~ {{ formatDateTime(qz.end_at) }}</span>
              <span>答题限时：{{ qz.duration_minutes }} 分钟</span>
              <span>作答次数：{{ qz.used_attempts ?? 0 }} / {{ qz.max_attempts }} 次</span>
            </div>
          </div>

          <div class="quiz-actions">
            <el-button
              v-if="qz.can_start"
              type="primary"
              @click="router.push(`/student/courses/${courseId}/quizzes/${qz.id}/attempt`)"
            >
              {{ qz.active_attempt_id ? '继续作答' : (qz.used_attempts && qz.used_attempts > 0 ? '重新测验' : '开始测验') }}
            </el-button>
            <el-button
              v-if="qz.latest_attempt_id && qz.latest_status !== 'in_progress'"
              plain
              @click="openReviewDrawer(qz.latest_attempt_id)"
            >
              查看答卷与解析
            </el-button>
          </div>
        </div>
      </div>

      <el-empty v-else description="当前课程暂无已发布的在线测验" />
    </div>

    <!-- Attempt Review Drawer -->
    <el-drawer
      v-model="reviewVisible"
      :title="`答卷详情与解析 - ${reviewAttempt?.quiz_title || ''}`"
      size="720px"
      destroy-on-close
    >
      <div v-loading="reviewLoading" v-if="reviewAttempt">
        <div class="review-summary-card">
          <div class="rs-item">
            <span>客观题得分</span>
            <strong>{{ reviewAttempt.objective_score }}</strong>
          </div>
          <div class="rs-item">
            <span>主观题得分</span>
            <strong>{{ reviewAttempt.subjective_score }}</strong>
          </div>
          <div class="rs-item">
            <span>总得分</span>
            <strong class="rs-total">{{ reviewAttempt.total_score }} / {{ reviewAttempt.quiz_total_score }}</strong>
          </div>
          <div class="rs-item">
            <span>状态</span>
            <el-tag :type="reviewAttempt.status === 'graded' ? 'success' : 'warning'" size="small">
              {{ reviewAttempt.status === 'graded' ? '已判分' : '待教师判主观题' }}
            </el-tag>
          </div>
        </div>

        <div class="review-q-list">
          <div v-for="(q, idx) in reviewAttempt.questions" :key="q.question_id" class="review-q-card">
            <div class="rq-head">
              <span>第 {{ idx + 1 }} 题 · {{ typeLabel(q.question_type) }}（{{ q.score }} 分）</span>
              <el-tag
                v-if="q.is_correct === true"
                type="success"
                size="small"
              >
                正确 +{{ q.earned_score }} 分
              </el-tag>
              <el-tag
                v-else-if="q.is_correct === false"
                type="danger"
                size="small"
              >
                未达标 {{ q.earned_score ?? 0 }} 分
              </el-tag>
              <el-tag v-else type="warning" size="small">待教师评分</el-tag>
            </div>
            <div class="rq-stem">{{ q.stem }}</div>
            <div class="rq-meta">
              <div><strong>我的答案：</strong>{{ formatAnswer(q.student_answer_json, q.question_type) }}</div>
              <div><strong>参考答案：</strong>{{ formatAnswer(q.answer_json, q.question_type) }}</div>
              <div v-if="q.analysis"><strong>题目解析：</strong>{{ q.analysis }}</div>
              <div v-if="q.teacher_feedback" class="rq-feedback">
                <strong>教师评语：</strong>{{ q.teacher_feedback }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getAttemptDetailApi, getCourseQuizzesApi } from '@/api/quiz'
import type { QuestionType, QuizAttemptDetail, QuizItem } from '@/types'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const quizzes = ref<QuizItem[]>([])

const reviewVisible = ref(false)
const reviewLoading = ref(false)
const reviewAttempt = ref<QuizAttemptDetail | null>(null)

function typeLabel(t: QuestionType) {
  return { single_choice: '单选题', multi_choice: '多选题', true_false: '判断题', short_answer: '简答题' }[t] || t
}

function formatAnswer(val: unknown, t: QuestionType) {
  if (val === null || val === undefined || val === '') return '（未作答）'
  if (t === 'true_false') return val === true || val === 'true' ? '正确' : '错误'
  if (Array.isArray(val)) return val.join('、')
  return String(val)
}

async function loadQuizzes() {
  if (!courseId.value) return
  loading.value = true
  try {
    const res = await getCourseQuizzesApi(courseId.value)
    quizzes.value = res.items || []
  } finally {
    loading.value = false
  }
}

async function openReviewDrawer(attemptId: number) {
  reviewVisible.value = true
  reviewLoading.value = true
  try {
    reviewAttempt.value = await getAttemptDetailApi(attemptId)
  } finally {
    reviewLoading.value = false
  }
}

watch(courseId, loadQuizzes)
onMounted(loadQuizzes)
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

.quiz-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.quiz-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 18px 20px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
}

.quiz-main {
  flex: 1;
  min-width: 0;
}

.quiz-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.quiz-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.quiz-desc {
  margin: 0 0 8px;
  font-size: 13.5px;
  color: var(--text-secondary);
}

.quiz-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.quiz-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.review-summary-card {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  padding: 14px;
  background: var(--navy-50);
  border-radius: 10px;
  margin-bottom: 16px;
}

.rs-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--text-secondary);
}

.rs-item strong {
  font-size: 18px;
  color: var(--navy-800);
}

.rs-total {
  color: #15803d !important;
}

.review-q-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.review-q-card {
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.rq-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 6px;
}

.rq-stem {
  font-size: 14px;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.rq-meta {
  font-size: 13px;
  color: var(--text-secondary);
  background: #f8fafc;
  padding: 8px 12px;
  border-radius: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rq-feedback {
  color: var(--navy-800);
}
</style>
