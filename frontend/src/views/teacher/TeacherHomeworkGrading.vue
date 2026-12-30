<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <div class="back-link" @click="router.push(`/teacher/courses/${courseId}/homeworks`)">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回作业列表</span>
        </div>
        <h1 class="page-title">{{ homework?.title || '作业批改工作台' }}</h1>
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
          style="width: 160px"
          @change="loadSubmissions"
        >
          <el-option label="已提交待批" value="submitted" />
          <el-option label="评阅草稿" value="ai_draft" />
          <el-option label="已发布成绩" value="published" />
        </el-select>

        <el-input
          v-model="filterKeyword"
          placeholder="搜索学号或姓名"
          clearable
          style="width: 220px"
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

    <!-- Left 36% / Right 64% Grading Split -->
    <div class="grading-split">
      <!-- Left: Submission List -->
      <section class="surface-card list-pane">
        <div class="section-header">
          <h2 class="section-title">学生提交名单</h2>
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
              <span v-if="sub.final_score !== null && sub.final_score !== undefined" class="score-pill">
                {{ sub.final_score }} 分
              </span>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无符合条件的学生提交记录" :image-size="76" />
      </section>

      <!-- Right: Answer Viewer + Grading Form -->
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
            <el-tag :type="statusTagType(selectedSub.status)" effect="dark">
              {{ statusLabel(selectedSub.status) }}
            </el-tag>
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

          <!-- Grading Form -->
          <div class="grade-form-box">
            <div class="block-title">教师评分与评语</div>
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
                  placeholder="输入针对本次作业的扣分说明、优点肯定或改进建议..."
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
import {
  downloadSubmissionAttachmentApi,
  exportHomeworkSubmissionsZipApi,
  getHomeworkSubmissionsApi,
  gradeSubmissionApi
} from '@/api/homework'
import { useCourseContextStore } from '@/stores/courseContext'
import type { HomeworkItem, TeacherSubmissionItem } from '@/types'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const courseContext = useCourseContextStore()
const courseId = computed(() => Number(route.params.courseId))
const homeworkId = computed(() => Number(route.params.homeworkId))

const loading = ref(false)
const exportingZip = ref(false)
const savingGrade = ref(false)

const homework = ref<HomeworkItem | null>(null)
const classes = ref<Array<{ id: number; name: string }>>([])
const submissions = ref<TeacherSubmissionItem[]>([])
const selectedSub = ref<TeacherSubmissionItem | null>(null)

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
    ai_draft: '草稿待发布',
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

function selectSubmission(sub: TeacherSubmissionItem) {
  selectedSub.value = sub
  gradeForm.final_score = sub.final_score ?? (homework.value?.max_score ? Math.round(homework.value.max_score * 0.85) : 85)
  gradeForm.teacher_comment = sub.teacher_comment || ''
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

async function submitGrade(action: 'publish' | 'save_draft') {
  if (!selectedSub.value) return
  savingGrade.value = true
  try {
    const updated = await gradeSubmissionApi(selectedSub.value.id, {
      final_score: gradeForm.final_score,
      teacher_comment: gradeForm.teacher_comment,
      action
    })
    ElMessage.success(action === 'publish' ? '成绩已发布至学生端' : '评分草稿已保存')
    const idx = submissions.value.findIndex((s) => s.id === updated.id)
    if (idx >= 0) submissions.value[idx] = updated
    selectSubmission(updated)
    if (action === 'publish') {
      await Promise.all([
        loadSubmissions(),
        courseContext.loadCourse(courseId.value, true)
      ])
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
  align-items: baseline;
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
  gap: 10px;
  font-size: 12px;
  color: var(--text-secondary);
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
  padding-bottom: 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border-light);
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
  .grading-split {
    grid-template-columns: 1fr;
  }
}
</style>
