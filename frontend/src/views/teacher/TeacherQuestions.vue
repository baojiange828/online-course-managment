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
        <el-button type="primary" plain @click="openAiImportDialog">
          <el-icon><MagicStick /></el-icon>
          AI 智能解析导入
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

    <!-- AI Smart Question Import Dialog (Step 1: Upload/Paste -> Step 2: Review/Edit -> Batch Import) -->
    <el-dialog
      v-model="aiDialogVisible"
      :title="aiStep === 'input' ? 'AI 智能解析导入题库（上传试卷 / 粘贴文本）' : 'AI 解析题目草稿审阅与批量入库'"
      width="980px"
      top="4vh"
      :close-on-click-modal="false"
    >
      <!-- Step 1: Input -->
      <div v-if="aiStep === 'input'" class="ai-step-body">
        <el-alert
          v-if="!flatChapters.length || !allKps.length"
          type="warning"
          :closable="false"
          show-icon
          title="当前课程尚未配置完整的章节或知识点，建议先在「章节与资源」创建后再导入题库。"
          style="margin-bottom: 14px"
        />
        <el-alert
          type="info"
          :closable="false"
          show-icon
          title="支持上传任意排版的 DOCX / PDF / TXT / MD 试卷，或直接粘贴题目文本。DeepSeek 将自动识别单选、多选、判断与简答题并匹配本课章节知识点，由您审阅微调后再一键入库。"
          style="margin-bottom: 16px"
        />

        <div class="ai-config-grid">
          <div class="ai-field">
            <label class="ai-label">默认归属章节（可选）</label>
            <el-select
              v-model="aiForm.default_chapter_id"
              placeholder="留空由 AI 自动匹配章节"
              clearable
              style="width: 100%"
              @change="onAiDefaultChapterChange"
            >
              <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
            </el-select>
          </div>
          <div class="ai-field">
            <label class="ai-label">默认关联知识点（可选）</label>
            <el-select
              v-model="aiForm.default_knowledge_point_id"
              placeholder="留空由 AI 自动匹配知识点"
              clearable
              style="width: 100%"
            >
              <el-option v-for="kp in aiDefaultKps" :key="kp.id" :label="kp.name" :value="kp.id" />
            </el-select>
          </div>
          <div class="ai-field">
            <label class="ai-label">单次最多提取题数</label>
            <el-input-number v-model="aiForm.max_questions" :min="1" :max="50" style="width: 100%" />
          </div>
        </div>

        <div class="ai-field" style="margin-top: 14px">
          <label class="ai-label">上传试卷文档（支持 .docx / .pdf / .txt / .md，≤ 20MB，可选）</label>
          <div class="ai-upload-row">
            <el-upload
              ref="aiUploadRef"
              :auto-upload="false"
              :limit="1"
              :show-file-list="false"
              accept=".docx,.pdf,.txt,.md"
              :on-change="handleAiFileChange"
            >
              <el-button plain>
                <el-icon><Upload /></el-icon>
                选择试卷文件
              </el-button>
            </el-upload>
            <div v-if="aiFile" class="ai-file-chip">
              <span class="ai-file-name">{{ aiFile.name }}</span>
              <span class="ai-file-size">({{ (aiFile.size / 1024).toFixed(1) }} KB)</span>
              <el-button link type="danger" size="small" @click="clearAiFile">移除</el-button>
            </div>
            <span v-else class="ai-upload-hint">未选择文件时，可直接下方粘贴原始题目文本</span>
          </div>
        </div>

        <div class="ai-field" style="margin-top: 14px">
          <div class="ai-label-row">
            <label class="ai-label">直接粘贴原始试卷 / 题目文本（可与文件二选一或同时提供）</label>
            <el-button link type="primary" size="small" @click="fillSampleQuestions">填入示例题目</el-button>
          </div>
          <el-input
            v-model="aiForm.raw_text"
            type="textarea"
            :rows="9"
            placeholder="例如：&#10;1. 以下哪种数据结构遵循后进先出（LIFO）原则？&#10;A. 队列  B. 栈  C. 链表  D. 散列表&#10;答案：B&#10;解析：栈仅允许在栈顶进行插入和删除操作。"
          />
        </div>
      </div>

      <!-- Step 2: Review & Edit Drafts -->
      <div v-else class="ai-step-body">
        <div class="ai-review-summary">
          <div class="summary-left">
            <el-tag type="primary" effect="light">来源：{{ aiParseMeta.source_name }}</el-tag>
            <el-tag type="success" effect="light">已提取 {{ aiDrafts.length }} 题 / 已勾选 {{ selectedDraftCount }} 题</el-tag>
            <el-tag type="info" effect="plain">提取字符 {{ aiParseMeta.extracted_char_count }}</el-tag>
            <el-tag v-if="aiParseMeta.is_truncated" type="warning" effect="dark">超 12000 字已头尾截断</el-tag>
          </div>
          <div class="summary-right">
            <el-checkbox v-model="allDraftsSelected" :indeterminate="isIndeterminateSelected" @change="toggleSelectAllDrafts">
              全选
            </el-checkbox>
            <el-button size="small" plain @click="aiStep = 'input'">返回重新解析</el-button>
          </div>
        </div>

        <el-alert
          v-for="(w, idx) in aiParseMeta.warnings"
          :key="idx"
          type="warning"
          :closable="false"
          show-icon
          :title="w"
          style="margin-bottom: 10px"
        />

        <!-- Batch apply chapter / KP -->
        <div v-if="flatChapters.length" class="ai-batch-bar">
          <span class="batch-bar-label">批量应用归属到全部草稿：</span>
          <el-select
            v-model="batchTargetChapterId"
            placeholder="选择章节"
            clearable
            size="small"
            style="width: 190px"
            @change="onBatchChapterChange"
          >
            <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
          </el-select>
          <el-select
            v-model="batchTargetKpId"
            placeholder="选择知识点"
            clearable
            size="small"
            style="width: 200px"
          >
            <el-option v-for="kp in batchTargetKps" :key="kp.id" :label="kp.name" :value="kp.id" />
          </el-select>
          <el-button size="small" type="primary" plain @click="applyBatchChapterKp">应用至已勾选题目</el-button>
        </div>

        <div class="ai-drafts-scroll">
          <div
            v-for="(draft, idx) in aiDrafts"
            :key="draft._uid"
            class="ai-draft-card"
            :class="{ 'has-warning': draft.warnings.length > 0, 'is-unchecked': !draft._selected }"
          >
            <div class="draft-head">
              <div class="draft-head-left">
                <el-checkbox v-model="draft._selected" />
                <span class="draft-idx">第 {{ idx + 1 }} 题</span>
                <el-select v-model="draft.question_type" size="small" style="width: 102px" @change="onDraftTypeChange(draft)">
                  <el-option label="单选题" value="single_choice" />
                  <el-option label="多选题" value="multi_choice" />
                  <el-option label="判断题" value="true_false" />
                  <el-option label="简答题" value="short_answer" />
                </el-select>
                <el-select v-model="draft.difficulty" size="small" style="width: 84px">
                  <el-option label="简单" value="easy" />
                  <el-option label="中等" value="medium" />
                  <el-option label="困难" value="hard" />
                </el-select>
                <el-select
                  v-model="draft.chapter_id"
                  size="small"
                  placeholder="选择章节"
                  style="width: 175px"
                  @change="onDraftChapterChange(draft)"
                >
                  <el-option v-for="c in flatChapters" :key="c.id" :label="c.label" :value="c.id" />
                </el-select>
                <el-select
                  v-model="draft.knowledge_point_id"
                  size="small"
                  placeholder="选择知识点"
                  style="width: 175px"
                >
                  <el-option v-for="kp in getKpsForChapter(draft.chapter_id)" :key="kp.id" :label="kp.name" :value="kp.id" />
                </el-select>
              </div>
              <el-button link type="danger" size="small" @click="removeDraft(idx)">移除</el-button>
            </div>

            <div v-if="draft.warnings.length" class="draft-warn-line">
              <el-tag v-for="(w, wi) in draft.warnings" :key="wi" type="warning" size="small" effect="light">
                提醒：{{ w }}
              </el-tag>
            </div>

            <div class="draft-body">
              <el-input v-model="draft.stem" type="textarea" :rows="2" placeholder="题干内容" />

              <!-- Choice options & answer -->
              <template v-if="draft.question_type === 'single_choice' || draft.question_type === 'multi_choice'">
                <div class="draft-opts-grid">
                  <div v-for="(opt, oi) in draft.options" :key="oi" class="draft-opt-item">
                    <el-tag size="small" effect="dark">{{ opt.key }}</el-tag>
                    <el-input v-model="opt.text" size="small" :placeholder="`选项 ${opt.key}`" />
                    <el-button
                      v-if="draft.options.length > 2"
                      link
                      type="danger"
                      size="small"
                      @click="removeDraftOption(draft, oi)"
                    >
                      删
                    </el-button>
                  </div>
                </div>
                <div class="draft-ans-bar">
                  <span class="draft-ans-label">标准答案：</span>
                  <el-radio-group v-if="draft.question_type === 'single_choice'" v-model="draft.singleAnswer" size="small">
                    <el-radio v-for="opt in draft.options" :key="opt.key" :value="opt.key">{{ opt.key }}</el-radio>
                  </el-radio-group>
                  <el-checkbox-group v-else v-model="draft.multiAnswer" size="small">
                    <el-checkbox v-for="opt in draft.options" :key="opt.key" :value="opt.key">{{ opt.key }}</el-checkbox>
                  </el-checkbox-group>
                  <el-button v-if="draft.options.length < 6" link type="primary" size="small" @click="addDraftOption(draft)">
                    + 选项
                  </el-button>
                </div>
              </template>

              <!-- True/False -->
              <div v-else-if="draft.question_type === 'true_false'" class="draft-ans-bar">
                <span class="draft-ans-label">标准答案：</span>
                <el-radio-group v-model="draft.boolAnswer" size="small">
                  <el-radio :value="true">正确</el-radio>
                  <el-radio :value="false">错误</el-radio>
                </el-radio-group>
              </div>

              <!-- Short Answer -->
              <div v-else>
                <el-input
                  v-model="draft.shortAnswer"
                  type="textarea"
                  :rows="2"
                  placeholder="简答题参考答案或评分要点"
                />
              </div>

              <el-input v-model="draft.analysis" size="small" placeholder="题目解析（可选）" />
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <template v-if="aiStep === 'input'">
          <el-button @click="aiDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="aiParsing" @click="runAiParse">
            {{ aiParsing ? 'DeepSeek 正在解析试卷...' : '开始 AI 智能解析' }}
          </el-button>
        </template>
        <template v-else>
          <el-button @click="aiStep = 'input'">上一步</el-button>
          <el-button @click="aiDialogVisible = false">取消</el-button>
          <el-button
            type="primary"
            :loading="aiImporting"
            :disabled="selectedDraftCount === 0"
            @click="confirmAiBatchImport"
          >
            确认批量导入（已选 {{ selectedDraftCount }} 题）
          </el-button>
        </template>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules, type UploadFile, type UploadInstance } from 'element-plus'
