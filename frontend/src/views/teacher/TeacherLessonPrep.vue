<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">AI 智能备课工作台</h1>
        <p class="page-subtitle">
          输入课程主题与教学目标，基于 DeepSeek 流式生成教学大纲与周次知识点树，审阅微调后一键事务导入课程
        </p>
      </div>
      <div class="header-actions">
        <el-tag v-if="hasSavedDraft" size="default" type="info" effect="plain">
          已自动暂存本课备课内容
        </el-tag>
        <el-button
          v-if="hasSavedDraft && !streaming"
          plain
          type="danger"
          @click="handleClearDraft"
        >
          清空暂存
        </el-button>
        <el-button
          plain
          @click="router.push(`/teacher/courses/${courseId}/resources`)"
        >
          <el-icon><FolderOpened /></el-icon>
          查看课程章节与资源
        </el-button>
      </div>
    </div>

    <!-- Top Row: Input Form + Live Markdown Stream Preview -->
    <div class="prep-top-grid">
      <!-- Left: Lesson Prep Parameters Form -->
      <section class="surface-card form-card">
        <div class="section-header">
          <h2 class="section-title">备课参数设定</h2>
          <el-tag size="small" effect="plain" type="primary">DeepSeek SSE 流式生成</el-tag>
        </div>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          :disabled="streaming"
        >
          <el-form-item label="课程主题" prop="topic">
            <el-input
              v-model.trim="form.topic"
              placeholder="例如：数据结构与算法核心课程设计"
              maxlength="120"
              show-word-limit
            />
          </el-form-item>

          <el-form-item label="教学目标与受众要求" prop="objectives">
            <el-input
              v-model="form.objectives"
              type="textarea"
              :rows="4"
              placeholder="例如：面向计算机专业大二学生，掌握线性表、树、图及经典排序查找算法的实现与复杂度分析，结合工程实践提升编码能力。"
            />
          </el-form-item>

          <div class="grid-2">
            <el-form-item label="总学时" prop="total_hours">
              <el-input-number
                v-model="form.total_hours"
                :min="4"
                :max="200"
                :step="2"
                style="width: 100%"
              />
            </el-form-item>

            <el-form-item label="授课周数" prop="total_weeks">
              <el-input-number
                v-model="form.total_weeks"
                :min="1"
                :max="24"
                :step="1"
                style="width: 100%"
              />
            </el-form-item>
          </div>

          <el-form-item label="补充要求（可选）">
            <el-input
              v-model="form.extra_requirements"
              type="textarea"
              :rows="2"
              placeholder="例如：加强实验与课程项目设计环节、按周分配核心知识点难度梯度等"
            />
          </el-form-item>
        </el-form>

        <div class="form-actions">
          <el-button
            v-if="!streaming"
            type="primary"
            size="large"
            style="flex: 1"
            @click="startGenerate"
          >
            <el-icon><MagicStick /></el-icon>
            {{ streamMarkdown ? '重新生成教学方案' : '开始 AI 智能备课生成' }}
          </el-button>
          <el-button
            v-else
            type="danger"
            plain
            size="large"
            style="flex: 1"
            @click="stopGenerate"
          >
            <el-icon><VideoPause /></el-icon>
            停止流式生成
          </el-button>
        </div>

        <el-alert
          v-if="streamError"
          type="error"
          show-icon
          :closable="true"
          style="margin-top: 14px"
          :title="streamError"
          @close="streamError = ''"
        />
      </section>

      <!-- Right: Streaming Markdown Preview -->
      <section class="surface-card preview-card">
        <div class="section-header">
          <div class="preview-title-wrap">
            <h2 class="section-title">实时教学大纲与周进度预览</h2>
            <el-tag v-if="streaming" type="primary" size="small" effect="dark" class="pulse-tag">
              AI 流式生成中...
            </el-tag>
            <el-tag v-else-if="streamCompleted" type="success" size="small" effect="light">
              生成完成
            </el-tag>
          </div>
          <div class="preview-tools">
            <el-radio-group v-model="previewMode" size="small">
              <el-radio-button value="rendered">渲染预览</el-radio-button>
              <el-radio-button value="raw">Markdown 源码</el-radio-button>
            </el-radio-group>
            <el-button
              v-if="streamMarkdown"
              size="small"
              plain
              @click="handleExportMd"
            >
              <el-icon><Download /></el-icon>
              导出 .md
            </el-button>
          </div>
        </div>

        <div ref="previewScrollRef" class="stream-preview-stage">
          <template v-if="streamMarkdown">
            <div
              v-if="previewMode === 'rendered'"
              class="md-body"
              v-html="renderedStreamHtml"
            />
            <pre v-else class="raw-md-box">{{ streamMarkdown }}</pre>
            <span v-if="streaming" class="stream-cursor" />
          </template>
          <div v-else class="stream-empty">
            <el-icon :size="40" color="#9cb0c9"><MagicStick /></el-icon>
            <p class="stream-empty-title">准备就绪，等待生成教学大纲</p>
            <p class="stream-empty-sub">
              在左侧填写课程主题、教学目标、总学时和授课周数后点击生成，AI 将流式输出大纲并在结束后自动填充下方可编辑的章节与知识点结构。
            </p>
          </div>
        </div>
      </section>
    </div>

    <!-- Bottom: Editable Structured Outline & Chapter/Knowledge-Point Import Workbench -->
    <section v-if="showStructuredEditor" class="surface-card structured-card">
      <div class="section-header">
        <div>
          <h2 class="section-title">结构化大纲与章节知识点审阅微调</h2>
          <p class="structured-sub">
            共 <strong>{{ editableData.chapters.length }}</strong> 个章节、
            <strong>{{ totalEditableKps }}</strong> 个知识点；可直接增删改后一键事务导入至当前课程
          </p>
        </div>
        <div class="structured-head-ops">
          <el-button plain size="small" @click="addChapter">
            <el-icon><Plus /></el-icon>
            新增章节
          </el-button>
        </div>
      </div>

      <!-- Editable Syllabus Markdown -->
      <div class="syllabus-editor-box">
        <div class="sub-block-head">
          <span class="sub-block-label">课程教学大纲正文（将写入课程教学大纲字段）</span>
          <el-button
            link
            type="primary"
            size="small"
            @click="syllabusPreviewOpen = !syllabusPreviewOpen"
          >
            {{ syllabusPreviewOpen ? '隐藏预览' : '展开渲染预览' }}
          </el-button>
        </div>
        <div class="syllabus-grid" :class="{ 'has-preview': syllabusPreviewOpen }">
          <el-input
            v-model="editableData.syllabus_md"
            type="textarea"
            :rows="6"
            placeholder="请输入或微调课程教学大纲 Markdown 内容..."
          />
          <div
            v-if="syllabusPreviewOpen"
            class="syllabus-md-preview md-body"
            v-html="renderMarkdown(editableData.syllabus_md)"
          />
        </div>
      </div>

      <!-- Editable Chapter & Knowledge Points List -->
      <div class="chapters-edit-list">
        <div
          v-for="(ch, cIdx) in editableData.chapters"
          :key="cIdx"
          class="chapter-edit-card"
        >
          <div class="chapter-edit-head">
            <span class="chapter-index-badge">第 {{ cIdx + 1 }} 章</span>
            <el-input
              v-model.trim="ch.title"
              placeholder="章节标题"
              style="flex: 1; min-width: 200px"
            />
            <div class="week-input-wrap">
              <span>第</span>
              <el-input-number
                v-model="ch.week_no"
                :min="1"
                :max="24"
                size="small"
                controls-position="right"
                style="width: 82px"
              />
              <span>周</span>
            </div>
            <el-button link type="danger" size="small" @click="removeChapter(cIdx)">
              <el-icon><Delete /></el-icon>
              删除章节
            </el-button>
          </div>

          <el-input
            v-model="ch.summary"
            type="textarea"
            :rows="2"
            placeholder="章节教学要点与摘要（可选）"
            class="chapter-summary-input"
          />

          <div class="kp-edit-section">
            <div class="kp-edit-head">
              <span class="kp-edit-label">本章节知识点（{{ ch.knowledge_points.length }}）</span>
              <el-button link type="primary" size="small" @click="addKnowledgePoint(cIdx)">
                <el-icon><Plus /></el-icon>
                添加知识点
              </el-button>
            </div>

            <div v-if="ch.knowledge_points.length" class="kp-edit-rows">
              <div
                v-for="(kp, kIdx) in ch.knowledge_points"
                :key="kIdx"
                class="kp-edit-row"
              >
                <el-input
                  v-model.trim="kp.name"
                  placeholder="知识点名称"
                  size="small"
                  style="width: 220px"
                />
                <el-select v-model="kp.difficulty" size="small" style="width: 110px">
                  <el-option label="基础" value="easy" />
                  <el-option label="中等" value="medium" />
                  <el-option label="进阶" value="hard" />
                </el-select>
                <el-input
                  v-model="kp.description"
                  placeholder="知识点说明或考核要求（可选）"
                  size="small"
                  style="flex: 1; min-width: 180px"
                />
                <el-button link type="danger" size="small" @click="removeKnowledgePoint(cIdx, kIdx)">
                  删除
                </el-button>
              </div>
            </div>
            <div v-else class="kp-empty-hint">暂无知识点，可点击右侧「添加知识点」</div>
          </div>
        </div>
      </div>

      <!-- Import Mode & Commit Bar -->
      <div class="import-commit-bar">
        <div class="import-mode-group">
          <span class="import-mode-label">导入模式：</span>
          <el-radio-group v-model="importMode">
            <el-radio value="append">
              <strong>追加导入</strong>（保留现有章节，追加新章节与知识点）
            </el-radio>
            <el-radio value="replace">
              <strong>覆盖导入</strong>（清空当前课程现有章节与知识点后全新写入）
            </el-radio>
          </el-radio-group>
        </div>

        <el-button
          type="primary"
          size="large"
          :loading="importing"
          :disabled="editableData.chapters.length === 0"
          @click="handleImport"
        >
          <el-icon><Check /></el-icon>
          一键导入至当前课程
        </el-button>
      </div>

      <el-alert
        v-if="lastImportResult"
        type="success"
        show-icon
        :closable="false"
        style="margin-top: 14px"
      >
        <template #title>
          导入成功！已{{ lastImportResult.mode === 'replace' ? '覆盖' : '追加' }}写入
          <strong>{{ lastImportResult.imported_chapters }}</strong> 个章节与
          <strong>{{ lastImportResult.imported_knowledge_points }}</strong> 个知识点，并同步更新课程教学大纲。
          <el-button
            link
            type="primary"
            style="margin-left: 8px"
            @click="router.push(`/teacher/courses/${courseId}/resources`)"
          >
            立即前往「章节与资源管理」查看 →
          </el-button>
        </template>
      </el-alert>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { importLessonPrepApi, streamLessonPrepGenerate } from '@/api/ai'
