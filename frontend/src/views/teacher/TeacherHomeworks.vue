<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">课程作业布置与评阅</h1>
        <p class="page-subtitle">发布关联章节与知识点的课程作业，支持按班级打包下载 ZIP 与在线评分发布</p>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadData">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreateDialog">
          <el-icon><Plus /></el-icon>
          布置新作业
        </el-button>
      </div>
    </div>

    <div class="surface-card">
      <div v-if="homeworks.length" class="hw-card-list">
        <div
          v-for="hw in homeworks"
          :key="hw.id"
          class="hw-row-card"
          :class="{ 'is-pending-review': pendingReviewCount(hw) > 0 }"
        >
          <div class="hw-row-main">
            <div class="hw-tags-line">
              <el-tag v-if="pendingReviewCount(hw) > 0" size="small" type="danger" effect="dark">
                待评阅 {{ pendingReviewCount(hw) }} 份
              </el-tag>
              <el-tag v-if="hw.chapter_title" size="small" effect="plain">{{ hw.chapter_title }}</el-tag>
              <el-tag v-if="hw.knowledge_point_name" size="small" type="success" effect="light">
                知识点：{{ hw.knowledge_point_name }}
              </el-tag>
              <el-tag v-if="hw.is_overdue" size="small" type="info" effect="dark">已截止</el-tag>
              <el-tag v-else-if="hw.is_urgent" size="small" type="danger" effect="light">24h 内截止</el-tag>
              <el-tag v-else size="small" type="primary" effect="light">进行中</el-tag>
              <el-tag size="small" type="warning" effect="plain">满分 {{ hw.max_score }} 分</el-tag>
            </div>

            <div class="hw-row-title">{{ hw.title }}</div>
            <p class="hw-row-desc">{{ hw.description }}</p>

            <div class="hw-row-meta">
              <span>截止时间：{{ formatDateTime(hw.deadline_at) }}</span>
              <span>已提交：<strong>{{ hw.submitted_count ?? 0 }}</strong> / {{ hw.total_students ?? 0 }} 人</span>
              <span>已发布成绩：<strong>{{ hw.graded_count ?? 0 }}</strong> 份</span>
              <span>附件模式：{{ hw.allow_attachment ? '支持 DOCX/PDF/TXT/MD' : '仅在线文本' }}</span>
            </div>
          </div>

          <div class="hw-row-actions">
            <el-button
              type="primary"
              @click="router.push(`/teacher/courses/${courseId}/homeworks/${hw.id}/grading`)"
            >
              <el-icon><EditPen /></el-icon>
              批改与下载
            </el-button>
            <el-button plain @click="openEditDialog(hw)">编辑</el-button>
            <el-button plain type="danger" @click="handleDelete(hw)">删除</el-button>
          </div>
        </div>
      </div>

      <el-empty v-else description="本课程暂未布置作业，点击右上角「布置新作业」开始">
        <el-button type="primary" @click="openCreateDialog">立即布置作业</el-button>
      </el-empty>
    </div>

    <!-- Create / Edit Homework Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑课程作业' : '布置新作业'"
      width="640px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="作业标题" prop="title">
          <el-input v-model="form.title" placeholder="例如：实验二：B+树索引与执行计划调优" maxlength="200" />
        </el-form-item>

        <div class="two-col">
          <el-form-item label="关联章节（可选）">
            <el-select
              v-model="form.chapter_id"
              placeholder="选择所属章节"
              clearable
              style="width: 100%"
              @change="onChapterChange"
            >
              <el-option
                v-for="ch in flatChapters"
                :key="ch.id"
                :label="ch.label"
                :value="ch.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="关联知识点（可选，用于薄弱诊断）">
            <el-select
              v-model="form.knowledge_point_id"
              placeholder="选择关联知识点"
              clearable
              style="width: 100%"
            >
              <el-option
                v-for="kp in filteredKnowledgePoints"
                :key="kp.id"
                :label="kp.name"
                :value="kp.id"
              />
            </el-select>
          </el-form-item>
        </div>

        <div class="three-col">
          <el-form-item label="截止提交时间" prop="deadline_at">
            <el-date-picker
              v-model="form.deadline_at"
              type="datetime"
              value-format="YYYY-MM-DDTHH:mm:ss"
              placeholder="选择截止时间"
              style="width: 100%"
            />
          </el-form-item>

          <el-form-item label="作业满分" prop="max_score">
            <el-input-number v-model="form.max_score" :min="1" :max="1000" :step="5" style="width: 100%" />
          </el-form-item>

          <el-form-item label="允许上传附件">
            <el-switch
              v-model="form.allow_attachment"
              active-text="开启"
              inactive-text="关闭"
            />
          </el-form-item>
        </div>

        <el-form-item label="作业题目与要求" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="4"
            placeholder="清晰描述作业目标、提交格式与注意事项"
          />
        </el-form-item>

        <el-form-item label="参考答案（仅教师可见，同时供 V3.0 智能评阅参考）">
          <el-input
            v-model="form.reference_answer"
            type="textarea"
            :rows="3"
            placeholder="填写核心参考答案或得分要点"
          />
        </el-form-item>

        <el-form-item label="评分标准（Rubric）">
          <el-input
            v-model="form.grading_rubric"
            type="textarea"
            :rows="2"
            placeholder="例如：算法正确性 50 分；边界测试 30 分；代码规范与注释 20 分"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">
          {{ editingId ? '保存修改' : '确认发布' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { listCourseChaptersApi } from '@/api/course'
import {
  createHomeworkApi,
  deleteHomeworkApi,
  getCourseHomeworksApi,
  updateHomeworkApi
} from '@/api/homework'
import type { ChapterNode, HomeworkItem, KnowledgePoint } from '@/types'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const homeworks = ref<HomeworkItem[]>([])
const chaptersTree = ref<ChapterNode[]>([])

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

const allKnowledgePoints = computed(() =>
  flatChapters.value.flatMap((c) => c.kps)
)

const filteredKnowledgePoints = computed(() => {
  if (!form.chapter_id) return allKnowledgePoints.value
  const ch = flatChapters.value.find((c) => c.id === form.chapter_id)
  return ch?.kps?.length ? ch.kps : allKnowledgePoints.value
})

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()

const form = reactive({
  title: '',
  chapter_id: null as number | null,
  knowledge_point_id: null as number | null,
  deadline_at: '',
  max_score: 100,
  allow_attachment: true,
  description: '',
  reference_answer: '',
  grading_rubric: ''
})

const rules: FormRules = {
  title: [{ required: true, message: '请输入作业标题', trigger: 'blur' }],
  deadline_at: [{ required: true, message: '请选择截止提交时间', trigger: 'change' }],
  max_score: [{ required: true, message: '请设置满分分值', trigger: 'change' }],
  description: [{ required: true, message: '请填写作业题目与要求', trigger: 'blur' }]
}

function pendingReviewCount(hw: HomeworkItem) {
  return Math.max(0, (hw.submitted_count ?? 0) - (hw.graded_count ?? 0))
}

function defaultDeadlineIso() {
  const d = new Date(Date.now() + 7 * 24 * 3600 * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T23:59:00`
}

async function loadData() {
  if (!courseId.value) return
  loading.value = true
  try {
    const [hwRes, chRes] = await Promise.all([
      getCourseHomeworksApi(courseId.value),
      listCourseChaptersApi(courseId.value)
    ])
    homeworks.value = hwRes.items || []
    chaptersTree.value = chRes || []
  } catch {
    // handled
  } finally {
    loading.value = false
  }
}

function openCreateDialog() {
  editingId.value = null
  form.title = ''
  form.chapter_id = null
  form.knowledge_point_id = null
  form.deadline_at = defaultDeadlineIso()
  form.max_score = 100
  form.allow_attachment = true
  form.description = ''
  form.reference_answer = ''
  form.grading_rubric = ''
  dialogVisible.value = true
}

function openEditDialog(hw: HomeworkItem) {
  editingId.value = hw.id
  form.title = hw.title
  form.chapter_id = hw.chapter_id ?? null
  form.knowledge_point_id = hw.knowledge_point_id ?? null
  form.deadline_at = hw.deadline_at.slice(0, 19)
  form.max_score = hw.max_score
  form.allow_attachment = hw.allow_attachment
  form.description = hw.description
  form.reference_answer = hw.reference_answer || ''
  form.grading_rubric = hw.grading_rubric || ''
  dialogVisible.value = true
}

function onChapterChange() {
  if (form.knowledge_point_id) {
    const exists = filteredKnowledgePoints.value.some((k) => k.id === form.knowledge_point_id)
    if (!exists) form.knowledge_point_id = null
  }
}

async function submitForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const payload = {
      title: form.title.trim(),
      chapter_id: form.chapter_id,
      knowledge_point_id: form.knowledge_point_id,
      deadline_at: form.deadline_at,
      max_score: form.max_score,
      allow_attachment: form.allow_attachment,
      description: form.description.trim(),
      reference_answer: form.reference_answer.trim() || null,
      grading_rubric: form.grading_rubric.trim() || null
    }
    if (editingId.value) {
      await updateHomeworkApi(editingId.value, payload)
      ElMessage.success('作业信息已更新')
    } else {
      await createHomeworkApi(courseId.value, payload)
      ElMessage.success('新作业已发布')
    }
    dialogVisible.value = false
    await loadData()
  } finally {
    submitting.value = false
  }
}

async function handleDelete(hw: HomeworkItem) {
  try {
    await ElMessageBox.confirm(
      `确定要删除作业「${hw.title}」吗？该操作将同时移除关联的学生提交记录。`,
      '确认删除作业',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    )
    await deleteHomeworkApi(hw.id)
    ElMessage.success('作业已删除')
    await loadData()
  } catch {
    // cancelled
  }
}

watch(courseId, loadData)
onMounted(loadData)
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.hw-card-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hw-row-card {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 18px;
  padding: 18px 20px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: #ffffff;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.hw-row-card:hover {
  border-color: var(--navy-600);
  box-shadow: 0 4px 12px rgba(27, 54, 93, 0.06);
}

.hw-row-card.is-pending-review {
  border: 1.5px solid #ef4444;
  background: #fff8f8;
  box-shadow: inset 4px 0 0 #dc2626;
}

.hw-row-main {
  flex: 1;
  min-width: 0;
}

.hw-tags-line {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.hw-row-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.hw-row-desc {
  margin: 0 0 10px;
  font-size: 13.5px;
  color: var(--text-secondary);
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.hw-row-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.hw-row-meta strong {
  color: var(--navy-800);
}

.hw-row-actions {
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

.three-col {
  display: grid;
  grid-template-columns: 1.4fr 1fr 0.9fr;
  gap: 14px;
}

@media (max-width: 820px) {
  .hw-row-card {
    flex-direction: column;
  }
  .two-col,
  .three-col {
    grid-template-columns: 1fr;
  }
}
</style>
