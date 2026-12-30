<template>
  <div class="page-container" v-loading="loading">
    <!-- Sub-Navigation Tabs shared by Questions / Quizzes / Grades -->
    <div class="subnav-tabs">
      <router-link :to="`/teacher/courses/${courseId}/quizzes`" class="subnav-item">
        组卷与测验管理
      </router-link>
      <router-link :to="`/teacher/courses/${courseId}/questions`" class="subnav-item is-active">
        题库管理
      </router-link>
      <router-link :to="`/teacher/courses/${courseId}/grades`" class="subnav-item">
        课程成绩统计看板
      </router-link>
    </div>

    <div class="page-header">
      <div>
        <h1 class="page-title">课程知识点题库管理</h1>
        <p class="page-subtitle">按章节、知识点、题型与难度维护单选题、多选题、判断题与简答题</p>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadQuestions">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreateDialog">
          <el-icon><Plus /></el-icon>
          新增题目
        </el-button>
      </div>
    </div>

    <!-- Filters -->
    <div class="surface-card filter-card">
      <div class="filter-row">
        <el-select v-model="filters.chapter_id" placeholder="全部章节" clearable style="width: 190px" @change="handleSearch">
          <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
        </el-select>
        <el-select v-model="filters.knowledge_point_id" placeholder="全部知识点" clearable style="width: 200px" @change="handleSearch">
          <el-option v-for="kp in allKps" :key="kp.id" :label="kp.name" :value="kp.id" />
        </el-select>
        <el-select v-model="filters.question_type" placeholder="全部题型" clearable style="width: 130px" @change="handleSearch">
          <el-option label="单选题" value="single_choice" />
          <el-option label="多选题" value="multi_choice" />
          <el-option label="判断题" value="true_false" />
          <el-option label="简答题" value="short_answer" />
        </el-select>
        <el-select v-model="filters.difficulty" placeholder="全部难度" clearable style="width: 120px" @change="handleSearch">
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>
        <el-input
          v-model="filters.keyword"
          placeholder="搜索题干关键词"
          clearable
          style="width: 210px"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" plain @click="handleSearch">筛选</el-button>
      </div>
    </div>

    <!-- Questions Table -->
    <div class="surface-card">
      <el-table :data="questions" stripe style="width: 100%" empty-text="暂无题目，点击右上角「新增题目」录入">
        <el-table-column label="题型" width="96">
          <template #default="{ row }">
            <el-tag :type="typeTag(row.question_type)" size="small" effect="light">
              {{ typeLabel(row.question_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="题干与选项" min-width="320">
          <template #default="{ row }">
            <div class="stem-text">{{ row.stem }}</div>
            <div v-if="row.options_json?.length && row.question_type !== 'true_false'" class="opts-preview">
              <span v-for="o in row.options_json" :key="o.key" class="opt-chip">
                {{ o.key }}. {{ o.text }}
              </span>
            </div>
            <div class="ans-line">标准答案：<strong>{{ formatAnswer(row) }}</strong></div>
          </template>
        </el-table-column>
        <el-table-column label="所属章节 / 知识点" width="220">
          <template #default="{ row }">
            <div class="meta-ch">{{ row.chapter_title || '-' }}</div>
            <el-tag size="small" type="info" effect="plain">{{ row.knowledge_point_name || '-' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="难度" width="84">
          <template #default="{ row }">
            <el-tag :type="diffTag(row.difficulty)" size="small" effect="plain">
              {{ diffLabel(row.difficulty) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEditDialog(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="total > pageSize" class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadQuestions"
        />
      </div>
    </div>

    <!-- Create / Edit Question Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑题库题目' : '新增题库题目'"
      width="660px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-alert
          v-if="!flatChapters.length || !allKps.length"
          type="warning"
          :closable="false"
          show-icon
          title="当前课程尚未建立完整的章节或知识点，请先前往「章节与资源」页面添加后再录入题目。"
          style="margin-bottom: 14px"
        />
        <div class="two-col">
          <el-form-item label="所属章节" prop="chapter_id">
            <el-select v-model="form.chapter_id" placeholder="选择章节" style="width: 100%" @change="onChapterChange">
              <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
            </el-select>
          </el-form-item>

          <el-form-item label="关联知识点" prop="knowledge_point_id">
            <el-select v-model="form.knowledge_point_id" placeholder="选择知识点" style="width: 100%">
              <el-option v-for="kp in chapterKps" :key="kp.id" :label="kp.name" :value="kp.id" />
            </el-select>
          </el-form-item>
        </div>

        <div class="two-col">
          <el-form-item label="题型" prop="question_type">
            <el-select v-model="form.question_type" style="width: 100%" @change="onTypeChange">
              <el-option label="单选题" value="single_choice" />
              <el-option label="多选题" value="multi_choice" />
              <el-option label="判断题" value="true_false" />
              <el-option label="简答题" value="short_answer" />
            </el-select>
          </el-form-item>

          <el-form-item label="难度等级" prop="difficulty">
            <el-select v-model="form.difficulty" style="width: 100%">
              <el-option label="简单" value="easy" />
              <el-option label="中等" value="medium" />
              <el-option label="困难" value="hard" />
            </el-select>
          </el-form-item>
        </div>

        <el-form-item label="题干内容" prop="stem">
          <el-input v-model="form.stem" type="textarea" :rows="3" placeholder="请输入清晰完整的题干描述" />
        </el-form-item>

        <!-- Dynamic Options for Choice Questions -->
        <template v-if="form.question_type === 'single_choice' || form.question_type === 'multi_choice'">
          <el-form-item label="选项列表">
            <div class="options-editor">
              <div v-for="(opt, idx) in form.options" :key="idx" class="option-edit-row">
                <el-tag size="large" effect="dark">{{ opt.key }}</el-tag>
                <el-input v-model="opt.text" :placeholder="`请输入选项 ${opt.key} 内容`" />
                <el-button
                  v-if="form.options.length > 2"
                  link
                  type="danger"
                  @click="removeOption(idx)"
                >
                  移除
                </el-button>
              </div>
              <el-button v-if="form.options.length < 6" size="small" plain @click="addOption">
                + 添加选项
              </el-button>
            </div>
          </el-form-item>

          <el-form-item v-if="form.question_type === 'single_choice'" label="标准答案（单选）">
            <el-radio-group v-model="form.singleAnswer">
              <el-radio v-for="opt in form.options" :key="opt.key" :value="opt.key">
                选项 {{ opt.key }}
              </el-radio>
            </el-radio-group>
          </el-form-item>

          <el-form-item v-else label="标准答案（多选，至少选 1 项）">
            <el-checkbox-group v-model="form.multiAnswer">
              <el-checkbox v-for="opt in form.options" :key="opt.key" :value="opt.key">
                选项 {{ opt.key }}
              </el-checkbox>
            </el-checkbox-group>
          </el-form-item>
        </template>

        <!-- True / False Answer -->
        <el-form-item v-else-if="form.question_type === 'true_false'" label="标准答案">
          <el-radio-group v-model="form.boolAnswer">
            <el-radio :value="true">正确</el-radio>
            <el-radio :value="false">错误</el-radio>
          </el-radio-group>
        </el-form-item>

        <!-- Short Answer -->
        <el-form-item v-else label="简答题参考答案">
          <el-input
            v-model="form.shortAnswer"
            type="textarea"
            :rows="3"
            placeholder="请输入评分要点或参考答案"
          />
        </el-form-item>

        <el-form-item label="题目解析（可选，学生交卷后可见）">
          <el-input v-model="form.analysis" type="textarea" :rows="2" placeholder="解析解题思路与易错点" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">
          {{ editingId ? '保存修改' : '确认录入' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { listCourseChaptersApi } from '@/api/course'
import {
  createQuestionApi,
  deleteQuestionApi,
  getQuestionsApi,
  updateQuestionApi
} from '@/api/quiz'
import type {
  ChapterNode,
  DifficultyLevel,
  KnowledgePoint,
  QuestionItem,
  QuestionOptionItem,
  QuestionType
} from '@/types'

const route = useRoute()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const questions = ref<QuestionItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const chaptersTree = ref<ChapterNode[]>([])

const filters = reactive({
  chapter_id: undefined as number | undefined,
  knowledge_point_id: undefined as number | undefined,
  question_type: '' as QuestionType | '',
  difficulty: '' as DifficultyLevel | '',
  keyword: ''
})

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
const chapterKps = computed(() => {
  if (!form.chapter_id) return allKps.value
  const found = flatChapters.value.find((c) => c.id === form.chapter_id)
  return found?.kps?.length ? found.kps : allKps.value
})

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const formRef = ref<FormInstance>()

const form = reactive({
  chapter_id: undefined as number | undefined,
  knowledge_point_id: undefined as number | undefined,
  question_type: 'single_choice' as QuestionType,
  difficulty: 'medium' as DifficultyLevel,
  stem: '',
  options: [
    { key: 'A', text: '' },
    { key: 'B', text: '' },
    { key: 'C', text: '' },
    { key: 'D', text: '' }
  ] as QuestionOptionItem[],
  singleAnswer: 'A',
  multiAnswer: ['A', 'B'] as string[],
  boolAnswer: true,
  shortAnswer: '',
  analysis: ''
})

const rules: FormRules = {
  chapter_id: [{ required: true, message: '请选择所属章节', trigger: 'change' }],
  knowledge_point_id: [{ required: true, message: '请选择关联知识点', trigger: 'change' }],
  stem: [{ required: true, message: '请输入题干内容', trigger: 'blur' }]
}

function typeLabel(t: QuestionType) {
  return { single_choice: '单选题', multi_choice: '多选题', true_false: '判断题', short_answer: '简答题' }[t] || t
}

function typeTag(t: QuestionType): 'primary' | 'success' | 'warning' | 'info' {
  if (t === 'single_choice') return 'primary'
  if (t === 'multi_choice') return 'warning'
  if (t === 'true_false') return 'success'
  return 'info'
}

function diffLabel(d: DifficultyLevel) {
  return { easy: '简单', medium: '中等', hard: '困难' }[d] || d
}

function diffTag(d: DifficultyLevel): 'success' | 'warning' | 'danger' {
  if (d === 'easy') return 'success'
  if (d === 'hard') return 'danger'
  return 'warning'
}

function formatAnswer(row: QuestionItem) {
  if (row.question_type === 'true_false') {
    return row.answer_json === true || row.answer_json === 'true' ? '正确' : '错误'
  }
  if (Array.isArray(row.answer_json)) return row.answer_json.join('、')
  return String(row.answer_json ?? '-')
}

function reindexOptionKeys() {
  form.options.forEach((opt, i) => {
    opt.key = String.fromCharCode(65 + i)
  })
}

function addOption() {
  const nextKey = String.fromCharCode(65 + form.options.length)
  form.options.push({ key: nextKey, text: '' })
}

function removeOption(idx: number) {
  form.options.splice(idx, 1)
  reindexOptionKeys()
}

function onTypeChange() {
  if (
    (form.question_type === 'single_choice' || form.question_type === 'multi_choice') &&
    form.options.length < 2
  ) {
    form.options = [
      { key: 'A', text: '' },
      { key: 'B', text: '' },
      { key: 'C', text: '' },
      { key: 'D', text: '' }
    ]
  }
}

function onChapterChange() {
  if (form.knowledge_point_id) {
    const ok = chapterKps.value.some((k) => k.id === form.knowledge_point_id)
    if (!ok) form.knowledge_point_id = chapterKps.value[0]?.id
  } else {
    form.knowledge_point_id = chapterKps.value[0]?.id
  }
}

async function loadChapters() {
  if (!courseId.value) return
  chaptersTree.value = (await listCourseChaptersApi(courseId.value)) || []
}

async function loadQuestions() {
  if (!courseId.value) return
  loading.value = true
  try {
    const res = await getQuestionsApi(courseId.value, {
      chapter_id: filters.chapter_id,
      knowledge_point_id: filters.knowledge_point_id,
      question_type: filters.question_type || undefined,
      difficulty: filters.difficulty || undefined,
      keyword: filters.keyword.trim() || undefined,
      page: page.value,
      page_size: pageSize
    })
    questions.value = res.items || []
    total.value = res.total || 0
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  loadQuestions()
}

function openCreateDialog() {
  editingId.value = null
  const firstChWithKp = flatChapters.value.find((c) => c.kps.length > 0) || flatChapters.value[0]
  form.chapter_id = firstChWithKp?.id
  form.knowledge_point_id = firstChWithKp?.kps?.[0]?.id ?? allKps.value[0]?.id
  form.question_type = 'single_choice'
  form.difficulty = 'medium'
  form.stem = ''
  form.options = [
    { key: 'A', text: '' },
    { key: 'B', text: '' },
    { key: 'C', text: '' },
    { key: 'D', text: '' }
  ]
  form.singleAnswer = 'A'
  form.multiAnswer = ['A', 'B']
  form.boolAnswer = true
  form.shortAnswer = ''
  form.analysis = ''
  dialogVisible.value = true
}

function openEditDialog(row: QuestionItem) {
  editingId.value = row.id
  form.chapter_id = row.chapter_id
  form.knowledge_point_id = row.knowledge_point_id
  form.question_type = row.question_type
  form.difficulty = row.difficulty
  form.stem = row.stem
  form.analysis = row.analysis || ''
  if (row.question_type === 'single_choice' || row.question_type === 'multi_choice') {
    form.options = (row.options_json || []).map((o) => ({ key: o.key, text: o.text }))
    if (row.question_type === 'single_choice') {
      form.singleAnswer = String(row.answer_json || 'A')
    } else {
      form.multiAnswer = Array.isArray(row.answer_json) ? row.answer_json.map(String) : []
    }
  } else if (row.question_type === 'true_false') {
    form.boolAnswer = row.answer_json === true || row.answer_json === 'true'
  } else {
    form.shortAnswer = String(row.answer_json || '')
  }
  dialogVisible.value = true
}

async function submitForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid || !form.chapter_id || !form.knowledge_point_id) return

  let options_json: QuestionOptionItem[] | null = null
  let answer_json: unknown = null

  if (form.question_type === 'single_choice' || form.question_type === 'multi_choice') {
    const cleanOpts = form.options.map((o) => ({ key: o.key, text: o.text.trim() }))
    if (cleanOpts.some((o) => !o.text)) {
      ElMessage.warning('请填写所有选项内容')
      return
    }
    options_json = cleanOpts
    answer_json = form.question_type === 'single_choice' ? form.singleAnswer : form.multiAnswer
  } else if (form.question_type === 'true_false') {
    answer_json = form.boolAnswer
  } else {
    if (!form.shortAnswer.trim()) {
      ElMessage.warning('请填写简答题参考答案')
      return
    }
    answer_json = form.shortAnswer.trim()
  }

  saving.value = true
  try {
    const payload = {
      chapter_id: form.chapter_id,
      knowledge_point_id: form.knowledge_point_id,
      question_type: form.question_type,
      difficulty: form.difficulty,
      stem: form.stem.trim(),
      options_json,
      answer_json,
      analysis: form.analysis.trim() || null
    }
    if (editingId.value) {
      await updateQuestionApi(editingId.value, payload)
      ElMessage.success('题目已更新')
    } else {
      await createQuestionApi(courseId.value, payload)
      ElMessage.success('题目已录入题库')
    }
    dialogVisible.value = false
    await loadQuestions()
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: QuestionItem) {
  try {
    await ElMessageBox.confirm('确定从题库中删除这道题目吗？', '删除题目', { type: 'warning' })
    await deleteQuestionApi(row.id)
    ElMessage.success('题目已删除')
    await loadQuestions()
  } catch {
    // cancelled
  }
}

watch(courseId, () => {
  loadChapters()
  loadQuestions()
})

onMounted(async () => {
  await loadChapters()
  await loadQuestions()
})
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
  transition: all 0.15s ease;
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

.filter-card {
  margin-bottom: 16px;
  padding: 14px 18px;
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.stem-text {
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.opts-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12.5px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.ans-line {
  font-size: 12px;
  color: var(--navy-800);
}

.meta-ch {
  font-size: 12.5px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.options-editor {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.option-edit-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