import { useAuthStore } from '@/stores/auth'
import { useCourseContextStore } from '@/stores/courseContext'
import type {
  DifficultyLevel,
  LessonPrepChapterDraft,
  LessonPrepImportResponse,
  LessonPrepStructuredData
} from '@/types'
import { downloadMarkdownFile, renderMarkdown } from '@/utils/markdown'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const courseContext = useCourseContextStore()
const courseId = computed(() => Number(route.params.courseId))

const formRef = ref<FormInstance>()
const form = reactive({
  topic: '',
  objectives: '',
  total_hours: 48,
  total_weeks: 16,
  extra_requirements: ''
})

const rules: FormRules = {
  topic: [{ required: true, message: '请输入课程主题', trigger: 'blur' }],
  objectives: [{ required: true, message: '请输入教学目标与要求', trigger: 'blur' }],
  total_hours: [{ required: true, message: '请填写总学时', trigger: 'change' }],
  total_weeks: [{ required: true, message: '请填写授课周数', trigger: 'change' }]
}

const streaming = ref(false)
const streamCompleted = ref(false)
const streamMarkdown = ref('')
const streamError = ref('')
const previewMode = ref<'rendered' | 'raw'>('rendered')
const previewScrollRef = ref<HTMLElement | null>(null)
let abortController: AbortController | null = null

