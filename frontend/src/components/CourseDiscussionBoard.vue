<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">{{ canManage ? '课程讨论管理' : '课程主题讨论' }}</h1>
        <p class="page-subtitle">
          {{
            canManage
              ? '与学生围绕课程重难点开展主题交流与楼中楼回复，支持精华置顶、修改与删除管理'
              : '发布学习疑问或心得，与任课教师及同学开展楼层互动交流'
          }}
        </p>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadTopics">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreateDialog">
          <el-icon><EditPen /></el-icon>
          发布新主题
        </el-button>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="surface-card filter-card">
      <div class="filter-row">
        <el-select
          v-model="filterChapterId"
          placeholder="按章节筛选"
          clearable
          style="width: 220px"
          @change="handleSearch"
        >
          <el-option v-for="ch in flatChapters" :key="ch.id" :label="ch.label" :value="ch.id" />
        </el-select>
        <el-input
          v-model="filterKeyword"
          placeholder="搜索主题标题或内容关键词"
          clearable
          style="width: 260px"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" plain @click="handleSearch">搜索</el-button>
      </div>
    </div>

    <!-- Topic List -->
    <div class="surface-card">
      <div v-if="topics.length" class="topic-list">
        <div
          v-for="t in topics"
          :key="t.id"
          class="topic-card"
          :class="{ 'is-pinned': t.is_pinned }"
          @click="openTopicDrawer(t.id)"
        >
          <div class="topic-main">
            <div class="topic-top">
              <el-tag v-if="t.is_pinned" type="danger" effect="dark" size="small">置顶精华</el-tag>
              <el-tag v-if="t.chapter_title" size="small" effect="plain">{{ t.chapter_title }}</el-tag>
              <el-tag
                :type="t.author_role === 'teacher' ? 'warning' : 'info'"
                size="small"
                effect="light"
              >
                {{ t.author_role === 'teacher' ? '任课教师' : '学生' }} · {{ t.author_name }}
              </el-tag>
            </div>
            <div class="topic-title">{{ t.title }}</div>
            <p class="topic-preview">{{ t.content }}</p>
            <div class="topic-meta">
              <span>发布于 {{ formatDateTime(t.created_at) }}</span>
              <span>最后活跃 {{ formatDateTime(t.updated_at) }}</span>
              <span class="reply-count">
                <el-icon><ChatDotRound /></el-icon>
                {{ t.reply_count }} 条回复
              </span>
            </div>
          </div>

          <div class="topic-actions" v-if="canManage" @click.stop>
            <el-button size="small" plain @click="togglePin(t)">
              {{ t.is_pinned ? '取消置顶' : '置顶' }}
            </el-button>
            <el-button size="small" plain @click="openEditDialog(t)">编辑</el-button>
            <el-button size="small" plain type="danger" @click="handleDeleteTopic(t)">删除</el-button>
          </div>
        </div>
      </div>

      <el-empty v-else description="当前课程暂无讨论主题，快来发布第一个话题吧！">
        <el-button type="primary" @click="openCreateDialog">发布新主题</el-button>
      </el-empty>

      <div v-if="total > pageSize" class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadTopics"
        />
      </div>
    </div>

    <!-- Create / Edit Topic Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingTopicId ? '编辑讨论主题' : '发布新讨论主题'"
      width="580px"
      :close-on-click-modal="false"
    >
      <el-form ref="topicFormRef" :model="topicForm" :rules="topicRules" label-position="top">
        <el-form-item label="主题标题" prop="title">
          <el-input v-model="topicForm.title" placeholder="简洁概括您的讨论主题或疑问" maxlength="200" />
        </el-form-item>
        <el-form-item label="关联章节（可选）">
          <el-select v-model="topicForm.chapter_id" clearable placeholder="选择关联章节" style="width: 100%">
            <el-option v-for="ch in flatChapters" :key="ch.id" :label="ch.label" :value="ch.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="主题内容" prop="content">
          <el-input
            v-model="topicForm.content"
            type="textarea"
            :rows="6"
            placeholder="详细描述问题背景、代码片段或讨论观点..."
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingTopic" @click="submitTopic">
          {{ editingTopicId ? '保存修改' : '发布主题' }}
        </el-button>
      </template>
    </el-dialog>

    <!-- Topic Detail & Nested Replies Drawer -->
    <el-drawer
      v-model="drawerVisible"
      :title="activeTopic?.title || '讨论详情'"
      size="620px"
      destroy-on-close
    >
      <div v-loading="drawerLoading" class="drawer-body" v-if="activeTopic">
        <div class="detail-topic-box">
          <div class="detail-meta-row">
            <el-tag v-if="activeTopic.is_pinned" type="danger" effect="dark" size="small">置顶精华</el-tag>
            <el-tag
              :type="activeTopic.author_role === 'teacher' ? 'warning' : 'primary'"
              size="small"
              effect="light"
            >
              {{ activeTopic.author_role === 'teacher' ? '教师' : '学生' }} · {{ activeTopic.author_name }}
            </el-tag>
            <el-tag v-if="activeTopic.chapter_title" size="small" effect="plain">
              {{ activeTopic.chapter_title }}
            </el-tag>
            <span class="time-sub">{{ formatDateTime(activeTopic.created_at) }}</span>
          </div>
          <div class="detail-content">{{ activeTopic.content }}</div>
        </div>

        <div class="replies-section">
          <div class="replies-header">
            <span>全部回复（{{ activeTopic.reply_count }}）</span>
          </div>

          <div v-if="activeTopic.replies.length" class="reply-thread-list">
            <div v-for="rep in activeTopic.replies" :key="rep.id" class="reply-card">
              <div class="reply-head">
                <div class="reply-author">
                  <strong>{{ rep.author_name }}</strong>
                  <el-tag
                    v-if="rep.author_role === 'teacher'"
                    type="warning"
                    size="small"
                    effect="dark"
                  >
                    任课教师
                  </el-tag>
                  <span class="time-sub">{{ formatDateTime(rep.created_at) }}</span>
                </div>
                <div class="reply-ops">
                  <el-button link type="primary" size="small" @click="setReplyTarget(rep)">
                    回复
                  </el-button>
                  <el-button
                    v-if="canManage || rep.author_id === auth.user?.id"
                    link
                    type="danger"
                    size="small"
                    @click="handleDeleteReply(rep.id)"
                  >
                    删除
                  </el-button>
                </div>
              </div>
              <div class="reply-body">{{ rep.content }}</div>

              <!-- Nested Children Replies -->
              <div v-if="rep.children?.length" class="nested-replies">
                <div v-for="child in rep.children" :key="child.id" class="nested-item">
                  <div class="reply-head">
                    <div class="reply-author">
                      <strong>{{ child.author_name }}</strong>
                      <el-tag
                        v-if="child.author_role === 'teacher'"
                        type="warning"
                        size="small"
                        effect="light"
                      >
                        教师
                      </el-tag>
                      <span v-if="child.parent_author_name" class="reply-to">
                        回复 @{{ child.parent_author_name }}
                      </span>
                      <span class="time-sub">{{ formatDateTime(child.created_at) }}</span>
                    </div>
                    <div class="reply-ops">
                      <el-button link type="primary" size="small" @click="setReplyTarget(child)">
                        回复
                      </el-button>
                      <el-button
                        v-if="canManage || child.author_id === auth.user?.id"
                        link
                        type="danger"
                        size="small"
                        @click="handleDeleteReply(child.id)"
                      >
                        删除
                      </el-button>
                    </div>
                  </div>
                  <div class="reply-body">{{ child.content }}</div>
                </div>
              </div>
            </div>
          </div>
          <el-empty v-else description="暂无回复，发表第一条见解吧" :image-size="68" />
        </div>

        <!-- Reply Composer -->
        <div ref="composerRef" class="reply-composer">
          <div v-if="replyTarget" class="reply-target-bar">
            <span>正在回复 <strong>@{{ replyTarget.author_name }}</strong></span>
            <el-button link type="info" size="small" @click="replyTarget = null">取消引用</el-button>
          </div>
          <el-input
            ref="replyInputRef"
            v-model="replyContent"
            type="textarea"
            :rows="3"
            :placeholder="replyTarget ? `回复 @${replyTarget.author_name}...` : '输入您的回复内容...'"
          />
          <div class="composer-footer">
            <el-button type="primary" :loading="sendingReply" @click="submitReply">
              发送回复
            </el-button>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { listCourseChaptersApi } from '@/api/course'
