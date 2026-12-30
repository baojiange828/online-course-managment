<template>
  <div class="page-container" v-loading="loading">
    <!-- Top Exam Header -->
    <div class="exam-topbar surface-card" v-if="attempt">
      <div>
        <div class="back-link" @click="router.push(`/student/courses/${courseId}/quizzes`)">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回测验列表</span>
        </div>
        <h1 class="exam-title">{{ attempt.quiz_title }}</h1>
        <div class="exam-meta">
          共 {{ attempt.questions.length }} 题 · 满分 {{ attempt.quiz_total_score }} 分 · 第 {{ attempt.attempt_no }} 次作答
        </div>
      </div>

      <div class="exam-right">
        <div v-if="attempt.status === 'in_progress'" class="timer-group">
          <span v-if="draftSavedHint" class="draft-saved-tag">{{ draftSavedHint }}</span>
          <div class="timer-pill" :class="{ urgent: remainingSec <= 180 }">
            <el-icon><Timer /></el-icon>
            <span>剩余时间：{{ formattedCountdown }}</span>
          </div>
        </div>
        <el-tag v-else :type="attempt.status === 'graded' ? 'success' : 'warning'" size="large" effect="dark">
          {{ attempt.status === 'graded' ? `已判分 · ${attempt.total_score} 分` : `已交卷 · 客观分 ${attempt.objective_score} 分` }}
        </el-tag>
      </div>
    </div>

    <!-- 3-Minute Countdown Warning Banner -->
    <el-alert
      v-if="attempt && attempt.status === 'in_progress' && remainingSec > 0 && remainingSec <= 180"
      type="warning"
      show-icon
      :closable="false"
      class="countdown-warning-banner"
      :title="`距离测验结束仅剩 ${formattedCountdown}（不足 3 分钟），倒计时归零时系统将自动提交答卷，请尽快检查并交卷！`"
    />

    <!-- Exam Body: Left Questions + Right Answer Sheet -->
    <div v-if="attempt" class="exam-layout">
      <!-- Left Questions -->
      <div class="questions-col">
        <div
          v-for="(q, idx) in attempt.questions"
          :id="`q-anchor-${q.question_id}`"
          :key="q.question_id"
          class="surface-card question-card"
        >
          <div class="q-head">
            <div class="q-num">
              <span class="num-badge">{{ idx + 1 }}</span>
              <el-tag size="small" effect="light">{{ typeLabel(q.question_type) }}</el-tag>
              <span class="q-score">{{ q.score }} 分</span>
              <el-tag v-if="q.knowledge_point_name" size="small" type="info" effect="plain">
                {{ q.knowledge_point_name }}
              </el-tag>
            </div>

            <template v-if="isSubmitted">
              <el-tag v-if="q.is_correct === true" type="success" effect="dark" size="small">
                正确 +{{ q.earned_score }} 分
              </el-tag>
              <el-tag v-else-if="q.is_correct === false" type="danger" effect="dark" size="small">
                错误 0 分
              </el-tag>
              <el-tag v-else type="warning" effect="light" size="small">待教师判分</el-tag>
            </template>
          </div>

          <div class="q-stem">{{ q.stem }}</div>

          <!-- Single Choice -->
          <el-radio-group
            v-if="q.question_type === 'single_choice'"
            v-model="answers[q.question_id]"
            :disabled="isSubmitted"
            class="vertical-options"
          >
            <el-radio
              v-for="opt in q.options_json || []"
              :key="opt.key"
              :value="opt.key"
              border
              class="option-item"
            >
              <strong>{{ opt.key }}.</strong> {{ opt.text }}
            </el-radio>
          </el-radio-group>

          <!-- Multi Choice -->
          <el-checkbox-group
            v-else-if="q.question_type === 'multi_choice'"
            v-model="answers[q.question_id]"
            :disabled="isSubmitted"
            class="vertical-options"
          >
            <el-checkbox
              v-for="opt in q.options_json || []"
              :key="opt.key"
              :value="opt.key"
              border
              class="option-item"
            >
              <strong>{{ opt.key }}.</strong> {{ opt.text }}
            </el-checkbox>
          </el-checkbox-group>

          <!-- True / False -->
          <el-radio-group
            v-else-if="q.question_type === 'true_false'"
            v-model="answers[q.question_id]"
            :disabled="isSubmitted"
            class="tf-options"
          >
            <el-radio :value="true" border>正确</el-radio>
            <el-radio :value="false" border>错误</el-radio>
          </el-radio-group>

          <!-- Short Answer -->
          <el-input
            v-else
            v-model="answers[q.question_id]"
            type="textarea"
            :rows="4"
            :disabled="isSubmitted"
            placeholder="请在此输入简答题作答内容..."
          />

          <!-- Result Analysis After Submission -->
          <div v-if="isSubmitted" class="analysis-box">
            <div><strong>标准答案：</strong>{{ formatAnswer(q.answer_json, q.question_type) }}</div>
            <div v-if="q.analysis"><strong>题目解析：</strong>{{ q.analysis }}</div>
            <div v-if="q.teacher_feedback"><strong>教师评语：</strong>{{ q.teacher_feedback }}</div>
          </div>
        </div>
      </div>

      <!-- Right Answer Sheet Card -->
      <aside class="sheet-col">
        <div class="surface-card sheet-card">
          <div class="sheet-title">实时答题卡</div>
          <div class="sheet-sub">
            已答 <strong>{{ answeredCount }}</strong> / {{ attempt.questions.length }} 题
          </div>

          <div class="sheet-grid">
            <button
              v-for="(q, idx) in attempt.questions"
              :key="q.question_id"
              type="button"
              class="sheet-num"
              :class="getSheetClass(q)"
              @click="scrollToQuestion(q.question_id)"
            >
              {{ idx + 1 }}
            </button>
          </div>

          <div class="sheet-actions">
            <el-button
              v-if="!isSubmitted"
              type="primary"
              size="large"
              style="width: 100%"
              :loading="submitting"
              @click="confirmAndSubmit"
            >
              提交答卷
            </el-button>
            <template v-else>
              <el-button
                type="primary"
                style="width: 100%"
                @click="router.push(`/student/courses/${courseId}/grades`)"
              >
                查看课程成绩与错题
              </el-button>
              <el-button
                plain
                style="width: 100%; margin-left: 0"
                @click="router.push(`/student/courses/${courseId}/quizzes`)"
              >
                返回测验列表
              </el-button>
            </template>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, ElNotification } from 'element-plus'