const renderedStreamHtml = computed(() => renderMarkdown(streamMarkdown.value))

const showStructuredEditor = ref(false)
const syllabusPreviewOpen = ref(false)
const importMode = ref<'append' | 'replace'>('append')
const importing = ref(false)
const lastImportResult = ref<LessonPrepImportResponse | null>(null)

const editableData = reactive<LessonPrepStructuredData>({
  syllabus_md: '',
  chapters: []
})

const totalEditableKps = computed(() =>
  editableData.chapters.reduce((sum, ch) => sum + (ch.knowledge_points?.length || 0), 0)
)

const hasSavedDraft = computed(
  () =>
    Boolean(streamMarkdown.value.trim()) ||
    showStructuredEditor.value ||
    editableData.chapters.length > 0
)

const restoringDraft = ref(false)

function getDraftStorageKey(cid = courseId.value) {
  const uid = authStore.user?.id ?? 'anon'
  return `ocms_lesson_prep_draft_${uid}_${cid}`
}

function saveDraftToSession(cid = courseId.value) {
  if (!cid || restoringDraft.value) return
  try {
    const payload = {
      form: {
        topic: form.topic,
        objectives: form.objectives,
        total_hours: form.total_hours,
        total_weeks: form.total_weeks,
        extra_requirements: form.extra_requirements
      },
      streamMarkdown: streamMarkdown.value,
      streamCompleted: streamCompleted.value,
      previewMode: previewMode.value,
      showStructuredEditor: showStructuredEditor.value,
      importMode: importMode.value,
      lastImportResult: lastImportResult.value,
      editableData: {
        syllabus_md: editableData.syllabus_md,
        chapters: editableData.chapters
      }
    }
    sessionStorage.setItem(getDraftStorageKey(cid), JSON.stringify(payload))
  } catch {
    // ignore storage quota errors
  }
}