import {
  createReplyApi,
  createTopicApi,
  deleteReplyApi,
  deleteTopicApi,
  getCourseTopicsApi,
  getTopicDetailApi,
  updateTopicApi
} from '@/api/discussion'
import { useAuthStore } from '@/stores/auth'
import type {
  ChapterNode,
  DiscussionReplyItem,
  DiscussionTopicDetail,
  DiscussionTopicItem
} from '@/types'
import { formatDateTime } from '@/utils/format'

defineProps<{ canManage: boolean }>()

const route = useRoute()
const auth = useAuthStore()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const topics = ref<DiscussionTopicItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const filterChapterId = ref<number | undefined>(undefined)
const filterKeyword = ref('')
const chaptersTree = ref<ChapterNode[]>([])

const flatChapters = computed(() => {
  const list: Array<{ id: number; label: string }> = []
  const walk = (nodes: ChapterNode[], depth = 0) => {
    for (const n of nodes) {
      list.push({ id: n.id, label: `${depth > 0 ? '└─ ' : ''}${n.title}` })
      if (n.children?.length) walk(n.children, depth + 1)
    }
  }
  walk(chaptersTree.value)
  return list
})

const dialogVisible = ref(false)
const editingTopicId = ref<number | null>(null)
const savingTopic = ref(false)
const topicFormRef = ref<FormInstance>()
const topicForm = reactive({
  title: '',
  chapter_id: null as number | null,
  content: ''
})
const topicRules: FormRules = {
  title: [{ required: true, message: '请输入主题标题', trigger: 'blur' }],
  content: [{ required: true, message: '请输入主题正文内容', trigger: 'blur' }]
}