import { saveQuizAttemptDraftApi, startQuizAttemptApi, submitQuizAttemptApi } from '@/api/quiz'
import { useAuthStore } from '@/stores/auth'
import type { QuestionType, QuizAttemptDetail, QuizAttemptQuestion } from '@/types'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const courseId = computed(() => Number(route.params.courseId))
const quizId = computed(() => Number(route.params.quizId))

const THREE_MIN_WARN_SECONDS = 180

const loading = ref(false)
const submitting = ref(false)
const attempt = ref<QuizAttemptDetail | null>(null)
const remainingSec = ref(0)
const draftSavedHint = ref('')
const answers = reactive<Record<number, any>>({})

let timer: number | null = null
let draftSaveTimer: number | null = null
let deadlineTs = 0
let threeMinWarned = false
let hydratingAnswers = false

const isSubmitted = computed(() => attempt.value !== null && attempt.value.status !== 'in_progress')

function getDraftKey(attemptId: number) {
  const uid = authStore.user?.id ?? 'anon'
  return `ocms_quiz_attempt_draft_${uid}_${attemptId}`
}

function readLocalDraft(attemptId: number): Record<string, any> | null {
  try {
    const raw = sessionStorage.getItem(getDraftKey(attemptId))
    if (!raw) return null
    const parsed = JSON.parse(raw)
    return parsed && typeof parsed === 'object' ? parsed : null
  } catch {
    return null
  }
}