import { aiParseQuestionsApi, batchImportQuestionsApi } from '@/api/ai'
import { listCourseChaptersApi } from '@/api/course'
import {
  createQuestionApi,
  deleteQuestionApi,
  getQuestionsApi,
  updateQuestionApi
} from '@/api/quiz'
import type {
  AiParsedQuestionDraft,
  ChapterNode,
  DifficultyLevel,
  KnowledgePoint,
  QuestionBatchImportPayloadItem,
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

// ==================== AI Smart Question Parse & Batch Import ====================
interface EditableAiDraft {
  _uid: number
  _selected: boolean
  chapter_id: number | undefined
  knowledge_point_id: number | undefined
  question_type: QuestionType
  difficulty: DifficultyLevel
  stem: string
  options: QuestionOptionItem[]
  singleAnswer: string
  multiAnswer: string[]
  boolAnswer: boolean
  shortAnswer: string
  analysis: string
  warnings: string[]
}

let draftUidSeq = 1
const aiDialogVisible = ref(false)
const aiStep = ref<'input' | 'review'>('input')
const aiParsing = ref(false)
const aiImporting = ref(false)
const aiUploadRef = ref<UploadInstance>()
const aiFile = ref<File | null>(null)

const aiForm = reactive({
  default_chapter_id: undefined as number | undefined,
  default_knowledge_point_id: undefined as number | undefined,
  max_questions: 20,
  raw_text: ''
})

const aiParseMeta = reactive({
  source_name: '',
  extracted_char_count: 0,
  is_truncated: false,
  pii_masked_summary: '',
  warnings: [] as string[]
})

const aiDrafts = ref<EditableAiDraft[]>([])
const batchTargetChapterId = ref<number | undefined>(undefined)
const batchTargetKpId = ref<number | undefined>(undefined)

function getKpsForChapter(chapterId?: number | null): KnowledgePoint[] {
  if (!chapterId) return allKps.value
  const found = flatChapters.value.find((c) => c.id === chapterId)
  return found?.kps?.length ? found.kps : allKps.value
}

const aiDefaultKps = computed(() => getKpsForChapter(aiForm.default_chapter_id))
const batchTargetKps = computed(() => getKpsForChapter(batchTargetChapterId.value))

const selectedDraftCount = computed(() => aiDrafts.value.filter((d) => d._selected).length)
const allDraftsSelected = computed({
  get: () => aiDrafts.value.length > 0 && selectedDraftCount.value === aiDrafts.value.length,
  set: (val: boolean) => {
    aiDrafts.value.forEach((d) => {
      d._selected = val
    })
  }
})
const isIndeterminateSelected = computed(
  () => selectedDraftCount.value > 0 && selectedDraftCount.value < aiDrafts.value.length
)

function toggleSelectAllDrafts(val: string | number | boolean) {
  const checked = Boolean(val)
  aiDrafts.value.forEach((d) => {
    d._selected = checked
  })
}

function openAiImportDialog() {
  aiStep.value = 'input'
  aiFile.value = null
  aiUploadRef.value?.clearFiles()
  aiForm.default_chapter_id = undefined
  aiForm.default_knowledge_point_id = undefined
  aiForm.max_questions = 20
  aiForm.raw_text = ''
  aiDrafts.value = []
  aiParseMeta.warnings = []
  batchTargetChapterId.value = undefined
  batchTargetKpId.value = undefined
  aiDialogVisible.value = true
}

function onAiDefaultChapterChange() {
  if (aiForm.default_knowledge_point_id) {
    const ok = aiDefaultKps.value.some((k) => k.id === aiForm.default_knowledge_point_id)
    if (!ok) aiForm.default_knowledge_point_id = undefined
  }
}

function handleAiFileChange(uploadFile: UploadFile) {
  if (uploadFile.raw) {
    aiFile.value = uploadFile.raw
  }
}

function clearAiFile() {
  aiFile.value = null
  aiUploadRef.value?.clearFiles()
}

function fillSampleQuestions() {
  aiForm.raw_text = [
    '1. 以下哪种线性表操作在单链表头部插入节点的时间复杂度为 O(1)？',
    'A. 顺序表头部插入',
    'B. 单链表头插法',
    'C. 顺序表按值查找',
    'D. 单链表查找尾节点（无尾指针）',
    '答案：B',
    '解析：单链表头插法仅需修改新节点与头节点的指针，无需移动元素，时间复杂度为 O(1)。',
    '',
    '2. （多选）关于栈与队列的描述，以下哪些说法是正确的？',
    'A. 栈遵循后进先出（LIFO）原则',
    'B. 队列遵循先进先出（FIFO）原则',
    'C. 循环队列可以有效解决顺序队列的“假溢出”问题',
    'D. 栈可以在任意位置随机删除元素',
    '答案：ABC',
    '',
    '3. （判断）二叉树的前序遍历序列中，第一个访问的节点一定是根节点。',
    '答案：正确',
    '',
    '4. （简答）请简述哈希表产生冲突的原因及至少两种常见冲突解决方法。',
    '答案：由于关键字集合规模通常远大于散列表地址空间，不同关键字可能映射到同一哈希地址；常见解决方法包括链地址法（拉链法）和开放定址法（线性探测/二次探测）。'
  ].join('\n')
}

function toEditableDraft(item: AiParsedQuestionDraft): EditableAiDraft {
  const opts: QuestionOptionItem[] =
    item.options_json && item.options_json.length && item.question_type !== 'true_false'
      ? item.options_json.map((o) => ({ key: o.key, text: o.text }))
      : [
          { key: 'A', text: '' },
          { key: 'B', text: '' },
          { key: 'C', text: '' },
          { key: 'D', text: '' }
        ]

  let singleAnswer = 'A'
  let multiAnswer: string[] = ['A', 'B']
  let boolAnswer = true
  let shortAnswer = ''

  if (item.question_type === 'single_choice') {
    singleAnswer = String(item.answer_json || opts[0]?.key || 'A')
  } else if (item.question_type === 'multi_choice') {
    multiAnswer = Array.isArray(item.answer_json) ? item.answer_json.map(String) : ['A']
  } else if (item.question_type === 'true_false') {
    boolAnswer = item.answer_json === true || item.answer_json === 'true'
  } else {
    shortAnswer = String(item.answer_json || '')
  }

  return {
    _uid: draftUidSeq++,
    _selected: true,
    chapter_id: item.chapter_id ?? undefined,
    knowledge_point_id: item.knowledge_point_id ?? undefined,
    question_type: item.question_type,
    difficulty: item.difficulty || 'medium',
    stem: item.stem || '',
    options: opts,
    singleAnswer,
    multiAnswer,
    boolAnswer,
    shortAnswer,
    analysis: item.analysis || '',
    warnings: item.warnings || []
  }
}

async function runAiParse() {
  if (!aiFile.value && !aiForm.raw_text.trim()) {
    ElMessage.warning('请先上传试卷文档或粘贴原始题目文本')
    return
  }
  const fd = new FormData()
  if (aiFile.value) fd.append('file', aiFile.value)
  if (aiForm.raw_text.trim()) fd.append('raw_text', aiForm.raw_text.trim())
  if (aiForm.default_chapter_id) fd.append('default_chapter_id', String(aiForm.default_chapter_id))
  if (aiForm.default_knowledge_point_id) {
    fd.append('default_knowledge_point_id', String(aiForm.default_knowledge_point_id))
  }
  fd.append('max_questions', String(aiForm.max_questions))

  aiParsing.value = true
  try {
    const res = await aiParseQuestionsApi(courseId.value, fd)
    aiParseMeta.source_name = res.source_name
    aiParseMeta.extracted_char_count = res.extracted_char_count
    aiParseMeta.is_truncated = res.is_truncated
    aiParseMeta.pii_masked_summary = res.pii_masked_summary
    aiParseMeta.warnings = res.warnings || []
    aiDrafts.value = (res.items || []).map(toEditableDraft)
    aiStep.value = 'review'
    ElMessage.success(`AI 已解析出 ${aiDrafts.value.length} 道题目，请核对后批量入库`)
  } finally {
    aiParsing.value = false
  }
}

function onDraftChapterChange(draft: EditableAiDraft) {
  const kps = getKpsForChapter(draft.chapter_id)
  if (!kps.some((k) => k.id === draft.knowledge_point_id)) {
    draft.knowledge_point_id = kps[0]?.id
  }
}

function onDraftTypeChange(draft: EditableAiDraft) {
  if (
    (draft.question_type === 'single_choice' || draft.question_type === 'multi_choice') &&
    draft.options.length < 2
  ) {
    draft.options = [
      { key: 'A', text: '' },
      { key: 'B', text: '' },
      { key: 'C', text: '' },
      { key: 'D', text: '' }
    ]
  }
}

function addDraftOption(draft: EditableAiDraft) {
  const nextKey = String.fromCharCode(65 + draft.options.length)
  draft.options.push({ key: nextKey, text: '' })
}

function removeDraftOption(draft: EditableAiDraft, idx: number) {
  draft.options.splice(idx, 1)
  draft.options.forEach((opt, i) => {
    opt.key = String.fromCharCode(65 + i)
  })
}

function removeDraft(idx: number) {
  aiDrafts.value.splice(idx, 1)
}

function onBatchChapterChange() {
  const kps = getKpsForChapter(batchTargetChapterId.value)
  batchTargetKpId.value = kps[0]?.id
}

function applyBatchChapterKp() {
  if (!batchTargetChapterId.value || !batchTargetKpId.value) {
    ElMessage.warning('请先选择目标章节和知识点')
    return
  }
  let count = 0
  aiDrafts.value.forEach((d) => {
    if (d._selected) {
      d.chapter_id = batchTargetChapterId.value
      d.knowledge_point_id = batchTargetKpId.value
      count++
    }
  })
  ElMessage.success(`已将 ${count} 道勾选题目更新为所选章节与知识点`)
}

async function confirmAiBatchImport() {
  const selected = aiDrafts.value.filter((d) => d._selected)
  if (!selected.length) {
    ElMessage.warning('请至少勾选一道题目')
    return
  }

  const payloadItems: QuestionBatchImportPayloadItem[] = []
  for (let i = 0; i < selected.length; i++) {
    const d = selected[i]
    const num = i + 1
    if (!d.chapter_id || !d.knowledge_point_id) {
      ElMessage.warning(`第 ${num} 道已选题目尚未指定所属章节或知识点`)
      return
    }
    if (!d.stem.trim()) {
      ElMessage.warning(`第 ${num} 道已选题目的题干不能为空`)
      return
    }

    let options_json: QuestionOptionItem[] | null = null
    let answer_json: unknown = null

    if (d.question_type === 'single_choice' || d.question_type === 'multi_choice') {
      const cleanOpts = d.options.map((o) => ({ key: o.key, text: o.text.trim() }))
      if (cleanOpts.length < 2 || cleanOpts.some((o) => !o.text)) {
        ElMessage.warning(`第 ${num} 道已选题目的选择题选项不完整`)
        return
      }
      options_json = cleanOpts
      if (d.question_type === 'single_choice') {
        answer_json = d.singleAnswer
      } else {
        if (!d.multiAnswer.length) {
          ElMessage.warning(`第 ${num} 道已选多选题请至少勾选一个标准答案`)
          return
        }
        answer_json = d.multiAnswer
      }
    } else if (d.question_type === 'true_false') {
      answer_json = d.boolAnswer
    } else {
      if (!d.shortAnswer.trim()) {
        ElMessage.warning(`第 ${num} 道已选简答题的参考答案不能为空`)
        return
      }
      answer_json = d.shortAnswer.trim()
    }

    payloadItems.push({
      chapter_id: d.chapter_id,
      knowledge_point_id: d.knowledge_point_id,
      question_type: d.question_type,
      difficulty: d.difficulty,
      stem: d.stem.trim(),
      options_json,
      answer_json,
      analysis: d.analysis.trim() || null
    })
  }

  aiImporting.value = true
  try {
    const res = await batchImportQuestionsApi(courseId.value, payloadItems)
    ElMessage.success(`已成功批量导入 ${res.imported_count} 道题目至题库`)
    aiDialogVisible.value = false
    page.value = 1
    await loadQuestions()
  } finally {
    aiImporting.value = false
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

.ai-step-body {
  max-height: 70vh;
  overflow-y: auto;
  padding-right: 4px;
}

.ai-config-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 180px;
  gap: 12px;
}

.ai-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ai-label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.ai-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.ai-upload-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.ai-file-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: var(--navy-50);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  font-size: 13px;
}

.ai-file-name {
  font-weight: 600;
  color: var(--navy-800);
}

.ai-file-size,
.ai-upload-hint {
  font-size: 12.5px;
  color: var(--text-secondary);
}

.ai-review-summary {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
  padding: 10px 14px;
  background: #f8fafc;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.summary-left,
.summary-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ai-batch-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 12px;
  padding: 8px 12px;
  background: #f1f5f9;
  border-radius: 8px;
}

.batch-bar-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--navy-800);
}

.ai-drafts-scroll {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ai-draft-card {
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--navy-800);
  border-radius: 8px;
  padding: 12px 14px;
  background: #ffffff;
  transition: opacity 0.15s ease;
}

.ai-draft-card.has-warning {
  border-left-color: #d97706;
  background: #fffbeb;
}

.ai-draft-card.is-unchecked {
  opacity: 0.55;
}

.draft-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.draft-head-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.draft-idx {
  font-size: 13px;
  font-weight: 700;
  color: var(--navy-800);
}

.draft-warn-line {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.draft-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.draft-opts-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}

.draft-opt-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.draft-ans-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 4px 8px;
  background: #f8fafc;
  border-radius: 6px;
}

.draft-ans-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary);
}
</style>
