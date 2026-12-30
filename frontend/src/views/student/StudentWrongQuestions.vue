<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">错题诊断与靶向巩固练习</h1>
        <p class="page-subtitle">
          打通“课程作业低分 + 在线测验错题”双源薄弱知识点诊断，直达推荐补习资源、靶向刷题与 AI 流式错因解析
        </p>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadDiagnosis">
          <el-icon><Refresh /></el-icon>
          刷新诊断
        </el-button>
        <el-button plain @click="router.push(`/student/courses/${courseId}/quiz-wrong-questions`)">
          <el-icon><Tickets /></el-icon>
          本课测验错题本
        </el-button>
      </div>
    </div>

    <!-- Top Compact KPI Strip -->
    <div class="kpi-grid-3">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">双源薄弱知识点</div>
          <div
            class="kpi-value"
            :style="{ color: (diagnosis?.summary?.weak_kp_count || 0) > 0 ? '#d97706' : '#1b365d' }"
          >
            {{ diagnosis?.summary?.weak_kp_count ?? weakKps.length }}
          </div>
          <div class="kpi-sub">合并作业低分与未掌握测验错题</div>
        </div>
        <div class="kpi-icon" style="background: #fffbeb; color: #d97706">
          <el-icon><Aim /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">待巩固测验错题</div>
          <div
            class="kpi-value"
            :style="{ color: (diagnosis?.summary?.unmastered_wrong_count || 0) > 0 ? '#dc2626' : '#1b365d' }"
          >
            {{ diagnosis?.summary?.unmastered_wrong_count ?? 0 }}
          </div>
          <div class="kpi-sub">答对靶向练习题可自动更新掌握状态</div>
        </div>
        <div class="kpi-icon" style="background: #fef2f2; color: #dc2626">
          <el-icon><Warning /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">低分薄弱作业</div>
          <div class="kpi-value">{{ diagnosis?.summary?.weak_homework_count ?? 0 }}</div>
          <div class="kpi-sub">已发布且得分率低于 70% 的作业</div>
        </div>
        <div class="kpi-icon" style="background: #eaf0f8; color: #1b365d">
          <el-icon><EditPen /></el-icon>
        </div>
      </div>
    </div>

    <!-- Main Split: Left Dual-Source Weak Knowledge Points Ranking | Right Review Resources + Practice + AI Analysis -->
    <div v-if="weakKps.length" class="diag-split">
      <!-- (a) Dual-Source Weak Knowledge Points Ranking Cards -->
      <aside class="surface-card rank-pane">
        <div class="section-header">
          <h2 class="section-title">双源薄弱知识点排行</h2>
          <el-tag size="small" type="warning" effect="plain">点击展开补习</el-tag>
        </div>

        <div class="rank-list">
          <div
            v-for="(kp, idx) in weakKps"
            :key="kp.knowledge_point_id"
            class="rank-card"
            :class="{
              'is-active': selectedKp?.knowledge_point_id === kp.knowledge_point_id,
              'is-mastered': isKpMastered(kp)
            }"
            @click="selectWeakKp(kp)"
          >
            <div class="rank-card-top">
              <span class="rank-badge" :class="{ 'is-top': idx < 3 }">#{{ idx + 1 }}</span>
              <span class="rank-kp-name">{{ kp.knowledge_point_name }}</span>
              <el-tag :type="isKpMastered(kp) ? 'success' : 'danger'" size="small" effect="light">
                {{ isKpMastered(kp) ? '已掌握' : '待巩固' }}
              </el-tag>
            </div>

            <div class="rank-sources">
              <el-tag
                v-if="hasSource(kp, 'quiz') && hasSource(kp, 'homework')"
                size="small"
                type="danger"
                effect="plain"
              >
                作业+测验双源薄弱
              </el-tag>
              <template v-else>
                <el-tag v-if="hasSource(kp, 'quiz')" size="small" type="warning" effect="plain">
                  测验错题
                </el-tag>
                <el-tag v-if="hasSource(kp, 'homework')" size="small" type="primary" effect="plain">
                  作业低分
                </el-tag>
              </template>
              <el-tag v-if="kp.difficulty" size="small" :type="getDifficultyMeta(kp.difficulty).type" effect="plain">
                {{ getDifficultyMeta(kp.difficulty).label }}
              </el-tag>
              <span v-if="kp.chapter_title" class="rank-ch-text">{{ kp.chapter_title }}</span>
            </div>

            <div class="rank-metrics">
              <span>累计薄弱 <strong>{{ kp.total_wrong_times }}</strong> 次</span>
              <span v-if="kp.unmastered_quiz_count > 0">错题 {{ kp.unmastered_quiz_count }} 道</span>
              <span v-if="getKpAvgHwRate(kp.knowledge_point_id) !== null">
                作业得分率 <strong>{{ formatRate(getKpAvgHwRate(kp.knowledge_point_id)!) }}</strong>
              </span>
            </div>
          </div>
        </div>
      </aside>

      <!-- Right Detail Workbench -->
      <div class="detail-stack">
        <template v-if="selectedKp">
          <!-- (b) Recommended Chapter & Resources for Remediation -->
          <section class="surface-card">
            <div class="section-header">
              <div>
                <h2 class="section-title">
                  推荐补习章节与资源 · {{ selectedKp.knowledge_point_name }}
                </h2>
                <p class="kp-detail-sub" v-if="selectedKp.chapter_title">
                  归属章节：<strong>{{ selectedKp.chapter_title }}</strong>
                  <template v-if="selectedKp.practice_question_count !== undefined">
                    · 题库可刷巩固题 {{ selectedKp.practice_question_count }} 道
                  </template>
                </p>
              </div>
              <el-button
                v-if="canTriggerKpAiAnalysis"
                type="primary"
                plain
                size="small"
                @click="triggerSelectedKpAiAnalysis"
              >
                <el-icon><MagicStick /></el-icon>
                AI 流式错因解析
              </el-button>
            </div>

            <!-- Recommended Resources Grid -->
            <div v-if="selectedKp.recommended_resources?.length" class="rec-res-grid">
              <div
                v-for="res in selectedKp.recommended_resources"
                :key="res.id"
                class="rec-res-card"
              >
                <div class="rec-res-info">
                  <el-tag size="small" effect="plain">{{ getResourceTypeLabel(res.resource_type) }}</el-tag>
                  <div class="rec-res-title">{{ res.title }}</div>
                  <div class="rec-res-file">{{ res.file_name }}</div>
                </div>
                <el-button
                  type="primary"
                  size="small"
                  plain
                  @click="goToCourseResource(res.id, res.chapter_id || selectedKp.chapter_id)"
                >
                  前往回看
                </el-button>
              </div>
            </div>
            <div v-else class="fallback-res-bar">
              <span>当前知识点暂未单独绑定教学资源，可直接进入对应章节查看完整课程资料。</span>
              <el-button
                type="primary"
                plain
                size="small"
                @click="goToCourseResource(undefined, selectedKp.chapter_id)"
              >
                前往章节教学资源
              </el-button>
            </div>

            <!-- Weak Homework Records for Selected KP -->
            <div v-if="selectedKpWeakHomeworks.length" class="weak-hw-box">
              <div class="sub-box-title">关联低分作业记录（得分率 &lt; 70%）</div>
              <div class="weak-hw-list">
                <div
                  v-for="hw in selectedKpWeakHomeworks"
                  :key="hw.homework_id"
                  class="weak-hw-row"
                >
                  <div class="weak-hw-main">
                    <span class="weak-hw-name">{{ hw.title }}</span>
                    <el-tag size="small" type="danger" effect="light">
                      {{ hw.final_score }} / {{ hw.max_score }} 分（{{ formatRate(hw.score_rate) }}）
                    </el-tag>
                    <span v-if="hw.teacher_comment" class="weak-hw-comment">
                      教师评语：{{ hw.teacher_comment }}
                    </span>
                  </div>
                  <div class="weak-hw-ops">
                    <el-button
                      link
                      type="warning"
                      size="small"
                      @click="
                        triggerAiAnalysis({
                          homework_id: hw.homework_id,
                          title: `作业《${hw.title}》错因解析`
                        })
                      "
                    >
                      <el-icon><MagicStick /></el-icon>
                      AI 错因解析
                    </el-button>
                    <el-button
                      link
                      type="primary"
                      size="small"
                      @click="router.push(`/student/courses/${courseId}/homeworks/${hw.homework_id}`)"
                    >
                      查看作业详情
                    </el-button>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <!-- (d) Live AI Streaming Wrong-Cause Analysis Panel -->
          <section v-if="aiAnalysisOpen" class="surface-card ai-analysis-card">
            <div class="section-header">
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap">
                <h2 class="section-title">AI 流式错因解析 · {{ aiAnalysisTitle }}</h2>
                <el-tag v-if="aiStreaming" type="primary" size="small" effect="dark">解析生成中...</el-tag>
                <el-tag v-else-if="aiAnalysisContent" type="success" size="small" effect="light">
                  已生成
                </el-tag>
              </div>
              <div class="ai-panel-ops">
                <el-button
                  v-if="aiStreaming"
                  type="danger"
                  plain
                  size="small"
                  @click="stopAiAnalysis"
                >
                  <el-icon><VideoPause /></el-icon>
                  停止生成
                </el-button>
                <el-button
                  v-if="aiAnalysisContent && !aiStreaming"
                  type="primary"
                  plain
                  size="small"
                  :loading="savingAnalysisNote"
                  @click="saveAnalysisAsNote"
                >
                  <el-icon><Notebook /></el-icon>
                  存为复习笔记
                </el-button>
                <el-button link type="info" size="small" @click="aiAnalysisOpen = false">
                  收起
                </el-button>
              </div>
            </div>

            <el-alert
              v-if="aiAnalysisError"
              type="error"
              show-icon
              :closable="false"
              style="margin-bottom: 10px"
              :title="aiAnalysisError"
            />

            <div class="ai-stream-box">
              <div class="md-body" v-html="renderMarkdown(aiAnalysisContent)" />
              <span v-if="aiStreaming" class="stream-cursor" />
            </div>
          </section>

          <!-- (c) Targeted Practice Area (All 4 Question Types Interactive) -->
          <section class="surface-card" v-loading="practiceLoading">
            <div class="section-header">
              <div>
                <h2 class="section-title">同知识点靶向巩固刷题</h2>
                <p class="kp-detail-sub">
                  针对「{{ selectedKp.knowledge_point_name }}」抽取的巩固练习题，作答正确后自动更新错题掌握状态
                </p>
              </div>
              <el-button plain size="small" @click="loadPracticeQuestions(selectedKp.knowledge_point_id)">
                <el-icon><Refresh /></el-icon>
                刷新练习题
              </el-button>
            </div>

            <div v-if="practiceQuestions.length" class="practice-list">
              <div
                v-for="(q, qIdx) in practiceQuestions"
                :key="q.question_id"
                class="practice-card"
                :class="{
                  'is-right': checkResults[q.question_id]?.is_correct === true,
                  'is-wrong': checkResults[q.question_id]?.is_correct === false
                }"
              >
                <div class="pq-top">
                  <span class="pq-index">第 {{ qIdx + 1 }} 题</span>
                  <el-tag size="small" type="primary" effect="light">
                    {{ questionTypeLabel(q.question_type) }}
                  </el-tag>
                  <el-tag size="small" :type="getDifficultyMeta(q.difficulty).type" effect="plain">
                    {{ getDifficultyMeta(q.difficulty).label }}
                  </el-tag>
                  <el-tag
                    v-if="q.is_from_wrong_book || (q.wrong_count && q.wrong_count > 0)"
                    size="small"
                    type="danger"
                    effect="plain"
                  >
                    历史错 {{ q.wrong_count || 1 }} 次
                  </el-tag>
                  <el-tag
                    v-if="q.is_mastered || checkResults[q.question_id]?.is_mastered"
                    size="small"
                    type="success"
                    effect="dark"
                  >
                    已掌握
                  </el-tag>

                  <el-button
                    link
                    type="primary"
                    size="small"
                    style="margin-left: auto"
                    @click="
                      triggerAiAnalysis({
                        wrong_question_id: q.wrong_question_id,
                        question_id: q.question_id,
                        title: `第 ${qIdx + 1} 题错因解析`
                      })
                    "
                  >
                    <el-icon><MagicStick /></el-icon>
                    AI 流式错因解析
                  </el-button>
                </div>

                <div class="pq-stem">{{ q.stem }}</div>

                <!-- Show persisted AI diagnosis preview if available -->
                <div v-if="getSavedAiDiagnosis(q.question_id)" class="saved-diag-hint">
                  <el-icon color="#1b365d"><InfoFilled /></el-icon>
                  <span>已保存历史 AI 错因解析，点击右侧可查看或重新流式生成。</span>
                  <el-button
                    link
                    type="primary"
                    size="small"
                    @click="openSavedDiagnosis(q.question_id, `第 ${qIdx + 1} 题历史 AI 错因解析`)"
                  >
                    查看历史解析
                  </el-button>
                </div>

                <!-- Interactive Answer Input by Question Type -->
                <div class="pq-input-area">
                  <!-- Single Choice -->
                  <el-radio-group
                    v-if="q.question_type === 'single_choice'"
                    v-model="answers[q.question_id]"
                    class="choice-group"
                  >
                    <el-radio
                      v-for="opt in q.options_json || []"
                      :key="opt.key"
                      :value="opt.key"
                      class="choice-option"
                    >
                      <strong>{{ opt.key }}.</strong> {{ opt.text }}
                    </el-radio>
                  </el-radio-group>

                  <!-- Multi Choice -->
                  <el-checkbox-group
                    v-else-if="q.question_type === 'multi_choice'"
                    v-model="answers[q.question_id]"
                    class="choice-group"
                  >
                    <el-checkbox
                      v-for="opt in q.options_json || []"
                      :key="opt.key"
                      :value="opt.key"
                      class="choice-option"
                    >
                      <strong>{{ opt.key }}.</strong> {{ opt.text }}
                    </el-checkbox>
                  </el-checkbox-group>

                  <!-- True / False -->
                  <el-radio-group
                    v-else-if="q.question_type === 'true_false'"
                    v-model="answers[q.question_id]"
                  >
                    <el-radio :value="true">正确</el-radio>
                    <el-radio :value="false">错误</el-radio>
                  </el-radio-group>

                  <!-- Short Answer -->
                  <div v-else class="short-answer-wrap">
                    <el-input
                      v-model="answers[q.question_id]"
                      type="textarea"
                      :rows="3"
                      placeholder="请输入您的解答要点，提交后可核对参考答案与解析..."
                    />
                    <el-checkbox
                      v-model="shortAnswerSelfCorrect[q.question_id]"
                      style="margin-top: 6px"
                    >
                      简答题自评已掌握（提交核对时同步标记为已掌握）
                    </el-checkbox>
                  </div>
                </div>

                <div class="pq-actions">
                  <el-button
                    type="primary"
                    size="small"
                    :loading="checkingQuestionId === q.question_id"
                    @click="handleCheckAnswer(q)"
                  >
                    提交核对答案
                  </el-button>
                </div>

                <!-- Instant Verification Result Box -->
                <div v-if="checkResults[q.question_id]" class="pq-result-box">
                  <div
                    class="pq-verdict"
                    :class="checkResults[q.question_id].is_correct ? 'is-ok' : 'is-err'"
                  >
                    <el-icon>
                      <CircleCheckFilled v-if="checkResults[q.question_id].is_correct" />
                      <CircleCloseFilled v-else />
                    </el-icon>
                    <span>
                      {{
                        checkResults[q.question_id].is_correct
                          ? '回答正确！已同步更新该题巩固掌握状态'
                          : '回答有误，请参考下方标准答案或点击「AI 流式错因解析」深入梳理'
                      }}
                    </span>
                  </div>
                  <div class="pq-std-ans">
                    <strong>参考标准答案：</strong>
                    {{ formatAnswer(checkResults[q.question_id].answer_json, q.question_type) }}
                  </div>
                  <div v-if="checkResults[q.question_id].analysis" class="pq-analysis">
                    <strong>题目解析：</strong>{{ checkResults[q.question_id].analysis }}
                  </div>
                </div>
              </div>
            </div>

            <el-empty
              v-else
              description="当前知识点题库暂无巩固练习题，可点击上方补习资源回看课件或使用 AI 错因解析"
              :image-size="78"
            />
          </section>
        </template>
      </div>
    </div>

    <!-- All Mastered / Empty State -->
    <section v-else-if="!loading" class="surface-card empty-diag-card">
      <el-empty
        description="太棒了！当前课程暂无作业低分或未掌握的测验错题，所有知识点均保持良好掌握状态。"
        :image-size="110"
      >
        <div style="display: flex; gap: 10px; justify-content: center">
          <el-button type="primary" @click="router.push(`/student/courses/${courseId}/resources`)">
            回看课程教学资源
          </el-button>
          <el-button plain @click="router.push(`/student/courses/${courseId}/ai-tutor`)">
            进入 AI 导学巩固提问
          </el-button>
        </div>
      </el-empty>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  checkWrongPracticeApi,
  createNoteFromAiApi,
  getWrongQuestionsDiagnosisApi,
  getWrongQuestionsPracticeApi,
  streamAiWrongAnalysis
} from '@/api/ai'
import type {
  PracticeCheckResponse,
  PracticeQuestionItem,
  QuestionType,
  WeakKnowledgePointDiagnosisItem,
  WrongQuestionsDiagnosisResponse
} from '@/types'
import { getDifficultyMeta, getResourceTypeLabel } from '@/utils/format'
import { renderMarkdown } from '@/utils/markdown'