const drawerVisible = ref(false)
const drawerLoading = ref(false)
const activeTopic = ref<DiscussionTopicDetail | null>(null)
const replyTarget = ref<DiscussionReplyItem | null>(null)
const replyContent = ref('')
const sendingReply = ref(false)
const composerRef = ref<HTMLElement | null>(null)
const replyInputRef = ref<{ focus?: () => void } | null>(null)

async function loadChapters() {
  if (!courseId.value) return
  try {
    chaptersTree.value = (await listCourseChaptersApi(courseId.value)) || []
  } catch {
    // handled
  }
}

async function loadTopics() {
  if (!courseId.value) return
  loading.value = true
  try {
    const res = await getCourseTopicsApi(courseId.value, {
      chapter_id: filterChapterId.value,
      keyword: filterKeyword.value.trim() || undefined,
      page: page.value,
      page_size: pageSize
    })
    topics.value = res.items || []
    total.value = res.total || 0
  } catch {
    // handled
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  loadTopics()
}

function openCreateDialog() {
  editingTopicId.value = null
  topicForm.title = ''
  topicForm.chapter_id = null
  topicForm.content = ''
  dialogVisible.value = true
}

function openEditDialog(t: DiscussionTopicItem) {
  editingTopicId.value = t.id
  topicForm.title = t.title
  topicForm.chapter_id = t.chapter_id ?? null
  topicForm.content = t.content
  dialogVisible.value = true
}

async function submitTopic() {
  const valid = await topicFormRef.value?.validate().catch(() => false)
  if (!valid) return
  savingTopic.value = true
  try {
    if (editingTopicId.value) {
      await updateTopicApi(editingTopicId.value, {
        title: topicForm.title.trim(),
        chapter_id: topicForm.chapter_id,
        content: topicForm.content.trim()
      })
      ElMessage.success('讨论主题已更新')
    } else {
      await createTopicApi(courseId.value, {
        title: topicForm.title.trim(),
        chapter_id: topicForm.chapter_id,
        content: topicForm.content.trim()
      })
      ElMessage.success('讨论主题发布成功')
    }
    dialogVisible.value = false
    await loadTopics()
  } finally {
    savingTopic.value = false
  }
}

async function togglePin(t: DiscussionTopicItem) {
  await updateTopicApi(t.id, { is_pinned: !t.is_pinned })
  ElMessage.success(t.is_pinned ? '已取消置顶' : '已设为置顶精华')
  await loadTopics()
}

async function handleDeleteTopic(t: DiscussionTopicItem) {
  try {
    await ElMessageBox.confirm(`确定删除讨论主题「${t.title}」及其全部回复吗？`, '确认删除', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消'
    })
    await deleteTopicApi(t.id)
    ElMessage.success('主题已删除')
    if (activeTopic.value?.id === t.id) drawerVisible.value = false
    await loadTopics()
  } catch {
    // cancelled
  }
}

