<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <div class="back-link" @click="router.push(`/teacher/courses/${courseId}/homeworks`)">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回作业列表</span>
        </div>
        <h1 class="page-title">{{ homework?.title || '作业批改与 AI 智能预评工作台' }}</h1>
        <p class="page-subtitle" v-if="homework">
          满分 {{ homework.max_score }} 分 · 截止时间 {{ formatDateTime(homework.deadline_at) }}
          <template v-if="homework.knowledge_point_name">
            · 关联知识点：{{ homework.knowledge_point_name }}
          </template>
        </p>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadSubmissions">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button
          type="warning"
          :loading="batchAiGrading"
          :disabled="selectedSubIds.length === 0"
          @click="handleBatchAiGrading"
        >
          <el-icon><MagicStick /></el-icon>
          批量 AI 智能预评{{ selectedSubIds.length ? `（已选 ${selectedSubIds.length} 份）` : '' }}
        </el-button>
        <el-button type="primary" plain :loading="exportingZip" @click="handleExportZip">
          <el-icon><Download /></el-icon>
          {{ filterClassId ? '按选中班级打包下载 ZIP' : '全部班级打包下载 ZIP' }}
        </el-button>
      </div>
    </div>

    <!-- Filter Toolbar -->
    <div class="surface-card toolbar-card">
      <div class="toolbar-row">
        <el-select
          v-model="filterClassId"
          placeholder="按班级筛选"
          clearable
          style="width: 190px"
          @change="loadSubmissions"
        >
          <el-option v-for="c in classes" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>

        <el-select
          v-model="filterStatus"
          placeholder="批改状态"
          clearable
          style="width: 165px"
          @change="loadSubmissions"
        >
          <el-option label="已提交待批" value="submitted" />
          <el-option label="AI 预评中" value="ai_grading" />
          <el-option label="AI 预评草稿" value="ai_draft" />
          <el-option label="已发布成绩" value="published" />
        </el-select>

        <el-input
          v-model="filterKeyword"
          placeholder="搜索学号或姓名"
          clearable
          style="width: 210px"
          @keyup.enter="loadSubmissions"
          @clear="loadSubmissions"
        />

        <el-button type="primary" plain @click="loadSubmissions">查询</el-button>

        <div class="toolbar-stats">
          当前筛选 <strong>{{ submissions.length }}</strong> 份 ·
          全课已提交 <strong>{{ homework?.submitted_count ?? submissions.length }}</strong> /
          在修 <strong>{{ homework?.total_students ?? '-' }}</strong> 人 ·
          已发布 <strong>{{ homework?.graded_count ?? 0 }}</strong> 份
        </div>
      </div>
    </div>

    <!-- Real-time Batch AI Grading Progress Banner -->
    <div v-if="batchAiGrading" class="surface-card batch-progress-card">
      <div class="batch-progress-head">
        <div class="batch-progress-info">
          <el-tag type="warning" effect="dark" size="small">AI 逐份预评进行中</el-tag>
          <span class="batch-progress-text">
            已完成 <strong>{{ batchProgress.done }}</strong> / {{ batchProgress.total }} 份
            <template v-if="batchProgress.currentStudent">
              · 当前正在预评：<strong>{{ batchProgress.currentStudent }}</strong>
            </template>
            （成功 {{ batchProgress.succeeded }} 份<template v-if="batchProgress.failed > 0">，失败 {{ batchProgress.failed }} 份</template>）
          </span>
        </div>
        <div class="batch-progress-right">
          <span class="batch-progress-tip">预计单份耗时 5～15 秒，请勿关闭页面</span>
          <el-button
            size="small"
            type="danger"
            plain
            :disabled="batchCancelRequested"
            @click="cancelRemainingBatchAiGrading"
          >
            {{ batchCancelRequested ? '正在停止...' : '停止剩余预评' }}
          </el-button>
        </div>
      </div>
      <el-progress
        :percentage="batchProgressPercent"
        :stroke-width="10"
        status="warning"
        striped
        striped-flow
      />
    </div>

    <!-- Left 36% / Right 64% Grading Split -->
    <div class="grading-split">
      <!-- Left: Submission List with Multi-Select for Batch AI Pre-Grading -->
      <section class="surface-card list-pane">
        <div class="section-header">
          <h2 class="section-title">学生提交名单</h2>
          <div v-if="submissions.length" class="select-ops">
            <el-button link type="primary" size="small" @click="selectAllPending">
              全选待发布
            </el-button>
            <el-button
              v-if="selectedSubIds.length"
              link
              type="info"
              size="small"
              @click="selectedSubIds = []"
            >
              清空({{ selectedSubIds.length }})
            </el-button>
          </div>
        </div>

        <div v-if="submissions.length" class="sub-list">
          <div
            v-for="sub in submissions"
            :key="sub.id"
            class="sub-item"
            :class="{
              'is-active': selectedSub?.id === sub.id,
              'is-ungraded': sub.status !== 'published'
            }"
            @click="selectSubmission(sub)"
          >
            <div class="sub-item-top">
              <div class="sub-student">
                <el-checkbox
                  :model-value="selectedSubIds.includes(sub.id)"
                  :disabled="sub.status === 'published' || sub.status === 'ai_grading'"
                  @click.stop
                  @change="(val: unknown) => toggleSelectSub(sub.id, Boolean(val))"
                />
                <span class="stu-name">{{ sub.student_name }}</span>
                <span class="stu-no">{{ sub.student_no }}</span>
              </div>
              <el-tag :type="statusTagType(sub.status)" size="small" effect="light">
                {{ statusLabel(sub.status) }}
              </el-tag>
            </div>
            <div class="sub-item-meta">
              <span>{{ sub.class_name || '未分班' }}</span>
              <span>提交 {{ sub.submit_count }} 次</span>
              <span
                v-if="sub.ai_grading_record && sub.status === 'ai_draft'"
                class="ai-score-pill"
              >
                AI 建议 {{ sub.ai_grading_record.suggested_score }} 分
              </span>
              <span v-if="sub.final_score !== null && sub.final_score !== undefined" class="score-pill">
                {{ sub.final_score }} 分
              </span>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无符合条件的学生提交记录" :image-size="76" />
      </section>

      <!-- Right: Answer Viewer + AI Pre-Grading Card + Teacher Review Form -->
      <section class="surface-card detail-pane">
        <template v-if="selectedSub">
          <div class="detail-head">
            <div>
              <h2 class="detail-stu-title">
                {{ selectedSub.student_name }}（{{ selectedSub.student_no }}）
              </h2>
              <div class="detail-stu-sub">
                {{ selectedSub.major_name }} · {{ selectedSub.class_name }} ·
                最后提交：{{ formatDateTime(selectedSub.submitted_at) }}（第 {{ selectedSub.submit_count }} 次）
              </div>
            </div>
            <div class="detail-head-right">
              <el-button
                v-if="selectedSub.status !== 'published'"
                size="small"
                type="warning"
                plain
                :loading="singleAiGrading"
                :disabled="selectedSub.status === 'ai_grading'"
                @click="handleSingleAiGrading(selectedSub)"
              >
                <el-icon><MagicStick /></el-icon>
                {{ selectedSub.ai_grading_record ? '重新 AI 预评' : 'AI 智能预评' }}
              </el-button>
              <el-tag :type="statusTagType(selectedSub.status)" effect="dark">
                {{ statusLabel(selectedSub.status) }}
              </el-tag>
            </div>
          </div>

          <!-- AI Pre-Grading In-Progress Notice -->
          <el-alert
            v-if="selectedSub.status === 'ai_grading'"
            type="info"
            show-icon
            :closable="false"
            style="margin-bottom: 16px"
            title="AI 智能预评进行中"
            description="系统正在执行 PII 脱敏并调用 DeepSeek 大模型生成建议得分与分项扣分明细，请稍候片刻后点击刷新查看结果。"
          />

          <!-- AI Pre-Grading Review Card -->
          <div v-if="selectedSub.ai_grading_record" class="ai-draft-card">
            <div class="ai-draft-head">
              <div class="ai-draft-title-group">
                <el-icon color="#1b365d"><MagicStick /></el-icon>
                <span class="ai-draft-title">AI 智能预评建议</span>
                <el-tag size="small" type="primary" effect="plain">
                  {{ selectedSub.ai_grading_record.model_name || 'deepseek-chat' }}
                </el-tag>
                <el-tag size="small" :type="reviewStatusTagType(selectedSub.ai_grading_record.review_status)">
                  {{ reviewStatusLabel(selectedSub.ai_grading_record.review_status) }}
                </el-tag>
              </div>
              <el-button
                type="primary"
                size="small"
                @click="adoptAiSuggestion(selectedSub.ai_grading_record)"
              >
                <el-icon><Check /></el-icon>
                采纳 AI 建议填入评分
              </el-button>
            </div>

            <!-- Over-8000-Chars Truncation Alert -->
            <el-alert
              v-if="isSubmissionTruncated(selectedSub)"
              type="warning"
              show-icon
              :closable="false"
              class="ai-sub-alert"
              title="超长文本截断警示（超过 8000 字符）"
              description="该份作业提取文本超过 8000 字符，送入大模型前已执行「头尾保留截断」处理，中段内容未参与 AI 评阅，请教师务必人工核查原文与附件中段后再确认最终成绩。"
            />

            <!-- PII Masking Notice -->
            <div class="pii-notice-bar">
              <el-icon color="#0d9488"><Lock /></el-icon>
              <span>
                <strong>隐私脱敏保护：</strong>{{ formatPiiSummary(selectedSub.ai_grading_record.pii_masked_summary) }}
              </span>
            </div>

            <!-- Suggested Score + Comment -->
            <div class="ai-score-summary">
              <div class="ai-score-box">
                <div class="ai-score-label">AI 建议得分</div>
                <div class="ai-score-val">
                  {{ selectedSub.ai_grading_record.suggested_score }}
                  <span class="ai-score-max">/ {{ homework?.max_score ?? 100 }}</span>
                </div>
              </div>
              <div class="ai-comment-box">
                <div class="ai-comment-label">AI 建议评语</div>
                <div class="ai-comment-text">
                  {{ selectedSub.ai_grading_record.suggested_comment || '（无建议评语）' }}
                </div>
              </div>
            </div>

            <!-- Deduction Details Table -->
            <div v-if="selectedSub.ai_grading_record.deduction_details?.length" class="ai-deduction-wrap">
              <div class="ai-deduction-title">分项扣分明细</div>
              <el-table
                :data="selectedSub.ai_grading_record.deduction_details"
                size="small"
                border
                stripe
                style="width: 100%"
              >
                <el-table-column prop="item" label="评分项" min-width="140" />
                <el-table-column label="扣分" width="90" align="center">
                  <template #default="{ row }">
                    <span class="deduct-num">-{{ row.deduct }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="reason" label="扣分依据与说明" min-width="220" />
              </el-table>
            </div>
          </div>

          <!-- Reference Answer Collapsible -->
          <el-collapse v-if="homework?.reference_answer || homework?.grading_rubric" class="ref-collapse">
            <el-collapse-item title="查看本题参考答案与评分标准" name="ref">
              <div v-if="homework?.grading_rubric" class="ref-block">
                <div class="ref-label">评分标准</div>
                <div class="ref-text">{{ homework.grading_rubric }}</div>
              </div>
              <div v-if="homework?.reference_answer" class="ref-block">
                <div class="ref-label">参考答案</div>
                <div class="ref-text">{{ homework.reference_answer }}</div>
              </div>
            </el-collapse-item>
          </el-collapse>

          <!-- Student Text Content -->
          <div class="answer-section">
            <div class="block-title">学生在线作答内容</div>
            <pre v-if="selectedSub.content_text" class="answer-text-box">{{ selectedSub.content_text }}</pre>
            <div v-else class="muted-hint">学生未填写在线文本内容</div>
          </div>

          <!-- Student Attachment -->
          <div class="answer-section">
            <div class="block-title">提交附件</div>
            <div v-if="selectedSub.has_attachment" class="attachment-bar">
              <div class="att-info">
                <el-icon><Document /></el-icon>
                <span>{{ selectedSub.attachment_name }}</span>
              </div>
              <el-button size="small" type="primary" plain @click="handleDownloadAttachment(selectedSub)">
                <el-icon><Download /></el-icon>
                下载附件
              </el-button>
            </div>
            <div v-else class="muted-hint">未上传附件</div>
          </div>

          <!-- Mandatory Teacher Review & Publish Form -->
          <div class="grade-form-box">
            <div class="block-title-row">
              <span class="block-title">教师复核评分与发布</span>
              <span class="teacher-confirm-note">
                AI 预评仅作辅助草稿，须经教师复核微调并点击「确认并发布成绩」方可生效
              </span>
            </div>
            <el-form label-position="top">
              <div class="grade-row">
                <el-form-item :label="`最终得分（满分 ${homework?.max_score ?? 100} 分）`">
                  <el-input-number
                    v-model="gradeForm.final_score"
                    :min="0"
                    :max="homework?.max_score ?? 100"
                    :precision="1"
                    :step="1"
                    style="width: 200px"
                  />
                </el-form-item>
              </div>
              <el-form-item label="教师评语反馈">
                <el-input
                  v-model="gradeForm.teacher_comment"
                  type="textarea"
                  :rows="4"
                  placeholder="输入针对本次作业的扣分说明、优点肯定或改进建议（可点击上方「采纳 AI 建议填入评分」后微调）..."
                />
              </el-form-item>
            </el-form>

            <div class="grade-actions">
              <el-button :loading="savingGrade" plain @click="submitGrade('save_draft')">
                保存草稿（暂不发布）
              </el-button>
              <el-button :loading="savingGrade" type="primary" @click="submitGrade('publish')">
                确认并发布成绩
              </el-button>
            </div>
          </div>
        </template>

        <el-empty v-else description="请在左侧选择一位学生的提交记录开始批改" :image-size="96" />
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { batchAiGradingApi } from '@/api/ai'
import {
  downloadSubmissionAttachmentApi,
  exportHomeworkSubmissionsZipApi,
  getHomeworkSubmissionsApi,
  gradeSubmissionApi
} from '@/api/homework'
import { useCourseContextStore } from '@/stores/courseContext'
import type { AiGradingRecordItem, HomeworkItem, TeacherSubmissionItem } from '@/types'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const courseContext = useCourseContextStore()
const courseId = computed(() => Number(route.params.courseId))
const homeworkId = computed(() => Number(route.params.homeworkId))

const loading = ref(false)
const exportingZip = ref(false)
const savingGrade = ref(false)
const batchAiGrading = ref(false)
const singleAiGrading = ref(false)
const batchCancelRequested = ref(false)
const batchProgress = reactive({
  total: 0,
  done: 0,
  succeeded: 0,
  failed: 0,
  currentStudent: ''
})

const batchProgressPercent = computed(() => {
  if (batchProgress.total <= 0) return 0
  return Math.min(100, Math.round((batchProgress.done / batchProgress.total) * 100))
})

function cancelRemainingBatchAiGrading() {
  batchCancelRequested.value = true
  ElMessage.info('将在当前这份作业预评完成后停止后续队列')
}

const homework = ref<HomeworkItem | null>(null)
const classes = ref<Array<{ id: number; name: string }>>([])
const submissions = ref<TeacherSubmissionItem[]>([])
const selectedSub = ref<TeacherSubmissionItem | null>(null)
const selectedSubIds = ref<number[]>([])

const filterClassId = ref<number | undefined>(undefined)
const filterStatus = ref<string>('')
const filterKeyword = ref<string>('')

const gradeForm = reactive({
  final_score: 0,
  teacher_comment: ''
})

function statusLabel(s: string) {
  const map: Record<string, string> = {
    submitted: '待批改',
    ai_grading: 'AI 预评中',
    ai_draft: 'AI 草稿待审',
    published: '已发布'
  }
  return map[s] || s
}

function statusTagType(s: string): 'info' | 'warning' | 'success' | 'primary' {
  if (s === 'published') return 'success'
  if (s === 'ai_draft') return 'warning'
  if (s === 'ai_grading') return 'primary'
  return 'info'
}

function reviewStatusLabel(s?: string) {
  const map: Record<string, string> = {
    pending_review: '待教师复核',
    approved: '教师已采纳发布',
    modified: '教师微调后发布',
    rejected: '已驳回'
  }
  return map[s || ''] || '待复核'
}

function reviewStatusTagType(s?: string): 'warning' | 'success' | 'info' | 'danger' {
  if (s === 'approved' || s === 'modified') return 'success'
  if (s === 'rejected') return 'danger'
  return 'warning'
}

function isSubmissionTruncated(sub: TeacherSubmissionItem): boolean {
  if (sub.ai_grading_record?.is_truncated) return true
  const preview = sub.extracted_text_preview || ''
  if (preview.includes('截断') || preview.includes('已省略')) return true
  return false
}

function formatPiiSummary(summary?: string | Record<string, number> | null): string {
  if (!summary) {
    return '外发 DeepSeek API 前已由后端 PII 脱敏引擎自动隐藏学生姓名、学号、手机号与邮箱。'
  }
  if (typeof summary === 'string') return summary
  const entries = Object.entries(summary).filter(([, v]) => Number(v) > 0)
  if (!entries.length) {
    return '外发前已执行 PII 脱敏校验，未检测到额外敏感个人信息。'
  }
  const labelMap: Record<string, string> = {
    name: '姓名',
    student_no: '学号',
    user_code: '学工号',
    phone: '手机号',
    email: '邮箱',
    username: '用户名',
    total: '合计'
  }
  const parts = entries.map(([k, v]) => `${labelMap[k] || k} ${v} 处`)
  return `外发前已完成 PII 隐私脱敏（${parts.join('、')}）。`
}

function toggleSelectSub(id: number, checked: boolean) {
  if (checked) {
    if (!selectedSubIds.value.includes(id)) {
      selectedSubIds.value = [...selectedSubIds.value, id]
    }
  } else {
    selectedSubIds.value = selectedSubIds.value.filter((x) => x !== id)
  }
}

function selectAllPending() {
  selectedSubIds.value = submissions.value
    .filter((s) => s.status !== 'published' && s.status !== 'ai_grading')
    .map((s) => s.id)
  if (!selectedSubIds.value.length) {
    ElMessage.info('当前列表中暂无待批改的学生提交')
  }
}

function selectSubmission(sub: TeacherSubmissionItem) {
  selectedSub.value = sub
  const fallbackScore =
    sub.final_score ??
    (homework.value?.max_score ? Math.round(homework.value.max_score * 0.85) : 85)
  gradeForm.final_score = fallbackScore
  gradeForm.teacher_comment = sub.teacher_comment || ''
}

function adoptAiSuggestion(record: AiGradingRecordItem) {
  const maxScore = homework.value?.max_score ?? 100
  const clamped = Math.max(0, Math.min(maxScore, Number(record.suggested_score) || 0))
  gradeForm.final_score = clamped
  gradeForm.teacher_comment = record.suggested_comment || ''
  ElMessage.success('已将 AI 建议得分与评语填入下方表单，请复核微调后点击「确认并发布成绩」')
}

async function loadSubmissions() {
  if (!homeworkId.value) return
  loading.value = true
  try {
    const res = await getHomeworkSubmissionsApi(homeworkId.value, {
      class_id: filterClassId.value,
      status: filterStatus.value || undefined,
      keyword: filterKeyword.value.trim() || undefined
    })
    homework.value = res.homework
    classes.value = res.classes || []
    submissions.value = res.items || []
    // Clean stale selected IDs
    const validSet = new Set(
      submissions.value.filter((s) => s.status !== 'published').map((s) => s.id)
    )
    selectedSubIds.value = selectedSubIds.value.filter((id) => validSet.has(id))

    if (selectedSub.value) {
      const updated = submissions.value.find((s) => s.id === selectedSub.value?.id)
      if (updated) {
        selectSubmission(updated)
      } else if (submissions.value.length) {
        selectSubmission(submissions.value[0])
      } else {
        selectedSub.value = null
      }
    } else if (submissions.value.length) {
      selectSubmission(submissions.value[0])
    }
  } catch {
    // handled
  } finally {
    loading.value = false
  }
}

async function handleBatchAiGrading() {
  if (!selectedSubIds.value.length) {
    ElMessage.warning('请先在左侧勾选需要 AI 预评的学生提交')
    return
  }
  const targetIds = [...selectedSubIds.value]
  batchAiGrading.value = true
  batchCancelRequested.value = false
  batchProgress.total = targetIds.length
  batchProgress.done = 0
  batchProgress.succeeded = 0
  batchProgress.failed = 0
  batchProgress.currentStudent = ''

  try {
    for (const subId of targetIds) {
      if (batchCancelRequested.value) break
      const stu = submissions.value.find((s) => s.id === subId)
      batchProgress.currentStudent = stu ? `${stu.student_name}（${stu.student_no}）` : `#${subId}`
      try {
        const res = await batchAiGradingApi(homeworkId.value, [subId])
        batchProgress.succeeded += res.succeeded
        batchProgress.failed += res.failed
      } catch {
        batchProgress.failed += 1
      } finally {
        batchProgress.done += 1
      }
      await loadSubmissions()
    }

    const cancelledCount = targetIds.length - batchProgress.done
    if (batchCancelRequested.value && cancelledCount > 0) {
      ElMessage.info(
        `已停止剩余预评：已完成 ${batchProgress.done} 份（成功 ${batchProgress.succeeded} 份，失败 ${batchProgress.failed} 份），跳过 ${cancelledCount} 份`
      )
    } else if (batchProgress.failed > 0 && batchProgress.succeeded > 0) {
      ElMessage.warning(
        `批量 AI 预评完成：成功 ${batchProgress.succeeded} 份，失败 ${batchProgress.failed} 份（失败项已自动回退待批改状态）`
      )
    } else if (batchProgress.failed > 0 && batchProgress.succeeded === 0) {
      ElMessage.error(`AI 预评失败（${batchProgress.failed} 份），已自动回退待批改状态供人工批改`)
    } else {
      ElMessage.success(
        `批量 AI 预评完成（共 ${batchProgress.succeeded} 份），请在右侧逐一复核微调后发布成绩`
      )
    }
    selectedSubIds.value = []
  } finally {
    batchAiGrading.value = false
    batchCancelRequested.value = false
    batchProgress.currentStudent = ''
  }
}

async function handleSingleAiGrading(sub: TeacherSubmissionItem) {
  singleAiGrading.value = true
  try {
    const res = await batchAiGradingApi(homeworkId.value, [sub.id])
    if (res.succeeded > 0) {
      ElMessage.success('AI 智能预评完成，请查看建议并复核后发布')
    } else {
      const errMsg = res.results?.[0]?.error_message || 'AI 预评失败，已自动回退待批改状态'
      ElMessage.error(errMsg)
    }
    await loadSubmissions()
  } catch {
    await loadSubmissions()
  } finally {
    singleAiGrading.value = false
  }
}

async function submitGrade(action: 'publish' | 'save_draft') {
  if (!selectedSub.value) return
  savingGrade.value = true
  try {
    const updated = await gradeSubmissionApi(selectedSub.value.id, {
      final_score: gradeForm.final_score,
      teacher_comment: gradeForm.teacher_comment,
      action
    })
    ElMessage.success(action === 'publish' ? '成绩已复核并发布至学生端' : '评分草稿已保存')
    const idx = submissions.value.findIndex((s) => s.id === updated.id)
    if (idx >= 0) submissions.value[idx] = updated
    selectSubmission(updated)
    if (action === 'publish') {
      await Promise.all([loadSubmissions(), courseContext.loadCourse(courseId.value, true)])
    }
  } finally {
    savingGrade.value = false
  }
}

async function handleExportZip() {
  exportingZip.value = true
  try {
    await exportHomeworkSubmissionsZipApi(homeworkId.value, {
      class_id: filterClassId.value
    })
    ElMessage.success('作业压缩包已开始下载')
  } catch {
    ElMessage.warning('当前筛选条件下暂无可导出的提交记录')
  } finally {
    exportingZip.value = false
  }
}

async function handleDownloadAttachment(sub: TeacherSubmissionItem) {
  try {
    await downloadSubmissionAttachmentApi(sub.id, sub.attachment_name || undefined)
  } catch {
    ElMessage.error('附件下载失败')
  }
}

watch(homeworkId, loadSubmissions)
onMounted(loadSubmissions)
</script>

<style scoped>
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--navy-700);
  cursor: pointer;
  margin-bottom: 6px;
}