const route = useRoute()
const router = useRouter()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const diagnosis = ref<WrongQuestionsDiagnosisResponse | null>(null)
const selectedKp = ref<WeakKnowledgePointDiagnosisItem | null>(null)

const weakKps = computed(() => diagnosis.value?.weak_knowledge_points || [])

const selectedKpWeakHomeworks = computed(() => {
  if (!selectedKp.value) return []
  return (diagnosis.value?.weak_homeworks || []).filter(
    (h) => h.knowledge_point_id === selectedKp.value?.knowledge_point_id
  )
})

const selectedKpWrongQuestions = computed(() => {
  if (!selectedKp.value) return []
  return (diagnosis.value?.wrong_questions || []).filter(
    (w) => w.knowledge_point_id === selectedKp.value?.knowledge_point_id
  )
})

// Practice state
const practiceLoading = ref(false)
const practiceQuestions = ref<PracticeQuestionItem[]>([])
let practiceReqSeq = 0
const answers = reactive<Record<number, any>>({})
const shortAnswerSelfCorrect = reactive<Record<number, boolean>>({})
const checkResults = reactive<Record<number, PracticeCheckResponse>>({})
const checkingQuestionId = ref<number | null>(null)

// AI Wrong Analysis SSE state
const aiAnalysisOpen = ref(false)
const aiStreaming = ref(false)
const aiAnalysisTitle = ref('')
const aiAnalysisContent = ref('')
const aiAnalysisError = ref('')
const savingAnalysisNote = ref(false)
let aiAbortController: AbortController | null = null