function writeLocalDraft(attemptId: number) {
  try {
    const snapshot: Record<string, any> = {}
    Object.keys(answers).forEach((k) => {
      snapshot[k] = answers[Number(k)]
    })
    sessionStorage.setItem(getDraftKey(attemptId), JSON.stringify(snapshot))
  } catch {
    // ignore storage errors
  }
}

function clearLocalDraft(attemptId: number) {
  try {
    sessionStorage.removeItem(getDraftKey(attemptId))
  } catch {
    // ignore
  }
}

function hasNonEmptyAnswer(val: any, qType: QuestionType): boolean {
  if (qType === 'multi_choice') return Array.isArray(val) && val.length > 0
  if (qType === 'true_false') return val === true || val === false
  return val !== null && val !== undefined && String(val).trim() !== ''
}

function buildAnswersPayload() {
  if (!attempt.value) return []
  return attempt.value.questions.map((q) => ({
    question_id: q.question_id,
    answer: answers[q.question_id] ?? null
  }))
}

async function syncDraftToServer() {
  if (!attempt.value || attempt.value.status !== 'in_progress' || submitting.value) return
  try {
    await saveQuizAttemptDraftApi(attempt.value.id, buildAnswersPayload())
    draftSavedHint.value = '作答已自动暂存'
  } catch {
    // local sessionStorage copy is already preserved
  }
}

function scheduleDraftSave() {
  if (!attempt.value || attempt.value.status !== 'in_progress' || hydratingAnswers) return
  writeLocalDraft(attempt.value.id)
  draftSavedHint.value = '作答已自动暂存'
  if (draftSaveTimer !== null) {
    window.clearTimeout(draftSaveTimer)
  }
  draftSaveTimer = window.setTimeout(() => {
    draftSaveTimer = null
    syncDraftToServer()
  }, 600)
}

function initAnswersFromAttempt(att: QuizAttemptDetail) {
  hydratingAnswers = true
  try {
    Object.keys(answers).forEach((k) => {
      delete answers[Number(k)]
    })
    const localDraft = att.status === 'in_progress' ? readLocalDraft(att.id) : null
    att.questions.forEach((q) => {
      const localVal = localDraft ? localDraft[String(q.question_id)] : undefined
      if (att.status === 'in_progress' && hasNonEmptyAnswer(localVal, q.question_type)) {
        answers[q.question_id] = localVal
      } else if (q.student_answer_json !== null && q.student_answer_json !== undefined) {
        answers[q.question_id] = q.student_answer_json
      } else if (q.question_type === 'multi_choice') {
        answers[q.question_id] = []
      } else if (q.question_type === 'true_false') {
        answers[q.question_id] = undefined
      } else {
        answers[q.question_id] = ''
      }
    })
    if (att.status === 'in_progress') {
      const restoredAny = att.questions.some((q) => hasNonEmptyAnswer(answers[q.question_id], q.question_type))
      if (restoredAny) {
        draftSavedHint.value = '已恢复上次暂存作答'
      }
    }
  } finally {
    nextTick(() => {
      hydratingAnswers = false
    })
  }
}

function checkThreeMinuteWarning() {
  if (
    !threeMinWarned &&
    attempt.value?.status === 'in_progress' &&
    remainingSec.value > 0 &&
    remainingSec.value <= THREE_MIN_WARN_SECONDS
  ) {
    threeMinWarned = true
    ElNotification.warning({
      title: '测验剩余时间提醒',
      message: `距离本场测验自动交卷仅剩 ${formattedCountdown.value}（不足 3 分钟），请抓紧检查并及时提交！`,
      duration: 8000
    })
  }
}

function tickCountdown() {
  if (!attempt.value || attempt.value.status !== 'in_progress' || submitting.value) return
  const left = Math.max(0, Math.ceil((deadlineTs - Date.now()) / 1000))
  remainingSec.value = left
  if (left <= 0) {
    if (timer !== null) {
      window.clearInterval(timer)
      timer = null
    }
    try {
      ElMessageBox.close()
    } catch {
      // no open dialog
    }
    doSubmit(true)
    return
  }
  checkThreeMinuteWarning()
}