function resetLocalState() {
  form.topic = ''
  form.objectives = ''
  form.total_hours = 48
  form.total_weeks = 16
  form.extra_requirements = ''
  streamMarkdown.value = ''
  streamCompleted.value = false
  streamError.value = ''
  previewMode.value = 'rendered'
  showStructuredEditor.value = false
  importMode.value = 'append'
  lastImportResult.value = null
  editableData.syllabus_md = ''
  editableData.chapters = []
}

function restoreDraftFromSession(cid = courseId.value): boolean {
  if (!cid) return false
  restoringDraft.value = true
  try {
    const raw = sessionStorage.getItem(getDraftStorageKey(cid))
    if (!raw) {
      resetLocalState()
      return false
    }
    const parsed = JSON.parse(raw) as Record<string, any>
    if (parsed.form) {
      form.topic = parsed.form.topic ?? ''
      form.objectives = parsed.form.objectives ?? ''
      form.total_hours = Number(parsed.form.total_hours) || 48
      form.total_weeks = Number(parsed.form.total_weeks) || 16
      form.extra_requirements = parsed.form.extra_requirements ?? ''
    }
    streamMarkdown.value = typeof parsed.streamMarkdown === 'string' ? parsed.streamMarkdown : ''
    streamCompleted.value = Boolean(parsed.streamCompleted)
    previewMode.value = parsed.previewMode === 'raw' ? 'raw' : 'rendered'
    showStructuredEditor.value = Boolean(parsed.showStructuredEditor)
    importMode.value = parsed.importMode === 'replace' ? 'replace' : 'append'
    lastImportResult.value = parsed.lastImportResult ?? null
    if (parsed.editableData) {
      editableData.syllabus_md = typeof parsed.editableData.syllabus_md === 'string' ? parsed.editableData.syllabus_md : ''
      editableData.chapters = Array.isArray(parsed.editableData.chapters) ? parsed.editableData.chapters : []
    } else {
      editableData.syllabus_md = ''
      editableData.chapters = []
    }
    streamError.value = ''
    return true
  } catch {
    resetLocalState()
    return false
  } finally {
    nextTick(() => {
      restoringDraft.value = false
    })
  }
}

async function handleClearDraft() {
  try {
    await ElMessageBox.confirm('确定清空当前课程暂存的智能备课内容吗？', '清空暂存', {
      confirmButtonText: '确认清空',
      cancelButtonText: '取消',
      type: 'warning'
    })
    sessionStorage.removeItem(getDraftStorageKey())
    resetLocalState()
    prefillFromCourse()
    ElMessage.success('已清空本课智能备课暂存内容')
  } catch {
    // cancelled
  }
}

function prefillFromCourse() {
  const cur = courseContext.currentCourse
  if (!cur) return
  if (!form.topic) form.topic = cur.title || ''
  if (!form.objectives && cur.description) form.objectives = cur.description
  if (cur.total_hours && cur.total_hours >= 4 && !hasSavedDraft.value) form.total_hours = cur.total_hours
}

watch(
  () => courseContext.currentCourse,
  () => prefillFromCourse(),
  { immediate: true }
)

watch(
  courseId,
  (newCid, oldCid) => {
    if (oldCid && oldCid !== newCid) {
      saveDraftToSession(oldCid)
    }
    const restored = restoreDraftFromSession(newCid)
    if (!restored) {
      prefillFromCourse()
    }
  }
)

watch(
  [
    () => ({ ...form }),
    streamMarkdown,
    streamCompleted,
    previewMode,
    showStructuredEditor,
    importMode,
    lastImportResult,
    () => editableData.syllabus_md,
    () => editableData.chapters
  ],
  () => {
    saveDraftToSession()
  },
  { deep: true }
)