function hasSource(kp: WeakKnowledgePointDiagnosisItem, src: 'quiz' | 'homework') {
  if (Array.isArray(kp.sources) && kp.sources.includes(src)) return true
  if (src === 'quiz') return (kp.unmastered_quiz_count || 0) > 0
  return (kp.weak_homework_count || 0) > 0
}

function isKpMastered(kp: WeakKnowledgePointDiagnosisItem) {
  return (kp.unmastered_quiz_count || 0) === 0 && (kp.weak_homework_count || 0) === 0
}

function getKpAvgHwRate(kpId: number): number | null {
  const hws = (diagnosis.value?.weak_homeworks || []).filter((h) => h.knowledge_point_id === kpId)
  if (!hws.length) return null
  const avg = hws.reduce((sum, h) => sum + Number(h.score_rate || 0), 0) / hws.length
  return avg
}

function getSavedAiDiagnosis(questionId: number): string | null {
  const found = (diagnosis.value?.wrong_questions || []).find((w) => w.question_id === questionId)
  return found?.ai_diagnosis || null
}

function openSavedDiagnosis(questionId: number, title: string) {
  const saved = getSavedAiDiagnosis(questionId)
  if (!saved) return
  aiAnalysisOpen.value = true
  aiAnalysisTitle.value = title
  aiAnalysisContent.value = saved
  aiAnalysisError.value = ''
}