async function openTopicDrawer(topicId: number) {
  drawerVisible.value = true
  drawerLoading.value = true
  replyTarget.value = null
  replyContent.value = ''
  try {
    activeTopic.value = await getTopicDetailApi(topicId)
  } finally {
    drawerLoading.value = false
  }
}

function setReplyTarget(rep: DiscussionReplyItem) {
  replyTarget.value = rep
  nextTick(() => {
    composerRef.value?.scrollIntoView({ behavior: 'smooth', block: 'end' })
    replyInputRef.value?.focus?.()
  })
}

async function submitReply() {
  if (!activeTopic.value) return
  if (!replyContent.value.trim()) {
    ElMessage.warning('请输入回复内容')
    return
  }
  sendingReply.value = true
  try {
    activeTopic.value = await createReplyApi(activeTopic.value.id, {
      parent_reply_id: replyTarget.value?.id ?? null,
      content: replyContent.value.trim()
    })
    replyContent.value = ''
    replyTarget.value = null
    ElMessage.success('回复已发送')
    await loadTopics()
  } finally {
    sendingReply.value = false
  }
}

async function handleDeleteReply(replyId: number) {
  if (!activeTopic.value) return
  try {
    await ElMessageBox.confirm('确定删除这条回复吗？', '删除回复', { type: 'warning' })
    await deleteReplyApi(replyId)
    ElMessage.success('回复已删除')
    activeTopic.value = await getTopicDetailApi(activeTopic.value.id)
    await loadTopics()
  } catch {
    // cancelled
  }
}

watch(courseId, () => {
  loadChapters()
  loadTopics()
})

onMounted(() => {
  loadChapters()
  loadTopics()
})
</script>

<style scoped>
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

.topic-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.topic-card {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding: 16px 18px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: #ffffff;
  cursor: pointer;
  transition: all 0.15s ease;
}

.topic-card:hover {
  border-color: var(--navy-600);
  box-shadow: 0 3px 10px rgba(27, 54, 93, 0.06);
}

.topic-card.is-pinned {
  border-color: #fed7aa;
  background: #fffcf7;
}

.topic-main {
  flex: 1;
  min-width: 0;
}

.topic-top {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.topic-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.topic-preview {
  margin: 0 0 10px;
  font-size: 13.5px;
  color: var(--text-secondary);
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.topic-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 12px;
  color: var(--text-muted);
}

.reply-count {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-weight: 600;
  color: var(--navy-800);
}

.topic-actions {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.detail-topic-box {
  padding: 16px;
  border-radius: 10px;
  background: var(--navy-50);
  border: 1px solid var(--border-color);
}

.detail-meta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.time-sub {
  font-size: 12px;
  color: var(--text-muted);
}

.detail-content {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text-primary);
  white-space: pre-wrap;
}

.replies-header {
  font-size: 14px;
  font-weight: 700;
  color: var(--navy-800);
  margin-bottom: 10px;
}

.reply-thread-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.reply-card {
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #ffffff;
}

.reply-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.reply-author {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 13px;
}

.reply-to {
  font-size: 12px;
  color: var(--accent-blue);
}

.reply-body {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--text-primary);
  white-space: pre-wrap;
}

.nested-replies {
  margin-top: 10px;
  padding-left: 14px;
  border-left: 2px solid #dbeafe;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.nested-item {
  padding: 8px 10px;
  border-radius: 6px;
  background: #f8fafc;
}

.reply-composer {
  padding-top: 14px;
  border-top: 1px solid var(--border-light);
}

.reply-target-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 10px;
  background: #eff6ff;
  border-radius: 6px;
  font-size: 12.5px;
  color: var(--navy-800);
  margin-bottom: 8px;
}

.composer-footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}
</style>
