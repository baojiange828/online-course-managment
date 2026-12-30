<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <div class="back-link" @click="router.push(`/student/courses/${courseId}/homeworks`)">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回课程作业列表</span>
        </div>
        <h1 class="page-title">{{ homework?.title || '作业详情与提交' }}</h1>
      </div>
    </div>

    <template v-if="homework">
      <!-- Urgent / Overdue Countdown Banner -->
      <div
        class="deadline-banner"
        :class="{ 'is-danger': homework.is_overdue || homework.is_urgent }"
      >
        <div class="banner-left">
          <el-icon :size="18"><AlarmClock /></el-icon>
          <span>截止提交时间：<strong>{{ formatDateTime(homework.deadline_at) }}</strong></span>
          <span class="banner-sep">|</span>
          <span>满分：<strong>{{ homework.max_score }}</strong> 分</span>
          <template v-if="homework.knowledge_point_name">
            <span class="banner-sep">|</span>
            <span>关联知识点：<strong>{{ homework.knowledge_point_name }}</strong></span>
          </template>
        </div>
        <div class="banner-countdown">
          {{ formatRemainingTime(homework.remaining_seconds, homework.is_overdue) }}
        </div>
      </div>

      <!-- Published Grade Card -->
      <section v-if="mySub?.status === 'published'" class="surface-card grade-result-card">
        <div class="grade-result-head">
          <div>
            <div class="grade-badge">成绩已发布</div>
            <h2 class="grade-title">本次作业最终得分与教师反馈</h2>
          </div>
          <div class="grade-score-big">
            {{ mySub.final_score }}
            <span class="grade-score-max">/ {{ homework.max_score }}</span>
          </div>
        </div>
        <div class="grade-comment-box">
          <div class="comment-label">教师评语：</div>
          <div class="comment-body">{{ mySub.teacher_comment || '教师未填写文字评语。' }}</div>
        </div>
      </section>

      <!-- Homework Prompt -->
      <section class="surface-card prompt-card">
        <h2 class="section-title">作业要求</h2>
        <div class="prompt-body">{{ homework.description }}</div>
        <div v-if="homework.grading_rubric" class="rubric-box">
          <div class="rubric-title">评分标准参考</div>
          <div class="rubric-body">{{ homework.grading_rubric }}</div>
        </div>
      </section>

      <!-- Dual-mode Submission Card -->
      <section class="surface-card submit-card">
        <div class="section-header">
          <h2 class="section-title">
            {{ mySub ? `我的作答（已提交 ${mySub.submit_count} 次）` : '提交作业（双模式作答）' }}
          </h2>
          <el-tag v-if="mySub" :type="mySub.status === 'published' ? 'success' : 'primary'" effect="light">
            {{ statusLabel(mySub.status) }}
          </el-tag>
        </div>

        <el-alert
          v-if="homework.is_overdue"
          type="error"
          :closable="false"
          show-icon
          title="该作业已过截止时间，系统已锁定提交与重交功能。"
          style="margin-bottom: 16px"
        />
        <el-alert
          v-else-if="mySub?.status === 'published'"
          type="success"
          :closable="false"
          show-icon
          title="教师已发布本次作业最终成绩，作答内容已归档锁定。"
          style="margin-bottom: 16px"
        />

        <el-form label-position="top">
          <el-form-item label="在线文本 / 代码作答">
            <el-input
              v-model="contentText"
              type="textarea"
              :rows="8"
              :disabled="!canSubmit"
              placeholder="在此输入解题步骤、分析论述或程序代码..."
            />
          </el-form-item>

          <el-form-item v-if="homework.allow_attachment" label="文档附件上传（支持 DOCX / PDF / TXT / MD，上限 20MB）">
            <div class="upload-area">
              <div v-if="mySub?.has_attachment && !selectedFile" class="existing-file-row">
                <div class="file-name-wrap">
                  <el-icon><Document /></el-icon>
                  <span>当前已交附件：<strong>{{ mySub.attachment_name }}</strong></span>
                </div>
                <el-button size="small" plain @click="handleDownloadMyAttachment">下载查看</el-button>
              </div>

              <div v-if="canSubmit" class="file-picker-row">
                <input
                  ref="fileInputRef"
                  type="file"
                  accept=".docx,.pdf,.txt,.md"
                  class="hidden-file-input"
                  @change="onFileChange"
                />
                <el-button plain @click="fileInputRef?.click()">
                  <el-icon><UploadFilled /></el-icon>
                  {{ selectedFile ? '更换待上传附件' : mySub?.has_attachment ? '上传新附件覆盖原文件' : '选择文档附件' }}
                </el-button>
                <span v-if="selectedFile" class="picked-file-tag">
                  已选：{{ selectedFile.name }}（{{ formatFileSize(selectedFile.size) }}）
                  <el-button link type="danger" size="small" @click="clearFile">移除</el-button>
                </span>
              </div>
            </div>
          </el-form-item>
        </el-form>

        <div class="submit-footer" v-if="canSubmit">
          <span class="submit-tip">
            截止时间前可随时重交覆盖原提交，系统将自动累计提交次数并更新最后提交时间。
          </span>
          <el-button type="primary" size="large" :loading="submitting" @click="handleSubmit">
            {{ mySub ? '确认重交覆盖' : '确认提交作业' }}
          </el-button>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  downloadSubmissionAttachmentApi,
  getHomeworkDetailApi,
  submitHomeworkApi
} from '@/api/homework'
import { useCourseContextStore } from '@/stores/courseContext'
import type { HomeworkItem } from '@/types'
import { formatDateTime, formatFileSize, formatRemainingTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const courseContext = useCourseContextStore()
const courseId = computed(() => Number(route.params.courseId))
const homeworkId = computed(() => Number(route.params.homeworkId))

const loading = ref(false)
const submitting = ref(false)
const homework = ref<HomeworkItem | null>(null)
const contentText = ref('')
const selectedFile = ref<File | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
let timer: number | null = null

const mySub = computed(() => homework.value?.my_submission || null)
const canSubmit = computed(() => {
  if (!homework.value) return false
  if (homework.value.is_overdue) return false
  if (mySub.value?.status === 'published') return false
  return true
})

function statusLabel(s: string) {
  const map: Record<string, string> = {
    submitted: '已提交待批改',
    ai_grading: '评阅处理中',
    ai_draft: '教师复核中',
    published: '成绩已发布'
  }
  return map[s] || s
}

async function loadDetail() {
  if (!homeworkId.value) return
  loading.value = true
  try {
    const res = await getHomeworkDetailApi(homeworkId.value)
    homework.value = res
    contentText.value = res.my_submission?.content_text || ''
    selectedFile.value = null
  } catch {
    // handled
  } finally {
    loading.value = false
  }
}

function onFileChange(evt: Event) {
  const input = evt.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
  if (!['.docx', '.pdf', '.txt', '.md'].includes(ext)) {
    ElMessage.error('作业附件仅支持 DOCX、PDF、TXT、MD 格式')
    input.value = ''
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.error('附件大小不能超过 20MB')
    input.value = ''
    return
  }
  selectedFile.value = file
}

function clearFile() {
  selectedFile.value = null
  if (fileInputRef.value) fileInputRef.value.value = ''
}

async function handleSubmit() {
  if (!homework.value) return
  const hasText = Boolean(contentText.value.trim())
  const hasAttachment = Boolean(selectedFile.value || mySub.value?.has_attachment)
  if (!hasText && !hasAttachment) {
    ElMessage.warning('请填写在线作答内容或上传作业附件')
    return
  }
  const fd = new FormData()
  if (contentText.value.trim()) {
    fd.append('content_text', contentText.value.trim())
  }
  if (selectedFile.value) {
    fd.append('file', selectedFile.value)
  }
  submitting.value = true
  try {
    await submitHomeworkApi(homework.value.id, fd)
    ElMessage.success(mySub.value ? '作业重交覆盖成功' : '作业提交成功')
    await Promise.all([
      loadDetail(),
      courseContext.loadCourse(courseId.value, true)
    ])
  } finally {
    submitting.value = false
  }
}

async function handleDownloadMyAttachment() {
  if (!mySub.value) return
  await downloadSubmissionAttachmentApi(mySub.value.id, mySub.value.attachment_name || undefined)
}

watch(homeworkId, loadDetail)

onMounted(() => {
  loadDetail()
  timer = window.setInterval(() => {
    if (!homework.value || homework.value.is_overdue) return
    if (homework.value.remaining_seconds > 0) {
      homework.value.remaining_seconds = Math.max(0, homework.value.remaining_seconds - 1)
      if (homework.value.remaining_seconds === 0) homework.value.is_overdue = true
      else if (homework.value.remaining_seconds <= 86400) homework.value.is_urgent = true
    }
  }, 1000)
})

onBeforeUnmount(() => {
  if (timer !== null) window.clearInterval(timer)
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
  margin-bottom: 6px;
}

.back-link:hover {
  text-decoration: underline;
}

.deadline-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 20px;
  border-radius: var(--radius-md);
  background: #edf4fc;
  border: 1px solid #bfdbfe;
  color: var(--navy-800);
  margin-bottom: 18px;
}

.deadline-banner.is-danger {
  background: #fef2f2;
  border-color: #fca5a5;
  color: #b91c1c;
}

.banner-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 13.5px;
}