function normalizeStructuredData(raw: unknown): LessonPrepStructuredData {
  const obj = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>
  const syllabusMd =
    typeof obj.syllabus_md === 'string' && obj.syllabus_md.trim()
      ? obj.syllabus_md
      : streamMarkdown.value
  const rawChapters = Array.isArray(obj.chapters) ? obj.chapters : []
  const chapters: LessonPrepChapterDraft[] = rawChapters.map((item, idx) => {
    const ch = (item && typeof item === 'object' ? item : {}) as Record<string, unknown>
    const rawKps = Array.isArray(ch.knowledge_points) ? ch.knowledge_points : []
    return {
      title: typeof ch.title === 'string' && ch.title.trim() ? ch.title.trim() : `第${idx + 1}章`,
      week_no: typeof ch.week_no === 'number' && ch.week_no > 0 ? ch.week_no : idx + 1,
      summary: typeof ch.summary === 'string' ? ch.summary : '',
      knowledge_points: rawKps.map((k) => {
        const kp = (k && typeof k === 'object' ? k : {}) as Record<string, unknown>
        const diff = kp.difficulty
        const validDiff: DifficultyLevel =
          diff === 'easy' || diff === 'medium' || diff === 'hard' ? diff : 'medium'
        return {
          name: typeof kp.name === 'string' ? kp.name : '核心知识点',
          description: typeof kp.description === 'string' ? kp.description : '',
          difficulty: validDiff
        }
      })
    }
  })
  return { syllabus_md: syllabusMd, chapters }
}

