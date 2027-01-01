<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">课程 AI 导学与结构化笔记</h1>
      </div>
      <div class="subnav-tabs">
        <button
          type="button"
          class="subnav-item"
          :class="{ 'is-active': activeTab === 'qa' }"
          @click="activeTab = 'qa'"
        >
          <el-icon><ChatDotSquare /></el-icon>
          课程知识库问答
        </button>
        <button
          type="button"
          class="subnav-item"
          :class="{ 'is-active': activeTab === 'summary' }"
          @click="activeTab = 'summary'"
        >
          <el-icon><Document /></el-icon>
          课件内容总结
        </button>
        <button
          type="button"
          class="subnav-item"
          :class="{ 'is-active': activeTab === 'notes' }"
          @click="switchToNotesTab"
        >
          <el-icon><Notebook /></el-icon>
          我的课程笔记
          <span v-if="notes.length" class="tab-count">{{ notes.length }}</span>
        </button>
      </div>
    </div>

    <!-- ==================== TAB 1: RAG Knowledge Base Q&A ==================== -->
    <div v-show="activeTab === 'qa'" class="qa-layout">
      <!-- Left: Session History Sidebar -->
      <aside class="surface-card session-pane" v-loading="sessionsLoading">
        <div class="session-head">
          <el-button type="primary" style="width: 100%" @click="handleCreateSession">
            <el-icon><Plus /></el-icon>
            新建问答会话
          </el-button>
        </div>

        <div v-if="sessions.length" class="session-list">
          <div
            v-for="sess in sessions"
            :key="sess.id"
            class="session-item"
            :class="{ 'is-active': currentSessionId === sess.id }"
            @click="selectSession(sess.id)"
          >
            <div class="session-info">
              <div class="session-title" :title="sess.title">{{ sess.title || '新对话' }}</div>
              <div class="session-time">{{ formatDateTime(sess.updated_at || sess.created_at) }}</div>
            </div>
            <el-button
              link
              type="danger"
              size="small"
              class="session-del-btn"
              title="删除会话"
              @click.stop="handleDeleteSession(sess)"
            >
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
        </div>
        <el-empty v-else description="暂无历史会话" :image-size="64" />
      </aside>

      <!-- Right: Chat Thread & Composer -->
      <section class="surface-card chat-pane" :class="{ 'border-beam-ai': qaStreaming }">
        <span v-if="qaStreaming" class="beam-ring" aria-hidden="true" />
        <div ref="chatScrollRef" class="chat-messages" v-loading="messagesLoading">
          <template v-if="messages.length">
            <div
              v-for="(msg, idx) in messages"
              :key="msg.id || `tmp-${idx}`"
              class="msg-row"
              :class="msg.role === 'user' ? 'is-user' : 'is-assistant'"
            >
              <div class="msg-avatar">
                <el-icon v-if="msg.role === 'assistant'"><MagicStick /></el-icon>
                <span v-else>我</span>
              </div>
              <div class="msg-bubble">
                <div v-if="msg.role === 'user'" class="user-msg-text">{{ msg.content }}</div>
                <template v-else>
                  <div class="md-body" v-html="renderMarkdown(msg.content)" />
                  <span
                    v-if="qaStreaming && idx === messages.length - 1"
                    class="stream-cursor"
                  />

                  <!-- Citations Cards -->
                  <div v-if="getMsgCitations(msg).length" class="citations-box">
                    <div class="citations-label">
                      <el-icon><Collection /></el-icon>
                      参考资料出处（点击直达课程资源）
                    </div>
                    <div class="citations-grid">
                      <button
                        v-for="(cit, cIdx) in getMsgCitations(msg)"
                        :key="`${cit.resource_id}-${cIdx}`"
                        type="button"
                        class="citation-card"
                        @click="jumpToResource(cit.resource_id, cit.chapter_id)"
                      >
                        <el-icon class="cit-icon"><Document /></el-icon>
                        <div class="cit-body">
                          <div class="cit-file">{{ cit.file_name || cit.title || `资料#${cit.resource_id}` }}</div>
                          <div v-if="cit.page_or_section || cit.similarity" class="cit-loc">
                            {{ cit.page_or_section || '' }}
                            <template v-if="cit.similarity !== undefined">
                              {{ cit.page_or_section ? ' · ' : '' }}相关度 {{ Math.round(cit.similarity * 100) }}%
                            </template>
                          </div>
                        </div>
                        <el-icon class="cit-arrow"><ArrowRight /></el-icon>
                      </button>
                    </div>
                  </div>

                  <!-- Assistant Message Footer Actions -->
                  <div
                    v-if="msg.content && !(qaStreaming && idx === messages.length - 1)"
                    class="msg-footer-ops"
                  >
                    <el-button
                      size="small"
                      type="primary"
                      plain
                      @click="openSaveNoteModal('ai_qa', msg.content, msg.id > 0 ? msg.id : undefined)"
                    >
                      <el-icon><Notebook /></el-icon>
                      一键整理为笔记
                    </el-button>
                  </div>
                </template>
              </div>
            </div>
          </template>

          <div v-else class="chat-welcome">
            <div class="welcome-icon">
              <el-icon :size="30"><ChatLineRound /></el-icon>
            </div>
            <h3>本课程专属 AI 知识库导学</h3>
            <p>
              围绕本课程课件与讲义随时提问，AI 将结合课程资料为您解答并标明参考出处。
            </p>
            <div class="quick-prompts">
              <button
                v-for="q in quickPrompts"
                :key="q"
                type="button"
                class="prompt-chip"
                @click="useQuickPrompt(q)"
              >
                {{ q }}
              </button>
            </div>
          </div>
        </div>

        <el-alert
          v-if="qaError"
          type="error"
          show-icon
          :closable="true"
          style="margin-bottom: 10px"
          :title="qaError"
          @close="qaError = ''"
        />

        <!-- Composer -->
        <div class="chat-composer">
          <el-input
            v-model="qaInput"
            type="textarea"
            :rows="2"
            :disabled="qaStreaming"
            placeholder="输入您对本课程概念、例题或课件内容的疑问（Enter 发送，Shift + Enter 换行）..."
            @keydown.enter.exact.prevent="sendQaQuestion"
          />
          <div class="composer-actions">
            <el-button
              v-if="qaStreaming"
              type="danger"
              plain
              @click="stopQaStream"
            >
              <el-icon><VideoPause /></el-icon>
              停止生成
            </el-button>
            <el-button
              v-else
              type="primary"
              :disabled="!qaInput.trim()"
              @click="sendQaQuestion"
            >
              <el-icon><Promotion /></el-icon>
              发送提问
            </el-button>
          </div>
        </div>
      </section>
    </div>

    <!-- ==================== TAB 2: Courseware Content Summary ==================== -->
    <div v-show="activeTab === 'summary'" class="summary-section">
      <div class="surface-card summary-toolbar">
        <div class="summary-form-grid">
          <div class="summary-field">
            <label class="field-label">按章节总结（可选）</label>
            <el-select
              v-model="summaryForm.chapter_id"
              placeholder="选择课程章节"
              clearable
              style="width: 100%"
              :disabled="summaryStreaming"
            >
              <el-option
                v-for="ch in flatChapters"
                :key="ch.id"
                :label="`${'— '.repeat(ch.depth)}${ch.title}`"
                :value="ch.id"
              />
            </el-select>
          </div>

          <div class="summary-field">
            <label class="field-label">指定教学资源（可选）</label>
            <el-select
              v-model="summaryForm.resource_id"
              placeholder="选择具体课件/讲义/讲稿"
              clearable
              style="width: 100%"
              :disabled="summaryStreaming"
            >
              <el-option
                v-for="res in filteredSummaryResources"
                :key="res.id"
                :label="`${res.title}（${getVectorStatusMeta(res.vector_status).label}）`"
                :value="res.id"
              />
            </el-select>
          </div>

          <div class="summary-field">
            <label class="field-label">总结侧重点（可选）</label>
            <el-input
              v-model="summaryForm.focus"
              placeholder="如：提炼核心公式、易错点与考前速记清单"
              :disabled="summaryStreaming"
            />
          </div>

          <div class="summary-btn-wrap">
            <el-button
              v-if="!summaryStreaming"
              type="primary"
              style="width: 100%"
              @click="startSummaryStream"
            >
              <el-icon><MagicStick /></el-icon>
              生成重点摘要
            </el-button>
            <el-button
              v-else
              type="danger"
              plain
              style="width: 100%"
              @click="stopSummaryStream"
            >
              <el-icon><VideoPause /></el-icon>
              停止生成
            </el-button>
          </div>
        </div>
      </div>

      <section class="surface-card summary-result-card" :class="{ 'border-beam-ai': summaryStreaming }">
        <span v-if="summaryStreaming" class="beam-ring" aria-hidden="true" />
        <div class="section-header">
          <div style="display: flex; align-items: center; gap: 10px">
            <h2 class="section-title">课件重点摘要结果</h2>
            <el-tag v-if="summaryStreaming" type="primary" size="small" effect="dark">生成中...</el-tag>
          </div>
          <div v-if="summaryContent" class="summary-ops">
            <el-button
              type="primary"
              size="small"
              :disabled="summaryStreaming"
              @click="openSaveNoteModal('ai_summary', summaryContent)"
            >
              <el-icon><Notebook /></el-icon>
              一键整理为笔记
            </el-button>
            <el-button size="small" plain @click="exportSummaryMd">
              <el-icon><Download /></el-icon>
              导出 .md
            </el-button>
            <el-button size="small" plain @click="printSummaryA4">
              <el-icon><Printer /></el-icon>
              A4 打印
            </el-button>
          </div>
        </div>

        <el-alert
          v-if="summaryError"
          type="error"
          show-icon
          :closable="true"
          style="margin-bottom: 12px"
          :title="summaryError"
          @close="summaryError = ''"
        />

        <div v-if="summaryContent" class="summary-output-box">
          <div class="md-body" v-html="renderMarkdown(summaryContent)" />
          <span v-if="summaryStreaming" class="stream-cursor" />

          <div v-if="summaryCitations.length" class="citations-box" style="margin-top: 16px">
            <div class="citations-label">
              <el-icon><Collection /></el-icon>
              摘要依据来源
            </div>
            <div class="citations-grid">
              <button
                v-for="(cit, cIdx) in summaryCitations"
                :key="`${cit.resource_id}-${cIdx}`"
                type="button"
                class="citation-card"
                @click="jumpToResource(cit.resource_id, cit.chapter_id)"
              >
                <el-icon class="cit-icon"><Document /></el-icon>
                <div class="cit-body">
                  <div class="cit-file">{{ cit.file_name || cit.title }}</div>
                  <div v-if="cit.page_or_section" class="cit-loc">{{ cit.page_or_section }}</div>
                </div>
                <el-icon class="cit-arrow"><ArrowRight /></el-icon>
              </button>
            </div>
          </div>
        </div>
        <el-empty
          v-else
          description="请选择上方章节或教学资源后点击「生成重点摘要」，支持一键沉淀为结构化课程笔记"
          :image-size="90"
        />
      </section>
    </div>

    <!-- ==================== TAB 3: My Course Notes ==================== -->
    <div v-show="activeTab === 'notes'" class="notes-layout">
      <!-- Left: Filter + Note List -->
      <aside class="surface-card notes-list-pane" v-loading="notesLoading">
        <div class="notes-list-head">
          <el-button type="primary" style="width: 100%" @click="startCreateManualNote">
            <el-icon><Plus /></el-icon>
            新建课程笔记
          </el-button>
        </div>

        <div class="notes-filters">
          <el-input
            v-model="noteFilters.keyword"
            placeholder="搜索笔记标题或正文"
            clearable
            size="small"
            @keyup.enter="loadNotes"
            @clear="loadNotes"
          />
          <div class="notes-filter-row">
            <el-select
              v-model="noteFilters.chapter_id"
              placeholder="按章节筛选"
              clearable
              size="small"
              style="flex: 1"
              @change="loadNotes"
            >
              <el-option
                v-for="ch in flatChapters"
                :key="ch.id"
                :label="ch.title"
                :value="ch.id"
              />
            </el-select>
            <el-select
              v-model="noteFilters.source_type"
              placeholder="来源"
              clearable
              size="small"
              style="width: 112px"
              @change="loadNotes"
            >
              <el-option label="手动笔记" value="manual" />
              <el-option label="课件总结" value="ai_summary" />
              <el-option label="AI 问答" value="ai_qa" />
            </el-select>
          </div>
        </div>

        <div v-if="notes.length" class="note-items-scroll">
          <div
            v-for="note in notes"
            :key="note.id"
            class="note-list-card"
            :class="{ 'is-active': activeNoteId === note.id && !creatingManualNote }"
            @click="selectNote(note)"
          >
            <div class="note-card-title">{{ note.title }}</div>
            <div class="note-card-tags">
              <el-tag :type="noteSourceTagType(note.source_type)" size="small" effect="light">
                {{ noteSourceLabel(note.source_type) }}
              </el-tag>
              <span v-if="note.chapter_title || getChapterTitle(note.chapter_id)" class="note-ch-pill">
                {{ note.chapter_title || getChapterTitle(note.chapter_id) }}
              </span>
            </div>
            <div class="note-card-time">{{ formatDateTime(note.updated_at || note.created_at) }}</div>
          </div>
        </div>
        <el-empty v-else description="暂无课程笔记，可新建或从 AI 问答/总结一键生成" :image-size="68" />
      </aside>

      <!-- Right: Markdown Note Editor & Preview Studio -->
      <section class="surface-card note-editor-pane">
        <template v-if="activeNoteId !== null || creatingManualNote">
          <div class="note-editor-topbar">
            <el-input
              v-model.trim="noteEditor.title"
              placeholder="请输入笔记标题..."
              class="note-title-input"
            />
            <el-select
              v-model="noteEditor.chapter_id"
              placeholder="关联章节（可选）"
              clearable
              style="width: 190px"
            >
              <el-option
                v-for="ch in flatChapters"
                :key="ch.id"
                :label="`${'— '.repeat(ch.depth)}${ch.title}`"
                :value="ch.id"
              />
            </el-select>
          </div>

          <div class="note-editor-toolbar">
            <el-radio-group v-model="noteViewMode" size="small">
              <el-radio-button value="split">分栏编辑预览</el-radio-button>
              <el-radio-button value="edit">纯编辑</el-radio-button>
              <el-radio-button value="preview">阅读预览</el-radio-button>
            </el-radio-group>

            <div class="note-toolbar-actions">
              <el-button type="primary" size="small" :loading="savingNote" @click="saveCurrentNote">
                <el-icon><Check /></el-icon>
                {{ creatingManualNote ? '创建笔记' : '保存修改' }}
              </el-button>
              <el-button size="small" plain @click="exportCurrentNoteMd">
                <el-icon><Download /></el-icon>
                导出 .md
              </el-button>
              <el-button size="small" plain @click="printCurrentNoteA4">
                <el-icon><Printer /></el-icon>
                A4 打印
              </el-button>
              <el-button
                v-if="!creatingManualNote && activeNoteId"
                size="small"
                type="danger"
                plain
                @click="handleDeleteActiveNote"
              >
                <el-icon><Delete /></el-icon>
                删除
              </el-button>
            </div>
          </div>

          <div class="note-workspace" :class="`mode-${noteViewMode}`">
            <div v-if="noteViewMode !== 'preview'" class="note-md-input-wrap">
              <el-input
                v-model="noteEditor.content_md"
                type="textarea"
                :rows="18"
                placeholder="支持标准 Markdown 语法（标题、列表、表格、代码块、引用等）..."
                class="note-textarea"
              />
            </div>
            <div v-if="noteViewMode !== 'edit'" class="note-md-preview-wrap">
              <div class="preview-pane-label">实时渲染预览</div>
              <div
                v-if="noteEditor.content_md"
                class="md-body"
                v-html="renderMarkdown(noteEditor.content_md)"
              />
              <div v-else class="preview-empty-hint">在左侧输入 Markdown 内容即可实时预览排版效果</div>
            </div>
          </div>
        </template>
        <el-empty v-else description="请在左侧选择一篇笔记阅读编辑，或点击「新建课程笔记」" :image-size="96" />
      </section>
    </div>

    <!-- Save From AI -> Note Modal -->
    <el-dialog
      v-model="saveNoteModal.visible"
      title="一键整理为课程笔记"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form label-position="top">
        <el-form-item label="笔记标题" required>
          <el-input v-model.trim="saveNoteModal.title" placeholder="请输入笔记标题" />
        </el-form-item>
        <el-form-item label="归档至章节（可选）">
          <el-select
            v-model="saveNoteModal.chapter_id"
            placeholder="选择归档章节"
            clearable
            style="width: 100%"
          >
            <el-option
              v-for="ch in flatChapters"
              :key="ch.id"
              :label="`${'— '.repeat(ch.depth)}${ch.title}`"
              :value="ch.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="笔记正文（Markdown，可先微调）">
          <el-input v-model="saveNoteModal.content_md" type="textarea" :rows="8" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="saveNoteModal.visible = false">取消</el-button>
        <el-button type="primary" :loading="saveNoteModal.submitting" @click="confirmSaveNoteFromAi">
          保存并查看笔记
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createAiSessionApi,
  createNoteFromAiApi,
  createStudyNoteApi,
  deleteAiSessionApi,
  deleteStudyNoteApi,
  listAiSessionMessagesApi,
  listAiSessionsApi,
  listStudyNotesApi,
  streamAiTutorQa,
  streamAiTutorSummarize,
  updateStudyNoteApi
} from '@/api/ai'
import { listCourseChaptersApi } from '@/api/course'
import { listCourseResourcesApi } from '@/api/resource'
import { useCourseContextStore } from '@/stores/courseContext'
import type {
  AiChatMessageItem,
  AiChatSessionItem,
  AiCitationItem,
  ChapterNode,
  CourseResource,
  StudyNoteItem,
  StudyNoteSourceType
} from '@/types'
import { formatDateTime, getVectorStatusMeta } from '@/utils/format'
import { downloadMarkdownFile, printMarkdownA4, renderMarkdown } from '@/utils/markdown'