.back-link:hover {
  text-decoration: underline;
}

.header-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.toolbar-card {
  margin-bottom: 18px;
  padding: 14px 18px;
}

.toolbar-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.toolbar-stats {
  margin-left: auto;
  font-size: 13px;
  color: var(--text-secondary);
}

.grading-split {
  display: grid;
  grid-template-columns: 36% minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.list-pane {
  min-height: 520px;
}

.select-ops {
  display: flex;
  align-items: center;
  gap: 6px;
}

.batch-progress-card {
  margin-bottom: 16px;
  padding: 14px 18px;
  border-left: 4px solid #d97706;
  background: #fffbeb;
}

.batch-progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;
}

.batch-progress-info,
.batch-progress-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.batch-progress-text {
  font-size: 13.5px;
  color: var(--text-primary);
}

.batch-progress-tip {
  font-size: 12.5px;
  color: #92400e;
}

.sub-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sub-item {
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.sub-item:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.sub-item.is-ungraded {
  border: 1.5px solid #ef4444;
  background: #fff7f7;
  box-shadow: inset 4px 0 0 #dc2626;
}

.sub-item.is-active {
  border-color: var(--navy-800);
  background: #edf3fb;
  box-shadow: inset 4px 0 0 var(--navy-800);
}

.sub-item.is-ungraded.is-active {
  border-color: #dc2626;
  background: #fee2e2;
  box-shadow: inset 4px 0 0 #b91c1c;
}

.sub-item-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.sub-student {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stu-name {
  font-weight: 700;
  font-size: 14px;
  color: var(--text-primary);
}

.stu-no {
  font-size: 12px;
  color: var(--text-muted);
}

.sub-item-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--text-secondary);
  padding-left: 22px;
}