function formatRate(rate: number) {
  const pct = rate <= 1 ? rate * 100 : rate
  return `${pct.toFixed(1).replace(/\.0$/, '')}%`
}

function questionTypeLabel(t: QuestionType) {
  return (
    {
      single_choice: '单选题',
      multi_choice: '多选题',
      true_false: '判断题',
      short_answer: '简答题'
    }[t] || t
  )
}

function formatAnswer(val: unknown, t: QuestionType) {
  if (val === null || val === undefined || val === '') return '（无）'
  if (t === 'true_false') return val === true || val === 'true' ? '正确' : '错误'
  if (Array.isArray(val)) return val.join('、')
  return String(val)
}

function goToCourseResource(resourceId?: number, chapterId?: number | null) {
  const query: Record<string, string> = {}
  if (resourceId) query.resourceId = String(resourceId)
  if (chapterId) query.chapterId = String(chapterId)
  router.push({ path: `/student/courses/${courseId.value}/resources`, query })
}

const canTriggerKpAiAnalysis = computed(() => {
  return (
    selectedKpWrongQuestions.value.length > 0 ||
    practiceQuestions.value.length > 0 ||
    selectedKpWeakHomeworks.value.length > 0
  )
})

function triggerSelectedKpAiAnalysis() {
  if (!selectedKp.value) return
  const firstWrong = selectedKpWrongQuestions.value[0]
  if (firstWrong) {
    triggerAiAnalysis({
      wrong_question_id: firstWrong.id,
      question_id: firstWrong.question_id,
      title: `${selectedKp.value.knowledge_point_name} 错因解析`
    })
    return
  }
  const firstHw = selectedKpWeakHomeworks.value[0]
  if (firstHw) {
    triggerAiAnalysis({
      homework_id: firstHw.homework_id,
      title: `${selectedKp.value.knowledge_point_name} 作业薄弱分析`
    })
    return
  }
  const firstPractice = practiceQuestions.value[0]
  if (firstPractice) {
    triggerAiAnalysis({
      question_id: firstPractice.question_id,
      title: `${selectedKp.value.knowledge_point_name} 巩固题解析`
    })
  }
}

