<template>
  <div class="page-container" v-loading="loading">
    <!-- Sub-Navigation Tabs -->
    <div class="subnav-tabs">
      <router-link :to="`/teacher/courses/${courseId}/quizzes`" class="subnav-item is-active">
        组卷与测验管理
      </router-link>
      <router-link :to="`/teacher/courses/${courseId}/questions`" class="subnav-item">
        题库管理
      </router-link>
      <router-link :to="`/teacher/courses/${courseId}/grades`" class="subnav-item">
        课程成绩统计看板
      </router-link>
    </div>

    <div class="page-header">
      <div>
        <h1 class="page-title">组卷与在线测验管理</h1>
        <p class="page-subtitle">支持手动选题与按题型/难度规则自动组卷、配置限时窗口，并提供主观题人工评阅抽屉</p>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadQuizzes">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreateDrawer">
          <el-icon><Plus /></el-icon>
          创建并组卷
        </el-button>
      </div>
    </div>

    <!-- Quiz Cards -->
    <div class="surface-card">
      <div v-if="quizzes.length" class="quiz-list">
        <div v-for="qz in quizzes" :key="qz.id" class="quiz-row">
          <div class="quiz-main">
            <div class="quiz-tags">
              <el-tag :type="statusTag(qz.status)" size="small" effect="dark">
                {{ statusLabel(qz.status) }}
              </el-tag>
              <el-tag v-if="qz.chapter_title" size="small" effect="plain">{{ qz.chapter_title }}</el-tag>
              <el-tag size="small" type="info" effect="light">
                {{ qz.question_count }} 题 · 满分 {{ qz.total_score }} 分
              </el-tag>
              <el-tag v-if="(qz.pending_review_count || 0) > 0" size="small" type="danger" effect="light">
                待批主观题 {{ qz.pending_review_count }} 份
              </el-tag>
            </div>
            <div class="quiz-title">{{ qz.title }}</div>
            <p v-if="qz.description" class="quiz-desc">{{ qz.description }}</p>
            <div class="quiz-meta">
              <span>开放窗口：{{ formatDateTime(qz.start_at) }} ~ {{ formatDateTime(qz.end_at) }}</span>
              <span>限时 {{ qz.duration_minutes }} 分钟</span>
              <span>允许作答 {{ qz.max_attempts }} 次</span>
              <span>已交卷 {{ qz.submitted_attempt_count ?? 0 }} 人次</span>
            </div>
          </div>

          <div class="quiz-actions">
            <el-button type="primary" @click="openAttemptsDrawer(qz)">
              答卷与主观题评阅
            </el-button>
            <el-button plain @click="openEditDrawer(qz)">查看 / 编辑</el-button>
            <el-button v-if="qz.status === 'draft'" plain type="success" @click="changeStatus(qz, 'published')">
              发布测验
            </el-button>
            <el-button v-else-if="qz.status === 'published'" plain type="warning" @click="changeStatus(qz, 'closed')">
              关闭测验
            </el-button>
            <el-button v-else plain @click="changeStatus(qz, 'published')">
              重新开放
            </el-button>
            <el-button plain type="danger" @click="handleDelete(qz)">删除</el-button>
          </div>
        </div>
      </div>

      <el-empty v-else description="当前课程暂无在线测验，点击右上角「创建并组卷」开始">
        <el-button type="primary" @click="openCreateDrawer">立即组卷</el-button>
      </el-empty>
    </div>

    <!-- Create Quiz Drawer (Manual / Rule-based Assembly) -->
    <el-drawer
      v-model="createVisible"
      title="创建测验与智能组卷"
      size="760px"
      destroy-on-close
    >
      <el-form label-position="top">
        <el-form-item label="测验标题" required>
          <el-input v-model="quizForm.title" placeholder="例如：第1-2章阶段综合测验" maxlength="200" />
        </el-form-item>

        <div class="two-col">
          <el-form-item label="关联章节（可选）">
            <el-select v-model="quizForm.chapter_id" clearable placeholder="全课综合" style="width: 100%">
              <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="初始状态">
            <el-radio-group v-model="quizForm.status">
              <el-radio value="published">立即发布</el-radio>
              <el-radio value="draft">保存草稿</el-radio>
            </el-radio-group>
          </el-form-item>
        </div>

        <div class="two-col">
          <el-form-item label="开放开始时间" required>
            <el-date-picker
              v-model="quizForm.start_at"
              type="datetime"
              value-format="YYYY-MM-DDTHH:mm:ss"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item label="开放截止时间" required>
            <el-date-picker
              v-model="quizForm.end_at"
              type="datetime"
              value-format="YYYY-MM-DDTHH:mm:ss"
              style="width: 100%"
            />
          </el-form-item>
        </div>

        <div class="two-col">
          <el-form-item label="答题时长（分钟）">
            <el-input-number v-model="quizForm.duration_minutes" :min="5" :max="300" style="width: 100%" />
          </el-form-item>
          <el-form-item label="最大作答次数">
            <el-input-number v-model="quizForm.max_attempts" :min="1" :max="10" style="width: 100%" />
          </el-form-item>
        </div>

        <el-form-item label="测验说明（可选）">
          <el-input v-model="quizForm.description" type="textarea" :rows="2" placeholder="说明考试范围与注意事项" />
        </el-form-item>

        <el-divider>组卷选题区（当前已选 {{ selectedQuestions.length }} 题 · 合计 {{ selectedTotalScore }} 分）</el-divider>

        <el-tabs v-model="assembleMode">
          <el-tab-pane label="手动从题库勾选" name="manual">
            <!-- Manual Filter Bar (Knowledge Point + Type + Difficulty) -->
            <div class="manual-filter-bar">
              <el-select
                v-model="manualFilters.knowledge_point_id"
                placeholder="按知识点筛选"
                clearable
                size="small"
                style="width: 175px"
              >
                <el-option v-for="kp in allKps" :key="kp.id" :label="kp.name" :value="kp.id" />
              </el-select>
              <el-select
                v-model="manualFilters.question_type"
                placeholder="按题型筛选"
                clearable
                size="small"
                style="width: 115px"
              >
                <el-option label="单选题" value="single_choice" />
                <el-option label="多选题" value="multi_choice" />
                <el-option label="判断题" value="true_false" />
                <el-option label="简答题" value="short_answer" />
              </el-select>
              <el-select
                v-model="manualFilters.difficulty"
                placeholder="按难度筛选"
                clearable
                size="small"
                style="width: 110px"
              >
                <el-option label="简单" value="easy" />
                <el-option label="中等" value="medium" />
                <el-option label="困难" value="hard" />
              </el-select>
              <el-input
                v-model="manualFilters.keyword"
                placeholder="题干关键词"
                clearable
                size="small"
                style="width: 145px"
              />
              <el-button size="small" link @click="resetManualFilters">重置</el-button>
            </div>

            <!-- Auto-pick directly from filtered results -->
            <div v-if="filteredBankQuestions.length" class="filtered-auto-bar">
              <span class="filtered-count">
                当前筛选出 <strong>{{ filteredBankQuestions.length }}</strong> 题：
              </span>
              <span class="rule-unit">随机抽</span>
              <el-input-number
                v-model="filteredPickCount"
                :min="1"
                :max="filteredBankQuestions.length"
                size="small"
                style="width: 88px"
              />
              <span class="rule-unit">题，每题</span>
              <el-input-number
                v-model="filteredPickScore"
                :min="1"
                :max="100"
                size="small"
                style="width: 88px"
              />
              <span class="rule-unit">分</span>
              <el-button size="small" type="primary" plain @click="autoPickFromFiltered">
                从筛选结果自动抽题
              </el-button>
              <el-button size="small" plain @click="selectAllFiltered">
                全选筛选结果
              </el-button>
              <el-button size="small" link type="primary" @click="pushFilterToAutoRules">
                转入自动规则
              </el-button>
            </div>

            <div v-if="filteredBankQuestions.length" class="bank-pick-list">
              <div
                v-for="q in filteredBankQuestions"
                :key="q.id"
                class="bank-pick-item"
                :class="{ 'is-picked': isPicked(q.id) }"
              >
                <el-checkbox
                  :model-value="isPicked(q.id)"
                  @change="togglePickQuestion(q)"
                />
                <div class="pick-info" @click="togglePickQuestion(q)">
                  <div class="pick-tags">
                    <el-tag size="small" effect="light">{{ typeLabel(q.question_type) }}</el-tag>
                    <el-tag :type="diffTag(q.difficulty)" size="small" effect="plain">
                      {{ diffLabel(q.difficulty) }}
                    </el-tag>
                    <el-tag size="small" type="info" effect="plain">{{ q.knowledge_point_name }}</el-tag>
                  </div>
                  <div class="pick-stem">{{ q.stem }}</div>
                </div>
                <el-input-number
                  v-if="isPicked(q.id)"
                  :model-value="getPickedScore(q.id)"
                  :min="1"
                  :max="100"
                  size="small"
                  style="width: 100px"
                  @update:model-value="(val: number | undefined) => setPickedScore(q.id, val || 10)"
                />
              </div>
            </div>
            <el-empty
              v-else
              :description="bankQuestions.length ? '没有符合当前筛选条件的题目，请放宽筛选条件' : '当前课程题库为空，请先前往「题库管理」录入题目'"
              :image-size="72"
            />
          </el-tab-pane>

          <el-tab-pane label="按规则自动抽题" name="auto">
            <div class="auto-rules-box">
              <div v-for="(rule, idx) in autoRules" :key="idx" class="rule-card">
                <div class="rule-row">
                  <el-select v-model="rule.question_type" placeholder="不限题型" clearable size="small" style="width: 112px">
                    <el-option label="单选题" value="single_choice" />
                    <el-option label="多选题" value="multi_choice" />
                    <el-option label="判断题" value="true_false" />
                    <el-option label="简答题" value="short_answer" />
                  </el-select>
                  <el-select
                    v-model="rule.knowledge_point_ids"
                    multiple
                    collapse-tags
                    collapse-tags-tooltip
                    clearable
                    placeholder="按知识点（不限）"
                    size="small"
                    style="width: 210px"
                  >
                    <el-option v-for="kp in allKps" :key="kp.id" :label="kp.name" :value="kp.id" />
                  </el-select>
                  <el-select v-model="rule.difficulty" placeholder="按难度（不限）" clearable size="small" style="width: 120px">
                    <el-option label="简单" value="easy" />
                    <el-option label="中等" value="medium" />
                    <el-option label="困难" value="hard" />
                  </el-select>
                </div>
                <div class="rule-row">
                  <span class="rule-unit">抽取</span>
                  <el-input-number v-model="rule.count" :min="1" :max="50" size="small" style="width: 96px" />
                  <span class="rule-unit">道，每题</span>
                  <el-input-number v-model="rule.score_per_question" :min="1" :max="100" size="small" style="width: 96px" />
                  <span class="rule-unit">分</span>
                  <el-button
                    v-if="autoRules.length > 1"
                    link
                    type="danger"
                    size="small"
                    style="margin-left: auto"
                    @click="autoRules.splice(idx, 1)"
                  >
                    删除规则
                  </el-button>
                </div>
              </div>
              <div class="rule-ops">
                <el-button size="small" plain @click="addAutoRule">+ 添加抽题规则</el-button>
                <el-button size="small" type="primary" plain :loading="previewingAuto" @click="runAutoPreview">
                  按知识点/难度规则抽题并填入试卷
                </el-button>
              </div>
            </div>
          </el-tab-pane>
        </el-tabs>

        <div class="drawer-footer">
          <el-button @click="createVisible = false">取消</el-button>
          <el-button type="primary" :loading="creatingQuiz" @click="submitCreateQuiz">
            确认生成测验（满分 {{ selectedTotalScore }} 分）
          </el-button>
        </div>
      </el-form>
    </el-drawer>

    <!-- Attempts & Subjective Grading Drawer -->
    <el-drawer
      v-model="attemptsVisible"
      :title="`答卷列表与主观题评阅 - ${activeQuiz?.title || ''}`"
      size="820px"
      destroy-on-close
    >
      <div v-loading="attemptsLoading">
        <template v-if="!gradingAttempt">
          <el-table :data="attempts" stripe empty-text="暂无学生提交答卷">
            <el-table-column label="学生" width="160">
              <template #default="{ row }">
                <strong>{{ row.student_name }}</strong>
                <div class="sub-cell">{{ row.student_no }} · {{ row.class_name }}</div>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <el-tag :type="row.status === 'graded' ? 'success' : row.status === 'submitted' ? 'warning' : 'info'" size="small">
                  {{ row.status === 'graded' ? '已判分' : row.status === 'submitted' ? '待批主观题' : '作答中' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="客观 / 主观 / 总分" width="170">
              <template #default="{ row }">
                {{ row.objective_score }} / {{ row.subjective_score }} / <strong>{{ row.total_score }}</strong>
              </template>
            </el-table-column>
            <el-table-column label="交卷时间" min-width="150">
              <template #default="{ row }">{{ formatDateTime(row.submitted_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="130">
              <template #default="{ row }">
                <el-button
                  v-if="row.status !== 'in_progress'"
                  type="primary"
                  link
                  @click="openGradeAttempt(row.id)"
                >
                  {{ row.pending_subjective_count > 0 ? '评阅主观题' : '查看/复核' }}
                </el-button>
                <span v-else class="sub-cell">未交卷</span>
              </template>
            </el-table-column>
          </el-table>
        </template>

        <!-- Single Attempt Detail & Subjective Grading -->
        <template v-else>
          <div class="grade-back-bar">
            <el-button link type="primary" @click="gradingAttempt = null">
              <el-icon><ArrowLeft /></el-icon>
              返回答卷列表
            </el-button>
            <div class="att-summary">
              <strong>{{ gradingAttempt.student_name }}</strong>（{{ gradingAttempt.student_no }}）·
              客观分 {{ gradingAttempt.objective_score }} · 主观分 {{ gradingAttempt.subjective_score }} ·
              总分 <strong>{{ gradingAttempt.total_score }}</strong>
            </div>
          </div>

          <div class="attempt-q-list">
            <div v-for="(q, idx) in gradingAttempt.questions" :key="q.question_id" class="att-q-card">
              <div class="att-q-head">
                <span>第 {{ idx + 1 }} 题 · {{ typeLabel(q.question_type) }}（{{ q.score }} 分）</span>
                <el-tag
                  v-if="q.question_type !== 'short_answer'"
                  :type="q.is_correct ? 'success' : 'danger'"
                  size="small"
                >
                  {{ q.is_correct ? `正确 +${q.earned_score}分` : '错误 0分' }}
                </el-tag>
                <el-tag v-else type="warning" size="small">简答题（人工评阅）</el-tag>
              </div>
              <div class="att-q-stem">{{ q.stem }}</div>
              <div class="att-q-ans">
                <div><strong>学生作答：</strong>{{ formatAnyAnswer(q.student_answer_json, q.question_type) }}</div>
                <div><strong>参考答案：</strong>{{ formatAnyAnswer(q.answer_json, q.question_type) }}</div>
              </div>

              <div v-if="q.question_type === 'short_answer'" class="subj-grade-box">
                <div class="subj-inputs">
                  <span>评分（满分 {{ q.score }}）：</span>
                  <el-input-number
                    v-model="subjScores[q.question_id].score"
                    :min="0"
                    :max="q.score"
                    :precision="1"
                    size="small"
                    @change="(val: number | undefined) => onSubjScoreChange(q.question_id, val ?? 0, q.score)"
                  />
                  <el-checkbox v-model="subjScores[q.question_id].is_correct">判定达标（不计入错题）</el-checkbox>
                </div>
                <el-input
                  v-model="subjScores[q.question_id].teacher_feedback"
                  placeholder="输入本题评语反馈（可选）"
                  size="small"
                  style="margin-top: 8px"
                />
              </div>
            </div>
          </div>

          <div v-if="hasSubjectiveInAttempt" class="drawer-footer">
            <el-button @click="gradingAttempt = null">返回</el-button>
            <el-button type="primary" :loading="savingSubjGrade" @click="submitSubjectiveGrades">
              提交主观题评分并汇总总分
            </el-button>
          </div>
        </template>
      </div>
    </el-drawer>

    <!-- View / Edit Quiz Drawer -->
    <el-drawer
      v-model="editVisible"
      title="查看与编辑测验信息"
      size="660px"
      destroy-on-close
    >
      <div v-loading="editLoading">
        <el-form label-position="top">
          <el-form-item label="测验标题" required>
            <el-input v-model="editForm.title" maxlength="200" />
          </el-form-item>
          <div class="two-col">
            <el-form-item label="关联章节（可选）">
              <el-select v-model="editForm.chapter_id" clearable placeholder="全课综合" style="width: 100%">
                <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
              </el-select>
            </el-form-item>
            <el-form-item label="测验状态">
              <el-select v-model="editForm.status" style="width: 100%">
                <el-option label="草稿" value="draft" />
                <el-option label="已发布" value="published" />
                <el-option label="已关闭" value="closed" />
              </el-select>
            </el-form-item>
          </div>
          <div class="two-col">
            <el-form-item label="开放开始时间" required>
              <el-date-picker
                v-model="editForm.start_at"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                style="width: 100%"
              />
            </el-form-item>
            <el-form-item label="开放截止时间" required>
              <el-date-picker
                v-model="editForm.end_at"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                style="width: 100%"
              />
            </el-form-item>
          </div>
          <div class="two-col">
            <el-form-item label="答题时长（分钟）">
              <el-input-number v-model="editForm.duration_minutes" :min="5" :max="300" style="width: 100%" />
            </el-form-item>
            <el-form-item label="最大作答次数">
              <el-input-number v-model="editForm.max_attempts" :min="1" :max="10" style="width: 100%" />
            </el-form-item>
          </div>
          <el-form-item label="测验说明">
            <el-input v-model="editForm.description" type="textarea" :rows="2" />
          </el-form-item>
        </el-form>

        <el-divider>当前试卷题目构成（共 {{ editingDetail?.questions?.length || 0 }} 题 · 满分 {{ editingDetail?.total_score ?? 0 }} 分）</el-divider>
        <div v-if="editingDetail?.questions?.length" class="attempt-q-list">
          <div v-for="(q, idx) in editingDetail.questions" :key="q.question_id" class="att-q-card">
            <div class="att-q-head">
              <span>第 {{ idx + 1 }} 题 · {{ typeLabel(q.question_type) }}（{{ q.score }} 分）</span>
              <el-tag size="small" type="info" effect="plain">{{ q.knowledge_point_name }}</el-tag>
            </div>
            <div class="att-q-stem">{{ q.stem }}</div>
          </div>
        </div>

        <div class="drawer-footer">
          <el-button @click="editVisible = false">取消</el-button>
          <el-button type="primary" :loading="savingEdit" @click="submitEditQuiz">保存修改</el-button>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listCourseChaptersApi } from '@/api/course'
import {
  autoPreviewQuizApi,
  createQuizApi,
  deleteQuizApi,
  getAttemptDetailApi,
  getCourseQuizzesApi,
  getQuestionsApi,
  getQuizAttemptsApi,
  getQuizDetailApi,
  gradeQuizAttemptApi,
  updateQuizApi
} from '@/api/quiz'
import type {
  ChapterNode,
  DifficultyLevel,
  KnowledgePoint,
  QuestionItem,
  QuestionType,
  QuizAttemptDetail,
  QuizAttemptListItem,
  QuizDetail,
  QuizItem,
  QuizStatus
} from '@/types'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const quizzes = ref<QuizItem[]>([])
const chaptersTree = ref<ChapterNode[]>([])
const bankQuestions = ref<QuestionItem[]>([])

const flatChapters = computed(() => {
  const list: Array<{ id: number; label: string; kps: KnowledgePoint[] }> = []
  const walk = (nodes: ChapterNode[], depth = 0) => {
    for (const n of nodes) {
      list.push({
        id: n.id,
        label: `${depth > 0 ? '└─ ' : ''}${n.title}`,
        kps: n.knowledge_points || []
      })
      if (n.children?.length) walk(n.children, depth + 1)
    }
  }
  walk(chaptersTree.value)
  return list
})

const allKps = computed(() => flatChapters.value.flatMap((c) => c.kps))

// Manual filter state + direct auto-pick from filtered pool
const manualFilters = reactive({
  knowledge_point_id: undefined as number | undefined,
  question_type: '' as QuestionType | '',
  difficulty: '' as DifficultyLevel | '',
  keyword: ''
})
const filteredPickCount = ref(2)
const filteredPickScore = ref(20)

const filteredBankQuestions = computed(() => {
  const kw = manualFilters.keyword.trim().toLowerCase()
  return bankQuestions.value.filter((q) => {
    if (manualFilters.knowledge_point_id && q.knowledge_point_id !== manualFilters.knowledge_point_id) {
      return false
    }
    if (manualFilters.question_type && q.question_type !== manualFilters.question_type) {
      return false
    }
    if (manualFilters.difficulty && q.difficulty !== manualFilters.difficulty) {
      return false
    }
    if (kw && !q.stem.toLowerCase().includes(kw)) {
      return false
    }
    return true
  })
})

// Create Quiz Drawer State
const createVisible = ref(false)
const creatingQuiz = ref(false)
const assembleMode = ref<'manual' | 'auto'>('manual')
const previewingAuto = ref(false)

const quizForm = reactive({
  title: '',
  chapter_id: null as number | null,
  description: '',
  start_at: '',
  end_at: '',
  duration_minutes: 45,
  max_attempts: 1,
  status: 'published' as QuizStatus
})

const selectedQuestions = ref<Array<{ question_id: number; score: number }>>([])
const selectedTotalScore = computed(() =>
  selectedQuestions.value.reduce((acc, q) => acc + Number(q.score || 0), 0)
)

const autoRules = ref<
  Array<{
    question_type: QuestionType | ''
    count: number
    score_per_question: number
    difficulty?: DifficultyLevel | ''
    knowledge_point_ids: number[]
  }>
>([
  { question_type: 'single_choice', count: 2, score_per_question: 20, difficulty: '', knowledge_point_ids: [] },
  { question_type: '', count: 1, score_per_question: 20, difficulty: 'medium', knowledge_point_ids: [] }
])

// Edit Quiz Drawer State
const editVisible = ref(false)
const editLoading = ref(false)
const savingEdit = ref(false)
const editingDetail = ref<QuizDetail | null>(null)
const editForm = reactive({
  title: '',
  chapter_id: null as number | null,
  description: '',
  start_at: '',
  end_at: '',
  duration_minutes: 45,
  max_attempts: 1,
  status: 'published' as QuizStatus
})

// Attempts & Grading Drawer State
const attemptsVisible = ref(false)
const attemptsLoading = ref(false)
const activeQuiz = ref<QuizItem | null>(null)
const attempts = ref<QuizAttemptListItem[]>([])
const gradingAttempt = ref<QuizAttemptDetail | null>(null)
const savingSubjGrade = ref(false)
const subjScores = reactive<
  Record<number, { score: number; is_correct: boolean; teacher_feedback: string }>
>({})

const hasSubjectiveInAttempt = computed(() =>
  Boolean(gradingAttempt.value?.questions.some((q) => q.question_type === 'short_answer'))
)

function statusLabel(s: QuizStatus) {
  return { draft: '草稿', published: '已发布', closed: '已关闭' }[s] || s
}

function statusTag(s: QuizStatus): 'info' | 'success' | 'danger' {
  if (s === 'published') return 'success'
  if (s === 'closed') return 'danger'
  return 'info'
}

function typeLabel(t: QuestionType) {
  return { single_choice: '单选', multi_choice: '多选', true_false: '判断', short_answer: '简答' }[t] || t
}

function diffLabel(d: DifficultyLevel) {
  return { easy: '简单', medium: '中等', hard: '困难' }[d] || d
}

function diffTag(d: DifficultyLevel): 'success' | 'warning' | 'danger' {
  if (d === 'easy') return 'success'
  if (d === 'hard') return 'danger'
  return 'warning'
}

function resetManualFilters() {
  manualFilters.knowledge_point_id = undefined
  manualFilters.question_type = ''
  manualFilters.difficulty = ''
  manualFilters.keyword = ''
}

function selectAllFiltered() {
  let added = 0
  filteredBankQuestions.value.forEach((q) => {
    if (!isPicked(q.id)) {
      selectedQuestions.value.push({
        question_id: q.id,
        score: q.question_type === 'short_answer' ? 30 : filteredPickScore.value
      })
      added += 1
    }
  })
  ElMessage.success(added > 0 ? `已将筛选出的 ${added} 道新题加入试卷` : '当前筛选题目已全部在试卷中')
}

function autoPickFromFiltered() {
  const pool = filteredBankQuestions.value.filter((q) => !isPicked(q.id))
  if (!pool.length) {
    ElMessage.warning('当前筛选出的题目均已加入试卷')
    return
  }
  const want = Math.min(filteredPickCount.value, pool.length)
  const shuffled = [...pool].sort(() => Math.random() - 0.5).slice(0, want)
  shuffled.forEach((q) => {
    selectedQuestions.value.push({ question_id: q.id, score: filteredPickScore.value })
  })
  ElMessage.success(`已从当前筛选结果中随机抽取 ${shuffled.length} 题加入试卷`)
}

function pushFilterToAutoRules() {
  autoRules.value.push({
    question_type: manualFilters.question_type || '',
    count: Math.max(1, Math.min(filteredPickCount.value, filteredBankQuestions.value.length || 1)),
    score_per_question: filteredPickScore.value,
    difficulty: manualFilters.difficulty || '',
    knowledge_point_ids: manualFilters.knowledge_point_id ? [manualFilters.knowledge_point_id] : []
  })
  assembleMode.value = 'auto'
  ElMessage.success('已将当前筛选条件追加为一条自动抽题规则')
}

function formatAnyAnswer(val: unknown, qType: QuestionType) {
  if (val === null || val === undefined || val === '') return '（未作答）'
  if (qType === 'true_false') return val === true || val === 'true' ? '正确' : '错误'
  if (Array.isArray(val)) return val.join('、')
  return String(val)
}

function isoOffset(hours: number) {
  const d = new Date(Date.now() + hours * 3600 * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:00`
}

async function loadQuizzes() {
  if (!courseId.value) return
  loading.value = true
  try {
    const [qRes, chRes] = await Promise.all([
      getCourseQuizzesApi(courseId.value),
      listCourseChaptersApi(courseId.value)
    ])
    quizzes.value = qRes.items || []
    chaptersTree.value = chRes || []
  } finally {
    loading.value = false
  }
}

async function openCreateDrawer() {
  quizForm.title = ''
  quizForm.chapter_id = null
  quizForm.description = ''
  quizForm.start_at = isoOffset(0)
  quizForm.end_at = isoOffset(24 * 14)
  quizForm.duration_minutes = 45
  quizForm.max_attempts = 1
  quizForm.status = 'published'
  selectedQuestions.value = []
  assembleMode.value = 'manual'
  createVisible.value = true

  const bankRes = await getQuestionsApi(courseId.value, { page: 1, page_size: 100 })
  bankQuestions.value = bankRes.items || []
}

function isPicked(qid: number) {
  return selectedQuestions.value.some((x) => x.question_id === qid)
}

function togglePickQuestion(q: QuestionItem) {
  const idx = selectedQuestions.value.findIndex((x) => x.question_id === q.id)
  if (idx >= 0) {
    selectedQuestions.value.splice(idx, 1)
  } else {
    selectedQuestions.value.push({
      question_id: q.id,
      score: q.question_type === 'short_answer' ? 30 : 20
    })
  }
}

function getPickedScore(qid: number) {
  return selectedQuestions.value.find((x) => x.question_id === qid)?.score ?? 20
}

function setPickedScore(qid: number, score: number) {
  const found = selectedQuestions.value.find((x) => x.question_id === qid)
  if (found) found.score = score
}

function addAutoRule() {
  autoRules.value.push({
    question_type: '',
    count: 1,
    score_per_question: 20,
    difficulty: '',
    knowledge_point_ids: []
  })
}

async function runAutoPreview() {
  previewingAuto.value = true
  try {
    const res = await autoPreviewQuizApi(
      courseId.value,
      autoRules.value.map((r) => ({
        question_type: r.question_type || null,
        count: r.count,
        score_per_question: r.score_per_question,
        difficulty: r.difficulty || null,
        knowledge_point_ids: r.knowledge_point_ids.length ? r.knowledge_point_ids : null
      }))
    )
    selectedQuestions.value = res.items.map((x) => ({
      question_id: x.question_id,
      score: x.score
    }))
    assembleMode.value = 'manual'
    ElMessage.success(`已按规则抽取 ${res.items.length} 道题目，总分 ${res.total_score} 分`)
  } finally {
    previewingAuto.value = false
  }
}

async function submitCreateQuiz() {
  if (!quizForm.title.trim()) {
    ElMessage.warning('请填写测验标题')
    return
  }
  if (!selectedQuestions.value.length) {
    ElMessage.warning('请至少选择一道题目加入试卷')
    return
  }
  creatingQuiz.value = true
  try {
    await createQuizApi(courseId.value, {
      title: quizForm.title.trim(),
      chapter_id: quizForm.chapter_id,
      description: quizForm.description.trim() || null,
      start_at: quizForm.start_at,
      end_at: quizForm.end_at,
      duration_minutes: quizForm.duration_minutes,
      max_attempts: quizForm.max_attempts,
      status: quizForm.status,
      questions: selectedQuestions.value.map((q, idx) => ({
        question_id: q.question_id,
        score: q.score,
        sort_order: idx + 1
      }))
    })
    ElMessage.success('在线测验创建成功')
    createVisible.value = false
    await loadQuizzes()
  } finally {
    creatingQuiz.value = false
  }
}

async function changeStatus(qz: QuizItem, nextStatus: QuizStatus) {
  await updateQuizApi(qz.id, { status: nextStatus })
  ElMessage.success('测验状态已更新')
  await loadQuizzes()
}

async function handleDelete(qz: QuizItem) {
  try {
    await ElMessageBox.confirm(`确定删除测验「${qz.title}」吗？`, '删除测验', { type: 'warning' })
    await deleteQuizApi(qz.id)
    ElMessage.success('测验已删除')
    await loadQuizzes()
  } catch {
    // cancelled
  }
}

async function openAttemptsDrawer(qz: QuizItem) {
  activeQuiz.value = qz
  gradingAttempt.value = null
  attemptsVisible.value = true
  attemptsLoading.value = true
  try {
    const res = await getQuizAttemptsApi(qz.id)
    attempts.value = res.items || []
  } finally {
    attemptsLoading.value = false
  }
}

async function openEditDrawer(qz: QuizItem) {
  editVisible.value = true
  editLoading.value = true
  editingDetail.value = null
  try {
    const detail = await getQuizDetailApi(qz.id)
    editingDetail.value = detail
    editForm.title = detail.title
    editForm.chapter_id = detail.chapter_id ?? null
    editForm.description = detail.description || ''
    editForm.start_at = detail.start_at.slice(0, 19)
    editForm.end_at = detail.end_at.slice(0, 19)
    editForm.duration_minutes = detail.duration_minutes
    editForm.max_attempts = detail.max_attempts
    editForm.status = detail.status
  } finally {
    editLoading.value = false
  }
}

async function submitEditQuiz() {
  if (!editingDetail.value) return
  if (!editForm.title.trim()) {
    ElMessage.warning('请填写测验标题')
    return
  }
  savingEdit.value = true
  try {
    await updateQuizApi(editingDetail.value.id, {
      title: editForm.title.trim(),
      chapter_id: editForm.chapter_id,
      description: editForm.description.trim() || null,
      start_at: editForm.start_at,
      end_at: editForm.end_at,
      duration_minutes: editForm.duration_minutes,
      max_attempts: editForm.max_attempts,
      status: editForm.status
    })
    ElMessage.success('测验信息已更新')
    editVisible.value = false
    await loadQuizzes()
  } finally {
    savingEdit.value = false
  }
}

function onSubjScoreChange(questionId: number, score: number, maxScore: number) {
  if (subjScores[questionId]) {
    subjScores[questionId].is_correct = score >= maxScore * 0.6
  }
}

async function openGradeAttempt(attemptId: number) {
  attemptsLoading.value = true
  try {
    const detail = await getAttemptDetailApi(attemptId)
    gradingAttempt.value = detail
    detail.questions.forEach((q) => {
      if (q.question_type === 'short_answer') {
        const alreadyGraded = q.is_correct !== null && q.is_correct !== undefined
        const initScore = alreadyGraded
          ? Number(q.earned_score ?? 0)
          : Math.round(q.score * 0.8)
        subjScores[q.question_id] = {
          score: initScore,
          is_correct: alreadyGraded ? Boolean(q.is_correct) : initScore >= q.score * 0.6,
          teacher_feedback: q.teacher_feedback || ''
        }
      }
    })
  } finally {
    attemptsLoading.value = false
  }
}

async function submitSubjectiveGrades() {
  if (!gradingAttempt.value) return
  const items = gradingAttempt.value.questions
    .filter((q) => q.question_type === 'short_answer')
    .map((q) => ({
      question_id: q.question_id,
      score: subjScores[q.question_id].score,
      is_correct: subjScores[q.question_id].is_correct,
      teacher_feedback: subjScores[q.question_id].teacher_feedback
    }))

  savingSubjGrade.value = true
  try {
    gradingAttempt.value = await gradeQuizAttemptApi(gradingAttempt.value.id, items)
    ElMessage.success('主观题评阅已保存，总分与课程综合成绩已自动更新')
    if (activeQuiz.value) {
      const res = await getQuizAttemptsApi(activeQuiz.value.id)
      attempts.value = res.items || []
    }
    await loadQuizzes()
  } finally {
    savingSubjGrade.value = false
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

.header-actions {
  display: flex;
  gap: 10px;
}

.quiz-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.quiz-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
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
  flex-wrap: wrap;
  gap: 8px;
  flex-shrink: 0;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.bank-pick-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 360px;
  overflow-y: auto;
}

.bank-pick-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.bank-pick-item.is-picked {
  border-color: var(--navy-800);
  background: var(--navy-50);
}

.pick-info {
  flex: 1;
  min-width: 0;
  cursor: pointer;
}

.pick-tags {
  display: flex;
  gap: 6px;
  margin-bottom: 4px;
}

.pick-stem {
  font-size: 13.5px;
  color: var(--text-primary);
}

.manual-filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.filtered-auto-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--navy-50);
  border: 1px solid #dbeafe;
  margin-bottom: 10px;
  font-size: 12.5px;
}

.filtered-count {
  color: var(--navy-800);
}

.auto-rules-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rule-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #f8fafc;
}

.rule-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.rule-unit {
  font-size: 13px;
  color: var(--text-secondary);
}

.rule-ops {
  display: flex;
  gap: 10px;
  margin-top: 6px;
}

.drawer-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid var(--border-light);
}

.sub-cell {
  font-size: 12px;
  color: var(--text-muted);
}

.grade-back-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-light);
}

.att-summary {
  font-size: 13px;
  color: var(--text-secondary);
}

.attempt-q-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.att-q-card {
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.att-q-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 6px;
}

.att-q-stem {
  font-size: 14px;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.att-q-ans {
  font-size: 13px;
  color: var(--text-secondary);
  background: #f8fafc;
  padding: 8px 10px;
  border-radius: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.subj-grade-box {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-color);
}

.subj-inputs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 13px;
}
</style>