function handleVisibilityChange() {
  if (document.visibilityState === 'visible') {
    tickCountdown()
  } else if (attempt.value?.status === 'in_progress') {
    writeLocalDraft(attempt.value.id)
    syncDraftToServer()
  }
}

function handlePageHide() {
  if (attempt.value?.status === 'in_progress') {
    writeLocalDraft(attempt.value.id)
  }
}

watch(
  answers,
  () => {
    scheduleDraftSave()
  },
  { deep: true }
)

const formattedCountdown = computed(() => {
  const s = Math.max(0, remainingSec.value)
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(sec)}` : `${pad(m)}:${pad(sec)}`
})

function isQuestionAnswered(q: QuizAttemptQuestion) {
  const v = answers[q.question_id]
  if (q.question_type === 'multi_choice') return Array.isArray(v) && v.length > 0
  if (q.question_type === 'true_false') return v === true || v === false
  return v !== null && v !== undefined && String(v).trim() !== ''
}

const answeredCount = computed(() => {
  if (!attempt.value) return 0
  return attempt.value.questions.filter((q) => isQuestionAnswered(q)).length
})

function getSheetClass(q: QuizAttemptQuestion) {
  if (isSubmitted.value) {
    if (q.is_correct === true) return 'is-right'
    if (q.is_correct === false) return 'is-wrong'
    return 'is-pending'
  }
  return isQuestionAnswered(q) ? 'is-answered' : ''
}

function typeLabel(t: QuestionType) {
  return { single_choice: '单选题', multi_choice: '多选题', true_false: '判断题', short_answer: '简答题' }[t] || t
}

function formatAnswer(val: unknown, t: QuestionType) {
  if (val === null || val === undefined || val === '') return '（无）'
  if (t === 'true_false') return val === true || val === 'true' ? '正确' : '错误'
  if (Array.isArray(val)) return val.join('、')
  return String(val)
}

function scrollToQuestion(qid: number) {
  document.getElementById(`q-anchor-${qid}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

async function doSubmit(auto = false) {
  if (!attempt.value || submitting.value || isSubmitted.value) return
  if (draftSaveTimer !== null) {
    window.clearTimeout(draftSaveTimer)
    draftSaveTimer = null
  }
  submitting.value = true
  try {
    const attemptId = attempt.value.id
    const res = await submitQuizAttemptApi(attemptId, buildAnswersPayload())
    attempt.value = res
    clearLocalDraft(attemptId)
    draftSavedHint.value = ''
    initAnswersFromAttempt(res)
    if (timer !== null) {
      window.clearInterval(timer)
      timer = null
    }
    if (auto) {
      ElNotification.info({
        title: '已自动交卷',
        message:
          res.status === 'graded'
            ? `答题时间已到，系统已自动为您提交答卷，最终得分：${res.total_score} 分`
            : `答题时间已到，系统已自动为您提交答卷，客观题得分：${res.objective_score} 分`,
        duration: 6000
      })
    }
    ElMessage.success(
      auto
        ? '答题时间已到，系统已自动为您提交答卷'
        : res.status === 'graded'
          ? `交卷成功！最终得分：${res.total_score} 分`
          : `交卷成功！客观题得分：${res.objective_score} 分，简答题待教师评阅`
    )
  } finally {
    submitting.value = false
  }
}

async function confirmAndSubmit() {
  if (!attempt.value) return
  const unanswered = attempt.value.questions.length - answeredCount.value
  const msg =
    unanswered > 0
      ? `您还有 ${unanswered} 道题尚未作答，确认现在交卷吗？`
      : '所有题目均已作答，确认提交答卷吗？'
  try {
    await ElMessageBox.confirm(msg, '确认交卷', {
      confirmButtonText: '确认交卷',
      cancelButtonText: '继续检查',
      type: unanswered > 0 ? 'warning' : 'info'
    })
    await doSubmit(false)
  } catch {
    // cancelled
  }
}

async function startAttempt() {
  if (!quizId.value) return
  loading.value = true
  threeMinWarned = false
  try {
    const att = await startQuizAttemptApi(quizId.value)
    attempt.value = att
    remainingSec.value = Math.max(0, att.remaining_seconds)
    deadlineTs = Date.now() + remainingSec.value * 1000
    initAnswersFromAttempt(att)
    if (att.status === 'in_progress') {
      if (remainingSec.value <= 0) {
        await doSubmit(true)
        return
      }
      checkThreeMinuteWarning()
      timer = window.setInterval(tickCountdown, 1000)
    }
  } catch {
    router.replace(`/student/courses/${courseId.value}/quizzes`)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  document.addEventListener('visibilitychange', handleVisibilityChange)
  window.addEventListener('pagehide', handlePageHide)
  startAttempt()
})

onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  window.removeEventListener('pagehide', handlePageHide)
  if (timer !== null) window.clearInterval(timer)
  if (draftSaveTimer !== null) window.clearTimeout(draftSaveTimer)
  if (attempt.value && attempt.value.status === 'in_progress' && !submitting.value) {
    writeLocalDraft(attempt.value.id)
    saveQuizAttemptDraftApi(attempt.value.id, buildAnswersPayload()).catch(() => {})
  }
})
</script>