const route = useRoute()
const router = useRouter()
const courseContext = useCourseContextStore()
const courseId = computed(() => Number(route.params.courseId))

const activeTab = ref<'qa' | 'summary' | 'notes'>('qa')

// Shared course chapters & resources
const chapters = ref<ChapterNode[]>([])
const courseResources = ref<CourseResource[]>([])

interface FlatCh {
  id: number
  title: string
  depth: number
}

const flatChapters = computed<FlatCh[]>(() => {
  const arr: FlatCh[] = []
  const walk = (nodes: ChapterNode[], depth: number) => {
    nodes.forEach((n) => {
      arr.push({ id: n.id, title: n.title, depth })
      if (n.children?.length) walk(n.children, depth + 1)
    })
  }
  walk(chapters.value, 0)
  return arr
})

function getChapterTitle(chapterId?: number | null): string {
  if (!chapterId) return ''
  return flatChapters.value.find((c) => c.id === chapterId)?.title || ''
}

// ==================== TAB 1: RAG Q&A ====================
const sessionsLoading = ref(false)
const messagesLoading = ref(false)
const sessions = ref<AiChatSessionItem[]>([])
const currentSessionId = ref<number | null>(null)
const messages = ref<AiChatMessageItem[]>([])
const qaInput = ref('')
const qaStreaming = ref(false)
const qaError = ref('')
const chatScrollRef = ref<HTMLElement | null>(null)
let qaAbortController: AbortController | null = null