.ai-score-pill {
  font-weight: 600;
  color: #b45309;
  background: #fef3c7;
  padding: 1px 7px;
  border-radius: 4px;
}

.score-pill {
  margin-left: auto;
  font-weight: 700;
  color: var(--navy-800);
}

.detail-pane {
  min-height: 520px;
}

.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border-light);
}

.detail-head-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.detail-stu-title {
  margin: 0 0 4px;
  font-size: 18px;
  color: var(--text-primary);
}

.detail-stu-sub {
  font-size: 12.5px;
  color: var(--text-muted);
}

/* AI Pre-Grading Card */
.ai-draft-card {
  margin-bottom: 18px;
  padding: 16px 18px;
  border-radius: 10px;
  border: 1.5px solid #bfdbfe;
  background: linear-gradient(180deg, #f5f9ff 0%, #ffffff 100%);
}

.ai-draft-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.ai-draft-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ai-draft-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--navy-800);
}

.ai-sub-alert {
  margin-bottom: 12px;
}

.pii-notice-bar {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 12px;
  border-radius: 7px;
  background: #f0fdfa;
  border: 1px solid #ccfbf1;
  font-size: 12.5px;
  color: #115e59;
  margin-bottom: 12px;
}

.ai-score-summary {
  display: grid;
  grid-template-columns: 160px minmax(0, 1fr);
  gap: 14px;
  margin-bottom: 12px;
}