<style scoped>
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--navy-700);
  cursor: pointer;
  margin-bottom: 4px;
}

.exam-topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
  margin-bottom: 18px;
}

.exam-title {
  margin: 0 0 4px;
  font-size: 20px;
  color: var(--text-primary);
}

.exam-meta {
  font-size: 13px;
  color: var(--text-muted);
}

.timer-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.draft-saved-tag {
  font-size: 12.5px;
  color: #047857;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  padding: 4px 10px;
  border-radius: 999px;
  font-weight: 500;
}

.countdown-warning-banner {
  margin-bottom: 16px;
}

.timer-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 9px 16px;
  border-radius: 999px;
  background: var(--navy-50);
  border: 1px solid #bfdbfe;
  color: var(--navy-800);
  font-size: 15px;
  font-weight: 700;
}

.timer-pill.urgent {
  background: #fef2f2;
  border-color: #fca5a5;
  color: #dc2626;
}

.exam-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 270px;
  gap: 18px;
  align-items: start;
}

.questions-col {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.question-card {
  padding: 18px 20px;
}

.q-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.q-num {
  display: flex;
  align-items: center;
  gap: 8px;
}

.num-badge {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--navy-800);
  color: #ffffff;
  font-size: 13px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.q-score {
  font-size: 13px;
  font-weight: 700;
  color: var(--navy-800);
}

.q-stem {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.65;
  margin-bottom: 14px;
}

.vertical-options {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 10px;
  width: 100%;
}

.option-item {
  width: 100%;
  margin-right: 0 !important;
  height: auto !important;
  padding: 10px 14px !important;
  white-space: normal;
}

.tf-options {
  display: flex;
  gap: 14px;
}

.analysis-box {
  margin-top: 14px;
  padding: 12px 14px;
  background: #f8fafc;
  border-left: 3px solid var(--navy-800);
  border-radius: 6px;
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sheet-col {
  position: sticky;
  top: 84px;
}

.sheet-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 4px;
}

.sheet-sub {
  font-size: 12.5px;
  color: var(--text-muted);
  margin-bottom: 14px;
}

.sheet-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 8px;
  margin-bottom: 18px;
}

.sheet-num {
  height: 36px;
  border-radius: 7px;
  border: 1px solid var(--border-color);
  background: #ffffff;
  font-weight: 700;
  color: var(--text-secondary);
  cursor: pointer;
}

.sheet-num.is-answered {
  background: var(--navy-800);
  border-color: var(--navy-800);
  color: #ffffff;
}

.sheet-num.is-right {
  background: #16a34a;
  border-color: #16a34a;
  color: #ffffff;
}

.sheet-num.is-wrong {
  background: #dc2626;
  border-color: #dc2626;
  color: #ffffff;
}

.sheet-num.is-pending {
  background: #d97706;
  border-color: #d97706;
  color: #ffffff;
}

.sheet-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

@media (max-width: 900px) {
  .exam-layout {
    grid-template-columns: 1fr;
  }
}
</style>