const quickPrompts = [
  '请梳理本课程的核心知识体系与学习主线',
  '本课程最容易出错的重难点概念有哪些？',
  '请结合课程课件举例说明核心算法或原理的应用场景'
]

function getMsgCitations(msg: AiChatMessageItem): AiCitationItem[] {
  return msg.citations?.length ? msg.citations : msg.citations_json || []
}

function scrollChatBottom() {
  nextTick(() => {
    const el = chatScrollRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

async function loadSessions(autoSelectFirst = true) {
  if (!courseId.value) return
  sessionsLoading.value = true
  try {
    sessions.value = await listAiSessionsApi(courseId.value)
    if (autoSelectFirst) {
      if (currentSessionId.value && sessions.value.some((s) => s.id === currentSessionId.value)) {
        await selectSession(currentSessionId.value)
      } else if (sessions.value.length) {
        await selectSession(sessions.value[0].id)
      } else {
        currentSessionId.value = null
        messages.value = []
      }
    }
  } finally {
    sessionsLoading.value = false
  }
}

async function selectSession(sessionId: number) {
  currentSessionId.value = sessionId
  qaError.value = ''
  messagesLoading.value = true
  try {
    messages.value = await listAiSessionMessagesApi(sessionId)
    scrollChatBottom()
  } finally {
    messagesLoading.value = false
  }
}

async function handleCreateSession() {
  if (qaStreaming.value) stopQaStream()
  const created = await createAiSessionApi(courseId.value, { title: '新课程问答' })
  sessions.value = [created, ...sessions.value]
  currentSessionId.value = created.id
  messages.value = []
  qaError.value = ''
}

async function handleDeleteSession(sess: AiChatSessionItem) {
  try {
    await ElMessageBox.confirm(`确定删除会话「${sess.title || '新对话'}」吗？`, '删除会话', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteAiSessionApi(sess.id)
    sessions.value = sessions.value.filter((s) => s.id !== sess.id)
    if (currentSessionId.value === sess.id) {
      if (sessions.value.length) {
        await selectSession(sessions.value[0].id)
      } else {
        currentSessionId.value = null
        messages.value = []
      }
    }
    ElMessage.success('会话已删除')
  } catch {
    // cancelled
  }
}

function useQuickPrompt(text: string) {
  qaInput.value = text
  sendQaQuestion()
}

async function sendQaQuestion() {
  const question = qaInput.value.trim()
  if (!question || qaStreaming.value) return

  qaError.value = ''
  qaInput.value = ''

  // Ensure a session exists or let backend auto-create
  const userMsg: AiChatMessageItem = {
    id: -Date.now(),
    session_id: currentSessionId.value || 0,
    role: 'user',
    content: question
  }
  const assistantMsg: AiChatMessageItem = {
    id: -(Date.now() + 1),
    session_id: currentSessionId.value || 0,
    role: 'assistant',
    content: '',
    citations: []
  }
  messages.value.push(userMsg, assistantMsg)
  const assistantIndex = messages.value.length - 1
  scrollChatBottom()

  qaAbortController?.abort()
  qaAbortController = new AbortController()
  qaStreaming.value = true

  try {
    await streamAiTutorQa(
      {
        course_id: courseId.value,
        session_id: currentSessionId.value,
        question
      },
      {
        signal: qaAbortController.signal,
        onDelta: (chunk) => {
          messages.value[assistantIndex].content += chunk
          scrollChatBottom()
        },
        onCitations: (sources) => {
          messages.value[assistantIndex].citations = sources
          scrollChatBottom()
        },
        onDone: async (payload) => {
          qaStreaming.value = false
          if (payload.session_id) {
            currentSessionId.value = payload.session_id
          }
          if (payload.message_id) {
            messages.value[assistantIndex].id = payload.message_id
          }
          // Refresh sidebar session list silently so new title/order updates
          listAiSessionsApi(courseId.value)
            .then((list) => {
              sessions.value = list
            })
            .catch(() => {})
        },
        onError: (err) => {
          qaStreaming.value = false
          qaError.value = err.message || 'AI 知识库问答失败，请稍后重试'
          if (!messages.value[assistantIndex].content) {
            messages.value[assistantIndex].content = `> ⚠️ ${qaError.value}`
          }
        }
      }
    )
  } catch {
    // surfaced via onError
  } finally {
    qaStreaming.value = false
  }
}

function stopQaStream() {
  qaAbortController?.abort()
  qaStreaming.value = false
  ElMessage.info('已停止 AI 回答生成')
}

function jumpToResource(resourceId: number, chapterId?: number | null) {
  const query: Record<string, string> = { resourceId: String(resourceId) }
  if (chapterId) query.chapterId = String(chapterId)
  router.push({ path: `/student/courses/${courseId.value}/resources`, query })
}

// ==================== TAB 2: Courseware Summary ====================
const summaryForm = reactive({
  chapter_id: undefined as number | undefined,
  resource_id: undefined as number | undefined,
  focus: ''
})
const summaryStreaming = ref(false)
const summaryContent = ref('')
const summaryCitations = ref<AiCitationItem[]>([])
const summaryError = ref('')
let summaryAbortController: AbortController | null = null

const filteredSummaryResources = computed(() => {
  if (!summaryForm.chapter_id) return courseResources.value
  return courseResources.value.filter((r) => r.chapter_id === summaryForm.chapter_id)
})

watch(
  () => summaryForm.chapter_id,
  () => {
    if (
      summaryForm.resource_id &&
      !filteredSummaryResources.value.some((r) => r.id === summaryForm.resource_id)
    ) {
      summaryForm.resource_id = undefined
    }
  }
)

async function startSummaryStream() {
  if (!summaryForm.chapter_id && !summaryForm.resource_id) {
    ElMessage.warning('请至少选择一个课程章节或指定教学资源')
    return
  }

  summaryAbortController?.abort()
  summaryAbortController = new AbortController()
  summaryStreaming.value = true
  summaryContent.value = ''
  summaryCitations.value = []
  summaryError.value = ''

  try {
    await streamAiTutorSummarize(
      {
        course_id: courseId.value,
        chapter_id: summaryForm.chapter_id ?? null,
        resource_id: summaryForm.resource_id ?? null,
        focus_prompt: summaryForm.focus.trim() || undefined
      },
      {
        signal: summaryAbortController.signal,
        onDelta: (chunk) => {
          summaryContent.value += chunk
        },
        onCitations: (sources) => {
          summaryCitations.value = sources
        },
        onDone: () => {
          summaryStreaming.value = false
          ElMessage.success('课件重点摘要生成完成')
        },
        onError: (err) => {
          summaryStreaming.value = false
          summaryError.value = err.message || '课件内容总结失败，请稍后重试'
          ElMessage.error(summaryError.value)
        }
      }
    )
  } catch {
    // surfaced via onError
  } finally {
    summaryStreaming.value = false
  }
}

function stopSummaryStream() {
  summaryAbortController?.abort()
  summaryStreaming.value = false
  ElMessage.info('已停止摘要生成')
}

function getSummaryDefaultTitle(): string {
  if (summaryForm.resource_id) {
    const res = courseResources.value.find((r) => r.id === summaryForm.resource_id)
    if (res) return `${res.title} - 重点摘要`
  }
  if (summaryForm.chapter_id) {
    const ch = getChapterTitle(summaryForm.chapter_id)
    if (ch) return `${ch} - 章节重点总结`
  }
  return '课程课件重点摘要'
}

function exportSummaryMd() {
  downloadMarkdownFile(getSummaryDefaultTitle(), summaryContent.value)
}

function printSummaryA4() {
  printMarkdownA4(getSummaryDefaultTitle(), summaryContent.value, {
    courseTitle: courseContext.currentCourse?.title,
    chapterTitle: getChapterTitle(summaryForm.chapter_id),
    sourceLabel: '课件内容总结'
  })
}

// ==================== TAB 3: My Course Notes ====================
const notesLoading = ref(false)
const notes = ref<StudyNoteItem[]>([])
const activeNoteId = ref<number | null>(null)
const creatingManualNote = ref(false)
const savingNote = ref(false)
const noteViewMode = ref<'split' | 'edit' | 'preview'>('split')

const noteFilters = reactive({
  keyword: '',
  chapter_id: undefined as number | undefined,
  source_type: '' as StudyNoteSourceType | ''
})

const noteEditor = reactive({
  title: '',
  chapter_id: undefined as number | undefined,
  source_type: 'manual' as StudyNoteSourceType,
  content_md: ''
})

function noteSourceLabel(s?: StudyNoteSourceType | string) {
  if (s === 'ai_summary') return '课件总结'
  if (s === 'ai_qa') return 'AI 问答整理'
  return '手动笔记'
}

function noteSourceTagType(s?: StudyNoteSourceType | string): 'primary' | 'success' | 'warning' {
  if (s === 'ai_summary') return 'success'
  if (s === 'ai_qa') return 'warning'
  return 'primary'
}

async function loadNotes() {
  if (!courseId.value) return
  notesLoading.value = true
  try {
    notes.value = await listStudyNotesApi({
      course_id: courseId.value,
      chapter_id: noteFilters.chapter_id,
      source_type: noteFilters.source_type,
      keyword: noteFilters.keyword.trim() || undefined,
      page: 1,
      page_size: 100
    })
    if (!creatingManualNote.value) {
      const existing = notes.value.find((n) => n.id === activeNoteId.value)
      if (existing) {
        selectNote(existing)
      } else if (notes.value.length) {
        selectNote(notes.value[0])
      } else {
        activeNoteId.value = null
      }
    }
  } finally {
    notesLoading.value = false
  }
}

function selectNote(note: StudyNoteItem) {
  creatingManualNote.value = false
  activeNoteId.value = note.id
  noteEditor.title = note.title
  noteEditor.chapter_id = note.chapter_id ?? undefined
  noteEditor.source_type = note.source_type || 'manual'
  noteEditor.content_md = note.content_md || ''
}

function startCreateManualNote() {
  creatingManualNote.value = true
  activeNoteId.value = null
  noteEditor.title = ''
  noteEditor.chapter_id = noteFilters.chapter_id
  noteEditor.source_type = 'manual'
  noteEditor.content_md = '# 学习笔记\n\n## 核心要点\n- \n'
  noteViewMode.value = 'split'
}

async function saveCurrentNote() {
  if (!noteEditor.title.trim()) {
    ElMessage.warning('请填写笔记标题')
    return
  }
  savingNote.value = true
  try {
    if (creatingManualNote.value) {
      const created = await createStudyNoteApi({
        course_id: courseId.value,
        chapter_id: noteEditor.chapter_id ?? null,
        title: noteEditor.title.trim(),
        content_md: noteEditor.content_md
      })
      ElMessage.success('课程笔记创建成功')
      creatingManualNote.value = false
      activeNoteId.value = created.id
      await loadNotes()
    } else if (activeNoteId.value !== null) {
      await updateStudyNoteApi(activeNoteId.value, {
        chapter_id: noteEditor.chapter_id ?? null,
        title: noteEditor.title.trim(),
        content_md: noteEditor.content_md
      })
      ElMessage.success('笔记已保存')
      await loadNotes()
    }
  } finally {
    savingNote.value = false
  }
}

async function handleDeleteActiveNote() {
  if (!activeNoteId.value) return
  try {
    await ElMessageBox.confirm(`确定删除笔记「${noteEditor.title}」吗？`, '删除笔记', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteStudyNoteApi(activeNoteId.value)
    ElMessage.success('笔记已删除')
    activeNoteId.value = null
    await loadNotes()
  } catch {
    // cancelled
  }
}

function exportCurrentNoteMd() {
  downloadMarkdownFile(noteEditor.title || '课程学习笔记', noteEditor.content_md)
}

function printCurrentNoteA4() {
  printMarkdownA4(noteEditor.title || '课程学习笔记', noteEditor.content_md, {
    courseTitle: courseContext.currentCourse?.title,
    chapterTitle: getChapterTitle(noteEditor.chapter_id),
    sourceLabel: noteSourceLabel(noteEditor.source_type)
  })
}

function switchToNotesTab() {
  activeTab.value = 'notes'
  loadNotes()
}

// ==================== One-Click Save Note From AI ====================
const saveNoteModal = reactive({
  visible: false,
  submitting: false,
  source_type: 'ai_qa' as 'ai_qa' | 'ai_summary',
  title: '',
  chapter_id: undefined as number | undefined,
  content_md: '',
  message_id: undefined as number | undefined
})

function openSaveNoteModal(
  sourceType: 'ai_qa' | 'ai_summary',
  contentMd: string,
  messageId?: number
) {
  saveNoteModal.source_type = sourceType
  saveNoteModal.content_md = contentMd
  saveNoteModal.message_id = messageId
  saveNoteModal.chapter_id = sourceType === 'ai_summary' ? summaryForm.chapter_id : undefined
  saveNoteModal.title =
    sourceType === 'ai_summary'
      ? getSummaryDefaultTitle()
      : `AI 导学笔记 - ${courseContext.currentCourse?.title || '课程问答'}`
  saveNoteModal.visible = true
}

async function confirmSaveNoteFromAi() {
  if (!saveNoteModal.title.trim()) {
    ElMessage.warning('请输入笔记标题')
    return
  }
  saveNoteModal.submitting = true
  try {
    const created = await createNoteFromAiApi({
      course_id: courseId.value,
      chapter_id: saveNoteModal.chapter_id ?? null,
      source_type: saveNoteModal.source_type,
      title: saveNoteModal.title.trim(),
      content_md: saveNoteModal.content_md,
      message_id: saveNoteModal.message_id ?? null,
      session_id: saveNoteModal.source_type === 'ai_qa' ? currentSessionId.value : null
    })
    saveNoteModal.visible = false
    ElMessage.success('已一键整理并保存至「我的课程笔记」')
    activeNoteId.value = created.id
    creatingManualNote.value = false
    activeTab.value = 'notes'
    await loadNotes()
  } finally {
    saveNoteModal.submitting = false
  }
}

// ==================== Init & Course Switch ====================
async function initPage() {
  if (!courseId.value) return
  const [chTree, resList] = await Promise.all([
    listCourseChaptersApi(courseId.value).catch(() => [] as ChapterNode[]),
    listCourseResourcesApi(courseId.value, { page: 1, page_size: 100 }).catch(
      () => [] as CourseResource[]
    )
  ])
  chapters.value = chTree
  courseResources.value = resList
  await Promise.all([loadSessions(true), loadNotes()])
}

watch(courseId, () => {
  qaAbortController?.abort()
  summaryAbortController?.abort()
  currentSessionId.value = null
  messages.value = []
  summaryContent.value = ''
  summaryCitations.value = []
  activeNoteId.value = null
  initPage()
})

onMounted(() => {
  const tabParam = route.query.tab
  if (tabParam === 'summary' || tabParam === 'notes' || tabParam === 'qa') {
    activeTab.value = tabParam
  }
  initPage()
})

onBeforeUnmount(() => {
  qaAbortController?.abort()
  summaryAbortController?.abort()
})
</script>

<style scoped>
.subnav-tabs {
  display: inline-flex;
  gap: 6px;
  padding: 5px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  border-radius: 10px;
}

.subnav-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 15px;
  border: none;
  border-radius: 7px;
  background: transparent;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-secondary);
  cursor: pointer;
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

.tab-count {
  font-size: 11px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.22);
}

.subnav-item:not(.is-active) .tab-count {
  background: var(--navy-100);
  color: var(--navy-800);
}

/* TAB 1: Q&A Layout */
.qa-layout {
  display: grid;
  grid-template-columns: 268px minmax(0, 1fr);
  gap: 18px;
  align-items: stretch;
}

.session-pane {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 660px;
}

.session-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 11px;
  border-radius: 8px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: all 0.15s ease;
}

.session-item:hover {
  background: var(--navy-50);
  border-color: var(--border-color);
}

.session-item.is-active {
  background: var(--navy-100);
  border-color: var(--navy-600);
}

.session-info {
  min-width: 0;
  flex: 1;
}

.session-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.session-time {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 2px;
}

.session-del-btn {
  opacity: 0.65;
  flex-shrink: 0;
}

.session-del-btn:hover {
  opacity: 1;
}

.chat-pane {
  display: flex;
  flex-direction: column;
  height: 660px;
  padding: 16px 20px;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 6px 4px 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.msg-row {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.msg-row.is-user {
  flex-direction: row-reverse;
}

.msg-avatar {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}

.msg-row.is-user .msg-avatar {
  background: var(--navy-800);
  color: #ffffff;
}

.msg-row.is-assistant .msg-avatar {
  background: var(--navy-100);
  color: var(--navy-800);
}

.msg-bubble {
  max-width: 82%;
  padding: 12px 16px;
  border-radius: 10px;
}

.msg-row.is-user .msg-bubble {
  background: var(--navy-800);
  color: #ffffff;
}

.msg-row.is-assistant .msg-bubble {
  background: #fafcff;
  border: 1px solid var(--border-color);
  flex: 1;
  max-width: 88%;
}

.user-msg-text {
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.citations-box {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-color);
}

.citations-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--navy-800);
  margin-bottom: 8px;
}

.citations-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.citation-card {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 11px;
  border: 1px solid #cbd5e1;
  border-radius: 7px;
  background: #ffffff;
  text-align: left;
  cursor: pointer;
  transition: all 0.15s ease;
  max-width: 280px;
}

.citation-card:hover {
  border-color: var(--navy-700);
  background: var(--navy-50);
}

.cit-icon {
  color: var(--navy-700);
  flex-shrink: 0;
}

.cit-body {
  min-width: 0;
}

.cit-file {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--navy-800);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cit-loc {
  font-size: 11px;
  color: var(--text-muted);
}

.cit-arrow {
  font-size: 12px;
  color: var(--text-muted);
  flex-shrink: 0;
}

.msg-footer-ops {
  margin-top: 10px;
  display: flex;
  justify-content: flex-end;
}

.chat-welcome {
  margin: auto;
  text-align: center;
  max-width: 560px;
  padding: 24px 16px;
}

.welcome-icon {
  width: 58px;
  height: 58px;
  border-radius: 14px;
  background: var(--navy-100);
  color: var(--navy-800);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
}

.chat-welcome h3 {
  margin: 0 0 8px;
  font-size: 18px;
  color: var(--navy-800);
}

.chat-welcome p {
  margin: 0 0 18px;
  font-size: 13.5px;
  color: var(--text-secondary);
  line-height: 1.65;
}

.quick-prompts {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.prompt-chip {
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: #ffffff;
  color: var(--navy-800);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.prompt-chip:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.chat-composer {
  padding-top: 12px;
  border-top: 1px solid var(--border-light);
  display: flex;
  gap: 10px;
  align-items: flex-end;
}

.composer-actions {
  flex-shrink: 0;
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

/* TAB 2: Summary */
.summary-section {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.summary-toolbar {
  padding: 16px 20px;
}

.summary-form-grid {
  display: grid;
  grid-template-columns: 1fr 1.2fr 1.2fr 150px;
  gap: 14px;
  align-items: end;
}

.field-label {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 6px;
}

.summary-result-card {
  min-height: 440px;
}

.summary-ops {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.summary-output-box {
  padding: 16px 18px;
  border-radius: 8px;
  background: #fafcff;
  border: 1px solid var(--border-color);
}

/* TAB 3: Notes */
.notes-layout {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 18px;
  align-items: stretch;
}

.notes-list-pane {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 640px;
  max-height: 760px;
}

.notes-filters {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.notes-filter-row {
  display: flex;
  gap: 8px;
}

.note-items-scroll {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.note-list-card {
  padding: 11px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #ffffff;
  cursor: pointer;
  transition: all 0.15s ease;
}

.note-list-card:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.note-list-card.is-active {
  border-color: var(--navy-800);
  background: var(--navy-100);
  box-shadow: inset 3px 0 0 var(--navy-800);
}

.note-card-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.note-card-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.note-ch-pill {
  font-size: 11px;
  color: var(--text-secondary);
  background: #f1f5f9;
  padding: 1px 6px;
  border-radius: 4px;
}

.note-card-time {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 6px;
}

.note-editor-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 640px;
}

.note-editor-topbar {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.note-title-input {
  flex: 1;
  min-width: 220px;
}

.note-editor-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-light);
}

.note-toolbar-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.note-workspace {
  flex: 1;
  display: grid;
  gap: 14px;
  min-height: 460px;
}

.note-workspace.mode-split {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.note-workspace.mode-edit,
.note-workspace.mode-preview {
  grid-template-columns: 1fr;
}

.note-md-preview-wrap {
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 14px 16px;
  background: #fafcff;
  overflow-y: auto;
  max-height: 540px;
}

.preview-pane-label {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--text-muted);
  text-transform: uppercase;
  margin-bottom: 10px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--border-light);
}

.preview-empty-hint {
  font-size: 13px;
  color: var(--text-muted);
  padding: 20px 0;
}

@media (max-width: 1100px) {
  .qa-layout,
  .notes-layout,
  .summary-form-grid,
  .note-workspace.mode-split {
    grid-template-columns: 1fr;
  }
  .session-pane {
    height: auto;
    max-height: 280px;
  }
}
</style>