.banner-sep {
  opacity: 0.45;
}

.banner-countdown {
  font-size: 15px;
  font-weight: 700;
}

.grade-result-card {
  margin-bottom: 18px;
  border-left: 4px solid #16a34a;
  background: linear-gradient(135deg, #f0fdf4 0%, #ffffff 70%);
}

.grade-result-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.grade-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  color: #15803d;
  background: #dcfce7;
  padding: 2px 8px;
  border-radius: 999px;
  margin-bottom: 4px;
}

.grade-title {
  margin: 0;
  font-size: 16px;
  color: var(--text-primary);
}

.grade-score-big {
  font-size: 32px;
  font-weight: 800;
  color: #15803d;
}

.grade-score-max {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-muted);
}

.grade-comment-box {
  background: #ffffff;
  border: 1px solid #dcfce7;
  border-radius: 8px;
  padding: 12px 14px;
}

.comment-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.comment-body {
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.6;
  white-space: pre-wrap;
}

.prompt-card {
  margin-bottom: 18px;
}

.prompt-body {
  margin-top: 10px;
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.75;
  white-space: pre-wrap;
}

.rubric-box {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--navy-50);
}

.rubric-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 4px;
}

.rubric-body {
  font-size: 13px;
  color: var(--text-secondary);
  white-space: pre-wrap;
  line-height: 1.6;
}

.upload-area {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.existing-file-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: var(--navy-50);
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.file-name-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  color: var(--navy-800);
}

.file-picker-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.hidden-file-input {
  display: none;
}

.picked-file-tag {
  font-size: 13px;
  color: var(--navy-800);
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  padding: 4px 10px;
  border-radius: 6px;
}

.submit-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border-light);
}

.submit-tip {
  font-size: 12.5px;
  color: var(--text-muted);
}
</style>
