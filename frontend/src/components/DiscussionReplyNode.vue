<template>
  <div class="reply-node" :class="{ 'is-nested': depth > 0 }">
    <div class="reply-card-inner">
      <div class="reply-head">
        <div class="reply-author">
          <strong>{{ node.author_name }}</strong>
          <el-tag
            v-if="node.author_role === 'teacher'"
            type="warning"
            size="small"
            :effect="depth === 0 ? 'dark' : 'light'"
          >
            {{ depth === 0 ? '任课教师' : '教师' }}
          </el-tag>
          <span v-if="node.parent_author_name" class="reply-to">
            回复 @{{ node.parent_author_name }}
          </span>
          <span class="time-sub">{{ formatDateTime(node.created_at) }}</span>
        </div>
        <div class="reply-ops">
          <el-button link type="primary" size="small" @click="toggleInlineReply">
            {{ isReplyingHere ? '取消回复' : '回复' }}
          </el-button>
          <el-button
            v-if="canManage || node.author_id === currentUserId"
            link
            type="danger"
            size="small"
            @click="emit('delete-reply', node.id)"
          >
            删除
          </el-button>
        </div>
      </div>

      <div class="reply-body">{{ node.content }}</div>

      <!-- Inline Reply Composer targeting THIS specific comment -->
      <div v-if="isReplyingHere" class="inline-composer">
        <el-input
          v-model="inlineContent"
          type="textarea"
          :rows="2"
          :placeholder="`回复 @${node.author_name}...`"
          size="small"
        />
        <div class="inline-composer-actions">
          <el-button size="small" @click="cancelInlineReply">取消</el-button>
          <el-button
            size="small"
            type="primary"
            :loading="sending"
            @click="submitInlineReply"
          >
            发送回复
          </el-button>
        </div>
      </div>

      <!-- Expand / Collapse Multi-level Children Toggle -->
      <div v-if="node.children && node.children.length > 0" class="children-toggle-row">
        <button type="button" class="toggle-children-btn" @click="expanded = !expanded">
          <el-icon><component :is="expanded ? 'ArrowUp' : 'ArrowDown'" /></el-icon>
          <span>
            {{ expanded ? '收起回复' : `展开 ${totalDescendantCount} 条回复` }}
          </span>
        </button>
      </div>
    </div>

    <!-- Recursive Multi-level Children -->
    <div
      v-if="node.children && node.children.length > 0 && expanded"
      class="children-branch"
      :class="{ 'cap-indent': depth >= 3 }"
    >
      <DiscussionReplyNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        :depth="depth + 1"
        :can-manage="canManage"
        :current-user-id="currentUserId"
        :active-reply-id="activeReplyId"
        :sending="sending"
        @set-active-reply="(id) => emit('set-active-reply', id)"
        @submit-reply="(payload) => emit('submit-reply', payload)"
        @delete-reply="(id) => emit('delete-reply', id)"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { DiscussionReplyItem } from '@/types'
import { formatDateTime } from '@/utils/format'

defineOptions({ name: 'DiscussionReplyNode' })

const props = defineProps<{
  node: DiscussionReplyItem
  depth: number
  canManage: boolean
  currentUserId?: number
  activeReplyId: number | null
  sending: boolean
}>()

const emit = defineEmits<{
  (e: 'set-active-reply', id: number | null): void
  (e: 'submit-reply', payload: { parentId: number; content: string }): void
  (e: 'delete-reply', id: number): void
}>()

// Expand top-level direct replies by default; deeper levels expand on click (or auto-expand when new child arrives)
const expanded = ref(props.depth === 0)
const inlineContent = ref('')

const isReplyingHere = computed(() => props.activeReplyId === props.node.id)

const totalDescendantCount = computed(() => {
  if (typeof props.node.descendant_count === 'number') {
    return props.node.descendant_count
  }
  const countAll = (items: DiscussionReplyItem[]): number =>
    items.reduce((acc, item) => acc + 1 + countAll(item.children || []), 0)
  return countAll(props.node.children || [])
})

watch(
  () => props.node.children?.length,
  (newLen, oldLen) => {
    if (newLen && oldLen !== undefined && newLen > oldLen) {
      expanded.value = true
    }
  }
)

function toggleInlineReply() {
  if (isReplyingHere.value) {
    emit('set-active-reply', null)
  } else {
    inlineContent.value = ''
    emit('set-active-reply', props.node.id)
  }
}

function cancelInlineReply() {
  inlineContent.value = ''
  emit('set-active-reply', null)
}

function submitInlineReply() {
  const txt = inlineContent.value.trim()
  if (!txt) {
    ElMessage.warning('请输入回复内容')
    return
  }
  expanded.value = true
  emit('submit-reply', { parentId: props.node.id, content: txt })
  inlineContent.value = ''
}
</script>

<style scoped>
.reply-node {
  display: flex;
  flex-direction: column;
}

.reply-card-inner {
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #ffffff;
}

.reply-node.is-nested > .reply-card-inner {
  background: #f8fafc;
  border-color: #e2e8f0;
  padding: 10px 12px;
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
  font-weight: 500;
}

.time-sub {
  font-size: 12px;
  color: var(--text-muted);
}

.reply-ops {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.reply-body {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--text-primary);
  white-space: pre-wrap;
  word-break: break-word;
}

.inline-composer {
  margin-top: 10px;
  padding: 10px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 6px;
}

.inline-composer-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}

.children-toggle-row {
  margin-top: 8px;
}

.toggle-children-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--navy-700);
  cursor: pointer;
}

.toggle-children-btn:hover {
  background: #eaf0f8;
}

.children-branch {
  margin-top: 8px;
  margin-left: 14px;
  padding-left: 12px;
  border-left: 2px solid #cbd5e1;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.children-branch.cap-indent {
  margin-left: 6px;
  padding-left: 8px;
}
</style>