async function loadPracticeQuestions(kpId: number) {
  const reqId = ++practiceReqSeq
  practiceQuestions.value = []
  practiceLoading.value = true
  try {
    const list = await getWrongQuestionsPracticeApi(courseId.value, {
      knowledge_point_id: kpId,
      limit: 10
    })
    if (reqId !== practiceReqSeq) return
    practiceQuestions.value = list
    list.forEach((q) => {
      if (answers[q.question_id] === undefined) {
        answers[q.question_id] = q.question_type === 'multi_choice' ? [] : ''
      }
      if (shortAnswerSelfCorrect[q.question_id] === undefined) {
        shortAnswerSelfCorrect[q.question_id] = true
      }
    })
  } finally {
    if (reqId === practiceReqSeq) {
      practiceLoading.value = false
    }
  }
}

async function selectWeakKp(kp: WeakKnowledgePointDiagnosisItem) {
  selectedKp.value = kp
  if (String(route.query.kpId || '') !== String(kp.knowledge_point_id)) {
    router.replace({
      query: { ...route.query, kpId: String(kp.knowledge_point_id) }
    })
  }
  await loadPracticeQuestions(kp.knowledge_point_id)
}

async function loadDiagnosis() {
  if (!courseId.value) return
  loading.value = true
  try {
    diagnosis.value = await getWrongQuestionsDiagnosisApi(courseId.value)
    const list = diagnosis.value?.weak_knowledge_points || []
    if (!list.length) {
      selectedKp.value = null
      practiceQuestions.value = []
      return
    }
    const queryKpId = route.query.kpId ? Number(route.query.kpId) : null
    const preferredId = selectedKp.value?.knowledge_point_id || queryKpId
    const target = list.find((k) => k.knowledge_point_id === preferredId) || list[0]
    await selectWeakKp(target)
  } finally {
    loading.value = false
  }
}