.ai-score-box {
  background: #ffffff;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.ai-score-label {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.ai-score-val {
  font-size: 26px;
  font-weight: 800;
  color: var(--navy-800);
  font-variant-numeric: tabular-nums;
}

.ai-score-max {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-muted);
}

.ai-comment-box {
  background: #ffffff;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px 14px;
}

.ai-comment-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--navy-800);
  margin-bottom: 5px;
}

.ai-comment-text {
  font-size: 13px;
  color: var(--text-primary);
  line-height: 1.65;
  white-space: pre-wrap;
}

.ai-deduction-wrap {
  margin-top: 8px;
}

.ai-deduction-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 6px;
}

.deduct-num {
  font-weight: 700;
  color: #dc2626;
}

.ref-collapse {
  margin-bottom: 16px;
}

.ref-block {
  margin-bottom: 10px;
}

.ref-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 4px;
}

.ref-text {
  font-size: 13px;
  color: var(--text-secondary);
  white-space: pre-wrap;
  line-height: 1.6;
}

.answer-section {
  margin-bottom: 18px;
}

.block-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 8px;
}

.block-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.block-title-row .block-title {
  margin-bottom: 0;
}

.teacher-confirm-note {
  font-size: 12px;
  color: #b45309;
  background: #fffbeb;
  border: 1px solid #fde68a;
  padding: 3px 9px;
  border-radius: 6px;
}

.answer-text-box {
  margin: 0;
  padding: 14px 16px;
  background: #f8fafc;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 300px;
  overflow-y: auto;
}

.attachment-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: var(--navy-50);
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.att-info {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--navy-800);
}

.muted-hint {
  font-size: 13px;
  color: var(--text-muted);
}

.grade-form-box {
  padding-top: 16px;
  border-top: 1px solid var(--border-light);
}

.grade-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 8px;
}

@media (max-width: 960px) {
  .grading-split,
  .ai-score-summary {
    grid-template-columns: 1fr;
  }
}
</style>