function scrollPreviewToBottom() {
  nextTick(() => {
    const el = previewScrollRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

async function startGenerate() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  abortController?.abort()
  abortController = new AbortController()

  streaming.value = true
  streamCompleted.value = false
  streamMarkdown.value = ''
  streamError.value = ''
  lastImportResult.value = null

  try {
    await streamLessonPrepGenerate(
      {
        course_id: courseId.value,
        topic: form.topic,
        objectives: form.objectives,
        total_hours: form.total_hours,
        total_weeks: form.total_weeks,
        extra_requirements: form.extra_requirements.trim() || undefined
      },
      {
        signal: abortController.signal,
        onDelta: (chunk) => {
          streamMarkdown.value += chunk
          scrollPreviewToBottom()
        },
        onDone: (payload) => {
          streaming.value = false
          streamCompleted.value = true
          const structured = normalizeStructuredData(payload.structured_data)
          editableData.syllabus_md = structured.syllabus_md
          editableData.chapters = structured.chapters
          showStructuredEditor.value = true
          ElMessage.success('教学大纲与结构化章节已生成，可在下方审阅微调后一键导入')
        },
        onError: (err) => {
          streaming.value = false
          streamError.value = err.message || '智能备课生成失败，请稍后重试'
          ElMessage.error(streamError.value)
        }
      }
    )
  } catch {
    // onError already surfaced message
  } finally {
    streaming.value = false
  }
}

function stopGenerate() {
  abortController?.abort()
  streaming.value = false
  ElMessage.info('已停止流式生成')
  if (streamMarkdown.value && !showStructuredEditor.value) {
    editableData.syllabus_md = streamMarkdown.value
    showStructuredEditor.value = true
  }
}

function addChapter() {
  const nextNo = editableData.chapters.length + 1
  editableData.chapters.push({
    title: `第${nextNo}章 新章节`,
    week_no: nextNo,
    summary: '',
    knowledge_points: [{ name: '', description: '', difficulty: 'medium' }]
  })
}

function removeChapter(idx: number) {
  editableData.chapters.splice(idx, 1)
}

function addKnowledgePoint(chapterIdx: number) {
  editableData.chapters[chapterIdx].knowledge_points.push({
    name: '',
    description: '',
    difficulty: 'medium'
  })
}

function removeKnowledgePoint(chapterIdx: number, kpIdx: number) {
  editableData.chapters[chapterIdx].knowledge_points.splice(kpIdx, 1)
}

async function handleImport() {
  const cleanedChapters = editableData.chapters
    .map((ch, idx) => ({
      title: ch.title.trim(),
      week_no: ch.week_no || idx + 1,
      summary: (ch.summary || '').trim(),
      knowledge_points: (ch.knowledge_points || [])
        .filter((kp) => kp.name && kp.name.trim())
        .map((kp) => ({
          name: kp.name.trim(),
          description: (kp.description || '').trim(),
          difficulty: kp.difficulty || 'medium'
        }))
    }))
    .filter((ch) => ch.title)

  if (!cleanedChapters.length) {
    ElMessage.warning('请至少保留一个有效的章节标题')
    return
  }

  if (importMode.value === 'replace') {
    try {
      await ElMessageBox.confirm(
        '覆盖导入将清空当前课程现有章节与知识点（请确认是否需要覆盖），确定继续执行事务覆盖导入吗？',
        '确认覆盖导入',
        {
          confirmButtonText: '确认覆盖导入',
          cancelButtonText: '取消',
          type: 'warning'
        }
      )
    } catch {
      return
    }
  }

  importing.value = true
  try {
    const res = await importLessonPrepApi(courseId.value, {
      mode: importMode.value,
      syllabus_md: editableData.syllabus_md || streamMarkdown.value,
      chapters: cleanedChapters
    })
    lastImportResult.value = res
    ElMessage.success(
      `成功导入 ${res.imported_chapters} 个章节、${res.imported_knowledge_points} 个知识点`
    )
    await courseContext.loadCourse(courseId.value, true)
  } catch {
    // 业务拦截提示已由全局请求拦截器统一弹出，避免控制台产生未捕获 Promise 异常
  } finally {
    importing.value = false
  }
}

function handleExportMd() {
  downloadMarkdownFile(`${form.topic || '教学大纲'}_智能备课方案.md`, streamMarkdown.value)
}

onMounted(() => {
  const restored = restoreDraftFromSession()
  if (!restored) {
    prefillFromCourse()
  }
})

onBeforeUnmount(() => {
  saveDraftToSession()
  abortController?.abort()
})
</script>

<style scoped>
.header-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.prep-top-grid {
  display: grid;
  grid-template-columns: 400px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.form-card {
  display: flex;
  flex-direction: column;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.form-actions {
  display: flex;
  gap: 10px;
  margin-top: 6px;
}

.preview-card {
  min-height: 500px;
  display: flex;
  flex-direction: column;
}

.preview-title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.preview-tools {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stream-preview-stage {
  flex: 1;
  min-height: 410px;
  max-height: 540px;
  overflow-y: auto;
  padding: 16px 18px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #fafcff;
}

.raw-md-box {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  line-height: 1.65;
  color: var(--text-primary);
}

.stream-cursor {
  display: inline-block;
  width: 8px;
  height: 16px;
  background: var(--navy-800);
  margin-left: 3px;
  vertical-align: middle;
  animation: blink 0.9s infinite;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

.stream-empty {
  height: 360px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 20px 32px;
}

.stream-empty-title {
  margin: 12px 0 6px;
  font-size: 15px;
  font-weight: 600;
  color: var(--navy-800);
}

.stream-empty-sub {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
  max-width: 440px;
  line-height: 1.65;
}

.structured-sub {
  margin: 4px 0 0 12px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.structured-sub strong {
  color: var(--navy-800);
}

.syllabus-editor-box {
  margin-bottom: 18px;
}

.sub-block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.sub-block-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--navy-800);
}

.syllabus-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
}

.syllabus-grid.has-preview {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.syllabus-md-preview {
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px 14px;
  background: #fafcff;
  max-height: 220px;
  overflow-y: auto;
}

.chapters-edit-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.chapter-edit-card {
  border: 1px solid var(--border-color);
  border-left: 4px solid var(--navy-800);
  border-radius: 8px;
  padding: 14px 16px;
  background: #ffffff;
}

.chapter-edit-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.chapter-index-badge {
  font-size: 12px;
  font-weight: 700;
  color: #ffffff;
  background: var(--navy-800);
  padding: 3px 10px;
  border-radius: 999px;
  flex-shrink: 0;
}

.week-input-wrap {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.chapter-summary-input {
  margin-bottom: 12px;
}

.kp-edit-section {
  background: var(--navy-50);
  border-radius: 8px;
  padding: 10px 12px;
}

.kp-edit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.kp-edit-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--navy-800);
}

.kp-edit-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kp-edit-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.kp-empty-hint {
  font-size: 12px;
  color: var(--text-muted);
}

.import-commit-bar {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.import-mode-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.import-mode-label {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-primary);
}

@media (max-width: 1100px) {
  .prep-top-grid {
    grid-template-columns: 1fr;
  }
  .syllabus-grid.has-preview {
    grid-template-columns: 1fr;
  }
}
</style>