async function handleCheckAnswer(q: PracticeQuestionItem) {
  const ans = answers[q.question_id]
  const isEmpty =
    ans === undefined ||
    ans === null ||
    ans === '' ||
    (Array.isArray(ans) && ans.length === 0)
  if (isEmpty) {
    ElMessage.warning('请先作答后再提交核对')
    return
  }

  checkingQuestionId.value = q.question_id
  try {
    const res = await checkWrongPracticeApi({
      question_id: q.question_id,
      student_answer_json: ans,
      mark_mastered_if_correct: true,
      ...(q.question_type === 'short_answer'
        ? { self_assessed_correct: Boolean(shortAnswerSelfCorrect[q.question_id]) }
        : {})
    })
    checkResults[q.question_id] = res
    if (res.is_mastered) {
      q.is_mastered = true
    }
    if (res.is_correct) {
      ElMessage.success('回答正确！已更新掌握状态')
      getWrongQuestionsDiagnosisApi(courseId.value)
        .then((fresh) => {
          if (!diagnosis.value) {
            diagnosis.value = fresh
            return
          }
          diagnosis.value.summary = fresh.summary
          diagnosis.value.wrong_questions = fresh.wrong_questions
          diagnosis.value.weak_homeworks = fresh.weak_homeworks
          // Update existing KP metrics in place so newly mastered KP flips to green "已掌握" without abruptly vanishing
          const freshMap = new Map(
            fresh.weak_knowledge_points.map((k) => [k.knowledge_point_id, k])
          )
          diagnosis.value.weak_knowledge_points = diagnosis.value.weak_knowledge_points.map((k) => {
            const updated = freshMap.get(k.knowledge_point_id)
            if (updated) return updated
            return { ...k, unmastered_quiz_count: 0 }
          })
          if (selectedKp.value) {
            const synced = diagnosis.value.weak_knowledge_points.find(
              (k) => k.knowledge_point_id === selectedKp.value?.knowledge_point_id
            )
            if (synced) selectedKp.value = synced
          }
        })
        .catch(() => {})
    } else {
      ElMessage.warning('回答有误，请查看标准答案或使用 AI 错因解析')
    }
  } finally {
    checkingQuestionId.value = null
  }
}

async function triggerAiAnalysis(opts: {
  wrong_question_id?: number | null
  question_id?: number | null
  homework_id?: number | null
  title: string
}) {
  aiAbortController?.abort()
  aiAbortController = new AbortController()

  aiAnalysisOpen.value = true
  aiAnalysisTitle.value = opts.title
  aiAnalysisContent.value = ''
  aiAnalysisError.value = ''
  aiStreaming.value = true

  try {
    await streamAiWrongAnalysis(
      {
        course_id: courseId.value,
        ...(opts.wrong_question_id ? { wrong_question_id: opts.wrong_question_id } : {}),
        ...(opts.question_id && !opts.wrong_question_id ? { question_id: opts.question_id } : {}),
        ...(opts.homework_id ? { homework_id: opts.homework_id } : {})
      },
      {
        signal: aiAbortController.signal,
        onDelta: (chunk) => {
          aiAnalysisContent.value += chunk
        },
        onDone: () => {
          aiStreaming.value = false
          ElMessage.success('AI 错因解析生成完成')
          if (opts.wrong_question_id && diagnosis.value) {
            const wq = diagnosis.value.wrong_questions.find((w) => w.id === opts.wrong_question_id)
            if (wq) wq.ai_diagnosis = aiAnalysisContent.value
          }
        },
        onError: (err) => {
          aiStreaming.value = false
          aiAnalysisError.value = err.message || 'AI 错因解析失败，请稍后重试'
          ElMessage.error(aiAnalysisError.value)
        }
      }
    )
  } catch {
    // surfaced in onError
  } finally {
    aiStreaming.value = false
  }
}

function stopAiAnalysis() {
  aiAbortController?.abort()
  aiStreaming.value = false
  ElMessage.info('已停止 AI 解析生成')
}

async function saveAnalysisAsNote() {
  if (!aiAnalysisContent.value) return
  savingAnalysisNote.value = true
  try {
    await createNoteFromAiApi({
      course_id: courseId.value,
      chapter_id: selectedKp.value?.chapter_id ?? null,
      knowledge_point_id: selectedKp.value?.knowledge_point_id ?? null,
      source_type: 'ai_qa',
      title: `错因复盘 - ${selectedKp.value?.knowledge_point_name || aiAnalysisTitle.value}`,
      content_md: aiAnalysisContent.value
    })
    ElMessage.success('已保存至「AI导学与笔记 → 我的课程笔记」')
  } finally {
    savingAnalysisNote.value = false
  }
}

watch(courseId, () => {
  aiAbortController?.abort()
  selectedKp.value = null
  aiAnalysisOpen.value = false
  loadDiagnosis()
})

onMounted(loadDiagnosis)

onBeforeUnmount(() => {
  aiAbortController?.abort()
})
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.kpi-grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.diag-split {
  display: grid;
  grid-template-columns: 350px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.rank-pane {
  min-height: 500px;
}

.rank-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rank-card {
  padding: 13px 14px;
  border-radius: 9px;
  border: 1px solid var(--border-color);
  background: #ffffff;
  cursor: pointer;
  transition: all 0.15s ease;
}

.rank-card:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.rank-card.is-active {
  border-color: var(--navy-800);
  background: var(--navy-100);
  box-shadow: inset 4px 0 0 var(--navy-800);
}

.rank-card.is-mastered {
  border-color: #bbf7d0;
  background: #f0fdf4;
}

.rank-card-top {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.rank-badge {
  font-size: 11px;
  font-weight: 800;
  padding: 2px 7px;
  border-radius: 999px;
  background: #e2e8f0;
  color: var(--navy-800);
  flex-shrink: 0;
}

.rank-badge.is-top {
  background: #dc2626;
  color: #ffffff;
}

.rank-kp-name {
  flex: 1;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  min-width: 0;
}

.rank-sources {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 7px;
}

.rank-ch-text {
  font-size: 12px;
  color: var(--text-muted);
}

.rank-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--text-secondary);
}

.rank-metrics strong {
  color: var(--navy-800);
}

.detail-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.kp-detail-sub {
  margin: 4px 0 0 12px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.rec-res-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.rec-res-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: #fafcff;
}

.rec-res-info {
  min-width: 0;
  flex: 1;
}

.rec-res-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-primary);
  margin-top: 5px;
}

.rec-res-file {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.fallback-res-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--navy-50);
  font-size: 13px;
  color: var(--text-secondary);
}

.weak-hw-box {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--border-color);
}

.sub-box-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 8px;
}

.weak-hw-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.weak-hw-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 7px;
  background: #fff8f8;
  border: 1px solid #fecaca;
  flex-wrap: wrap;
}

.weak-hw-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.weak-hw-ops {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.weak-hw-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-primary);
}

.weak-hw-comment {
  font-size: 12px;
  color: var(--text-secondary);
}

/* AI Analysis Panel */
.ai-analysis-card {
  border-color: #bfdbfe;
  background: linear-gradient(180deg, #f5f9ff 0%, #ffffff 100%);
}

.ai-panel-ops {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ai-stream-box {
  padding: 14px 16px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  max-height: 400px;
  overflow-y: auto;
}

.stream-cursor {
  display: inline-block;
  width: 8px;
  height: 15px;
  background: var(--navy-800);
  margin-left: 3px;
  vertical-align: middle;
  animation: blink 0.9s infinite;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

/* Practice Cards */
.practice-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.practice-card {
  padding: 16px 18px;
  border-radius: 9px;
  border: 1px solid var(--border-color);
  background: #ffffff;
}

.practice-card.is-right {
  border-color: #86efac;
  background: #f0fdf4;
}

.practice-card.is-wrong {
  border-color: #fca5a5;
  background: #fff8f8;
}

.pq-top {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.pq-index {
  font-size: 13px;
  font-weight: 800;
  color: var(--navy-800);
}

.pq-stem {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.65;
  margin-bottom: 10px;
}

.saved-diag-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--navy-800);
  background: var(--navy-50);
  padding: 6px 10px;
  border-radius: 6px;
  margin-bottom: 10px;
}

.pq-input-area {
  margin-bottom: 12px;
}

.choice-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-start;
}

.choice-option {
  height: auto;
  white-space: normal;
  line-height: 1.5;
  margin-right: 0;
}

.short-answer-wrap {
  display: flex;
  flex-direction: column;
}

.pq-actions {
  display: flex;
  justify-content: flex-end;
}

.pq-result-box {
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
}

.pq-verdict {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
}

.pq-verdict.is-ok {
  color: #15803d;
}

.pq-verdict.is-err {
  color: #b91c1c;
}

.pq-std-ans {
  color: var(--navy-800);
}

.pq-analysis {
  color: var(--text-secondary);
  line-height: 1.6;
}

.empty-diag-card {
  padding: 40px 20px;
}

@media (max-width: 1080px) {
  .diag-split,
  .kpi-grid-3 {
    grid-template-columns: 1fr;
  }
}
</style>
