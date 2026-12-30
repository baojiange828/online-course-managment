<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">课程教学资源学习</h1>
        <p class="page-subtitle">在线预览 PDF 课件、分段播放音视频并自动保存学习断点与完成进度</p>
      </div>
      <div class="course-progress-pill" v-if="totalResourceCount > 0">
        <span>本课学习进度：</span>
        <strong>{{ completedResourceCount }} / {{ totalResourceCount }}</strong>
        <el-progress
          :percentage="overallPercent"
          :stroke-width="8"
          style="width: 130px"
          color="#1b365d"
        />
      </div>
    </div>

    <div class="learn-layout">
      <!-- Left: Chapter & Resource Directory -->
      <aside class="surface-card directory-pane" v-loading="loading">
        <div class="section-header">
          <h2 class="section-title">课程章节目录</h2>
          <div class="dir-head-actions">
            <el-button
              v-if="flatChapters.length"
              link
              type="info"
              size="small"
              @click="toggleAllChapters"
            >
              {{ isAllCollapsed ? '全部展开' : '全部收起' }}
            </el-button>
            <el-button link type="primary" size="small" @click="loadCourseTree">刷新</el-button>
          </div>
        </div>

        <div v-if="flatChapters.length || uncategorizedResources.length" class="dir-scroll">
          <div
            v-for="item in visibleChapters"
            :key="item.node.id"
            class="dir-chapter"
            :style="{ paddingLeft: `${item.depth * 14}px` }"
          >
            <div
              class="dir-chapter-head is-clickable"
              :title="isCollapsed(item.node.id) ? '点击展开本章节' : '点击收起本章节'"
              @click="toggleChapterCollapse(item.node.id)"
            >
              <el-icon class="dir-collapse-icon">
                <ArrowRight v-if="isCollapsed(item.node.id)" />
                <ArrowDown v-else />
              </el-icon>
              <span class="dir-chapter-title">{{ item.node.title }}</span>
              <span v-if="item.node.week_no" class="dir-week">第{{ item.node.week_no }}周</span>
            </div>

            <template v-if="!isCollapsed(item.node.id)">
              <div v-if="item.node.knowledge_points?.length" class="dir-kps">
                <span v-for="kp in item.node.knowledge_points" :key="kp.id" class="dir-kp-tag">
                  {{ kp.name }}
                </span>
              </div>

              <div v-if="item.node.resources?.length" class="dir-res-list">
                <div
                  v-for="res in item.node.resources"
                  :key="res.id"
                  class="dir-res-item"
                  :class="{
                    'is-active': selectedResource?.id === res.id,
                    'is-completed': res.progress?.is_completed
                  }"
                  @click="selectResource(res)"
                >
                  <el-icon class="res-status-icon">
                    <CircleCheckFilled v-if="res.progress?.is_completed" color="#16a34a" />
                    <VideoPlay v-else-if="isVideoResource(res.resource_type, res.file_name, res.mime_type)" />
                    <Headset v-else-if="isAudioResource(res.resource_type, res.file_name, res.mime_type)" />
                    <Document v-else />
                  </el-icon>
                  <div class="dir-res-body">
                    <div class="dir-res-title">{{ res.title }}</div>
                    <div class="dir-res-meta">
                      <span>{{ getResourceTypeLabel(res.resource_type) }}</span>
                      <span v-if="(res.progress?.last_position_sec || 0) > 0">
                        · 断点 {{ formatDuration(res.progress?.last_position_sec) }}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
              <div v-else-if="!item.node.children?.length" class="dir-empty-sub">本章节暂无教学资源</div>
            </template>
          </div>

          <!-- Uncategorized resources -->
          <div v-if="uncategorizedResources.length" class="dir-chapter">
            <div class="dir-chapter-head">
              <span class="dir-chapter-title">其他未归类课程资源</span>
            </div>
            <div class="dir-res-list">
              <div
                v-for="res in uncategorizedResources"
                :key="res.id"
                class="dir-res-item"
                :class="{
                  'is-active': selectedResource?.id === res.id,
                  'is-completed': res.progress?.is_completed
                }"
                @click="selectResource(res)"
              >
                <el-icon class="res-status-icon">
                  <CircleCheckFilled v-if="res.progress?.is_completed" color="#16a34a" />
                  <Document v-else />
                </el-icon>
                <div class="dir-res-body">
                  <div class="dir-res-title">{{ res.title }}</div>
                  <div class="dir-res-meta">{{ getResourceTypeLabel(res.resource_type) }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <el-empty v-else description="教师暂未上传课程章节或教学资源" />
      </aside>

      <!-- Right: Resource Viewer & Progress Controls -->
      <section class="surface-card viewer-pane">
        <template v-if="selectedResource">
          <div class="viewer-header">
            <div class="viewer-title-block">
              <div class="viewer-tags">
                <el-tag size="small" effect="plain">
                  {{ getResourceTypeLabel(selectedResource.resource_type) }}
                </el-tag>
                <el-tag
                  :type="selectedResource.progress?.is_completed ? 'success' : 'info'"
                  size="small"
                >
                  {{ selectedResource.progress?.is_completed ? '已学完' : '学习中' }}
                </el-tag>
                <span class="file-meta-text">
                  {{ selectedResource.file_name }}
                  <template v-if="selectedResource.file_size">
                    ({{ formatFileSize(selectedResource.file_size) }})
                  </template>
                </span>
              </div>
              <h2 class="viewer-title">{{ selectedResource.title }}</h2>
            </div>

            <div class="viewer-actions">
              <el-button
                :type="selectedResource.progress?.is_completed ? 'info' : 'success'"
                :plain="Boolean(selectedResource.progress?.is_completed)"
                :loading="togglingComplete"
                @click="toggleComplete"
              >
                <el-icon><CircleCheck /></el-icon>
                {{ selectedResource.progress?.is_completed ? '取消完成' : '标记已学完' }}
              </el-button>

              <el-button
                type="primary"
                plain
                :disabled="!mediaToken"
                @click="downloadCurrent"
              >
                <el-icon><Download /></el-icon>
                下载资料
              </el-button>
            </div>
          </div>

          <div v-if="resumeHint" class="resume-banner">
            <el-icon><Clock /></el-icon>
            <span>{{ resumeHint }}</span>
          </div>

          <!-- Viewer Body -->
          <div class="viewer-stage" v-loading="mediaLoading">
            <template v-if="mediaToken">
              <!-- PDF Viewer -->
              <iframe
                v-if="isPdfResource(selectedResource.file_name, selectedResource.mime_type)"
                :src="mediaToken.preview_url"
                class="pdf-frame"
              />

              <!-- HTML5 Video Player -->
              <div
                v-else-if="
                  isVideoResource(
                    selectedResource.resource_type,
                    selectedResource.file_name,
                    selectedResource.mime_type
                  )
                "
                class="video-stage"
              >
                <video
                  ref="videoRef"
                  :src="mediaToken.preview_url"
                  controls
                  controlslist="nodownload"
                  class="video-player"
                  @loadedmetadata="onMediaLoaded"
                  @play="startProgressTimer"
                  @pause="onMediaPause"
                  @ended="onMediaEnded"
                />
                <div class="media-status-bar">
                  <span>支持 HTTP Range 拖动分段播放 · 每 10 秒及暂停/结束时自动同步学习断点</span>
                  <span v-if="lastSyncedSec > 0">最近同步断点：{{ formatDuration(lastSyncedSec) }}</span>
                </div>
              </div>

              <!-- HTML5 Audio Player -->
              <div
                v-else-if="
                  isAudioResource(
                    selectedResource.resource_type,
                    selectedResource.file_name,
                    selectedResource.mime_type
                  )
                "
                class="audio-stage"
              >
                <div class="audio-card">
                  <div class="audio-icon-circle">
                    <el-icon :size="32"><Headset /></el-icon>
                  </div>
                  <div class="audio-title">{{ selectedResource.title }}</div>
                  <audio
                    ref="audioRef"
                    :src="mediaToken.preview_url"
                    controls
                    class="audio-player"
                    @loadedmetadata="onMediaLoaded"
                    @play="startProgressTimer"
                    @pause="onMediaPause"
                    @ended="onMediaEnded"
                  />
                  <div class="media-status-bar" style="width: 100%">
                    <span>自动记忆播放断点</span>
                    <span v-if="lastSyncedSec > 0">当前同步断点：{{ formatDuration(lastSyncedSec) }}</span>
                  </div>
                </div>
              </div>

              <!-- Office / Other File Card -->
              <div v-else class="doc-fallback-card">
                <div class="doc-icon-box">
                  <el-icon :size="44" color="#1b365d"><Document /></el-icon>
                </div>
                <h3>{{ selectedResource.file_name }}</h3>
                <p>
                  该资源为 {{ getResourceTypeLabel(selectedResource.resource_type) }} 文档，请点击下方按钮下载到本地阅读，学习完成后点击右上角「标记已学完」更新课程进度。
                </p>
                <div class="doc-fallback-actions">
                  <el-button type="primary" @click="downloadCurrent">
                    <el-icon><Download /></el-icon>
                    下载文件到本地
                  </el-button>
                  <el-button plain @click="openPreviewInTab">尝试新标签页打开</el-button>
                </div>
              </div>
            </template>

            <el-empty v-else-if="!mediaLoading" description="获取短期访问令牌失败，请重试">
              <el-button type="primary" @click="fetchMediaToken(selectedResource.id)">重新加载</el-button>
            </el-empty>
          </div>

          <!-- Transcript Section (for audio/video with transcript_text) -->
          <div v-if="selectedResource.transcript_text" class="transcript-panel">
            <div class="transcript-head" @click="showTranscript = !showTranscript">
              <span>
                <el-icon><Tickets /></el-icon>
                配套讲稿 / 字幕文本
              </span>
              <el-button link type="primary" size="small">
                {{ showTranscript ? '收起' : '展开阅读' }}
              </el-button>
            </div>
            <pre v-if="showTranscript" class="transcript-content">{{ selectedResource.transcript_text }}</pre>
          </div>
        </template>

        <el-empty v-else description="请从左侧课程章节目录中选择一份教学资源开始学习" />
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { listCourseChaptersApi } from '@/api/course'
import {
  getResourceMediaTokenApi,
  listCourseResourcesApi,
  updateResourceProgressApi
} from '@/api/resource'
import type { ChapterNode, CourseResource, MediaTokenResponse } from '@/types'
import {
  formatDuration,
  formatFileSize,
  getResourceTypeLabel,
  isAudioResource,
  isPdfResource,
  isVideoResource
} from '@/utils/format'

const route = useRoute()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const chapters = ref<ChapterNode[]>([])
const allResources = ref<CourseResource[]>([])

const selectedResource = ref<CourseResource | null>(null)
const mediaLoading = ref(false)
const mediaToken = ref<MediaTokenResponse | null>(null)
const togglingComplete = ref(false)
const showTranscript = ref(true)
const resumeHint = ref('')
const lastSyncedSec = ref(0)

const videoRef = ref<HTMLVideoElement | null>(null)
const audioRef = ref<HTMLAudioElement | null>(null)
let progressTimer: number | null = null
let hasRestoredPosition = false

interface FlatChapter {
  node: ChapterNode
  depth: number
}

const flatChapters = computed<FlatChapter[]>(() => {
  const result: FlatChapter[] = []
  const walk = (nodes: ChapterNode[], depth: number) => {
    nodes.forEach((n) => {
      result.push({ node: n, depth })
      if (n.children?.length) walk(n.children, depth + 1)
    })
  }
  walk(chapters.value, 0)
  return result
})

const collapsedChapterIds = ref<Set<number>>(new Set())

function isCollapsed(chapterId: number): boolean {
  return collapsedChapterIds.value.has(chapterId)
}

function toggleChapterCollapse(chapterId: number) {
  const next = new Set(collapsedChapterIds.value)
  if (next.has(chapterId)) {
    next.delete(chapterId)
  } else {
    next.add(chapterId)
  }
  collapsedChapterIds.value = next
}

const isAllCollapsed = computed(
  () =>
    chapters.value.length > 0 &&
    chapters.value.every((root) => collapsedChapterIds.value.has(root.id))
)

function toggleAllChapters() {
  if (isAllCollapsed.value) {
    collapsedChapterIds.value = new Set()
  } else {
    collapsedChapterIds.value = new Set(flatChapters.value.map((item) => item.node.id))
  }
}

const visibleChapters = computed<FlatChapter[]>(() => {
  const result: FlatChapter[] = []
  const walk = (nodes: ChapterNode[], depth: number) => {
    nodes.forEach((n) => {
      result.push({ node: n, depth })
      if (n.children?.length && !collapsedChapterIds.value.has(n.id)) {
        walk(n.children, depth + 1)
      }
    })
  }
  walk(chapters.value, 0)
  return result
})

const chapterResourceIds = computed(() => {
  const set = new Set<number>()
  flatChapters.value.forEach(({ node }) => {
    ;(node.resources || []).forEach((r) => set.add(r.id))
  })
  return set
})

const uncategorizedResources = computed(() =>
  allResources.value.filter((r) => !chapterResourceIds.value.has(r.id))
)

const orderedResources = computed(() => {
  const list: CourseResource[] = []
  flatChapters.value.forEach(({ node }) => {
    ;(node.resources || []).forEach((r) => list.push(r))
  })
  uncategorizedResources.value.forEach((r) => list.push(r))
  return list
})

const totalResourceCount = computed(() => orderedResources.value.length)
const completedResourceCount = computed(
  () => orderedResources.value.filter((r) => r.progress?.is_completed).length
)
const overallPercent = computed(() =>
  totalResourceCount.value > 0
    ? Math.round((completedResourceCount.value / totalResourceCount.value) * 100)
    : 0
)

function getActiveMediaElement(): HTMLMediaElement | null {
  return videoRef.value || audioRef.value || null
}

function stopProgressTimer() {
  if (progressTimer !== null) {
    window.clearInterval(progressTimer)
    progressTimer = null
  }
}

async function syncProgress(
  resource: CourseResource,
  payload: { is_completed?: boolean; last_position_sec?: number },
  silent = true
) {
  try {
    const updated = await updateResourceProgressApi(resource.id, payload)
    const nextProgress = {
      is_completed: updated?.is_completed ?? payload.is_completed ?? Boolean(resource.progress?.is_completed),
      last_position_sec:
        updated?.last_position_sec ?? payload.last_position_sec ?? resource.progress?.last_position_sec ?? 0,
      completed_at: updated?.completed_at ?? resource.progress?.completed_at ?? null,
      updated_at: updated?.updated_at ?? null
    }
    resource.progress = nextProgress
    if (payload.last_position_sec !== undefined) {
      lastSyncedSec.value = nextProgress.last_position_sec
    }
    if (!silent) {
      ElMessage.success(nextProgress.is_completed ? '已标记为学完' : '已取消完成状态')
    }
  } catch {
    // Error handled by interceptor
  }
}

async function flushCurrentMediaPosition() {
  const res = selectedResource.value
  const el = getActiveMediaElement()
  if (!res || !el || Number.isNaN(el.currentTime)) return
  const sec = Math.floor(el.currentTime)
  if (sec > 0 && sec !== lastSyncedSec.value) {
    await syncProgress(res, { last_position_sec: sec }, true)
  }
}

function startProgressTimer() {
  stopProgressTimer()
  progressTimer = window.setInterval(() => {
    flushCurrentMediaPosition()
  }, 10000)
}

function onMediaLoaded() {
  const el = getActiveMediaElement()
  const res = selectedResource.value
  if (!el || !res || hasRestoredPosition) return
  hasRestoredPosition = true
  const savedSec = res.progress?.last_position_sec || 0
  if (savedSec > 2 && (!el.duration || savedSec < el.duration - 2)) {
    el.currentTime = savedSec
    lastSyncedSec.value = savedSec
    resumeHint.value = `已为您自动恢复至上次学习断点 ${formatDuration(savedSec)}`
  }
}

function onMediaPause() {
  stopProgressTimer()
  flushCurrentMediaPosition()
}

async function onMediaEnded() {
  stopProgressTimer()
  const res = selectedResource.value
  const el = getActiveMediaElement()
  if (!res) return
  const endSec = el && Number.isFinite(el.duration) ? Math.floor(el.duration) : 0
  await syncProgress(res, { is_completed: true, last_position_sec: endSec }, true)
  ElMessage.success('播放完毕，已自动标记为学完')
}

async function fetchMediaToken(resourceId: number) {
  mediaLoading.value = true
  mediaToken.value = null
  try {
    mediaToken.value = await getResourceMediaTokenApi(resourceId)
  } finally {
    mediaLoading.value = false
  }
}

async function selectResource(res: CourseResource) {
  if (selectedResource.value && selectedResource.value.id !== res.id) {
    stopProgressTimer()
    await flushCurrentMediaPosition()
  }
  selectedResource.value = res
  resumeHint.value = ''
  hasRestoredPosition = false
  lastSyncedSec.value = res.progress?.last_position_sec || 0
  await fetchMediaToken(res.id)
}

async function toggleComplete() {
  const res = selectedResource.value
  if (!res) return
  togglingComplete.value = true
  try {
    const nextCompleted = !res.progress?.is_completed
    const el = getActiveMediaElement()
    const currentSec =
      el && !Number.isNaN(el.currentTime)
        ? Math.floor(el.currentTime)
        : res.progress?.last_position_sec || 0
    await syncProgress(res, { is_completed: nextCompleted, last_position_sec: currentSec }, false)
  } finally {
    togglingComplete.value = false
  }
}

function downloadCurrent() {
  if (!mediaToken.value?.download_url) return
  window.open(mediaToken.value.download_url, '_blank')
}

function openPreviewInTab() {
  if (!mediaToken.value?.preview_url) return
  window.open(mediaToken.value.preview_url, '_blank')
}

async function loadCourseTree() {
  if (!courseId.value) return
  loading.value = true
  try {
    const [tree, resList] = await Promise.all([
      listCourseChaptersApi(courseId.value),
      listCourseResourcesApi(courseId.value, { page: 1, page_size: 100 })
    ])
    chapters.value = tree
    allResources.value = resList

    const queryResId = route.query.resourceId ? Number(route.query.resourceId) : null
    const queryChId = route.query.chapterId ? Number(route.query.chapterId) : null
    const currentId = selectedResource.value?.id

    let target: CourseResource | null = null
    if (queryResId) {
      target = orderedResources.value.find((r) => r.id === queryResId) || null
    }
    if (!target && queryChId) {
      target = orderedResources.value.find((r) => r.chapter_id === queryChId) || null
    }
    if (!target && currentId) {
      target = orderedResources.value.find((r) => r.id === currentId) || null
    }
    if (!target) {
      target = orderedResources.value[0] || null
    }

    if (target) {
      // Ensure target's chapter is expanded
      if (target.chapter_id && collapsedChapterIds.value.has(target.chapter_id)) {
        const next = new Set(collapsedChapterIds.value)
        next.delete(target.chapter_id)
        collapsedChapterIds.value = next
      }
      await selectResource(target)
      if (queryResId && target.id === queryResId) {
        resumeHint.value = `已为您定位至推荐教学资源：${target.title}`
      } else if (queryChId && target.chapter_id === queryChId) {
        resumeHint.value = `已为您定位至推荐复习章节资源：${target.title}`
      }
    } else {
      selectedResource.value = null
      mediaToken.value = null
    }
  } finally {
    loading.value = false
  }
}

watch(courseId, () => {
  stopProgressTimer()
  selectedResource.value = null
  loadCourseTree()
})

onMounted(loadCourseTree)

onBeforeUnmount(() => {
  stopProgressTimer()
  flushCurrentMediaPosition()
})
</script>

<style scoped>
.course-progress-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  padding: 8px 14px;
  border-radius: 999px;
  font-size: 13px;
  color: var(--text-secondary);
}

.course-progress-pill strong {
  color: var(--navy-800);
}

.learn-layout {
  display: grid;
  grid-template-columns: 330px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.directory-pane {
  min-height: 600px;
}

.dir-scroll {
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-height: 74vh;
  overflow-y: auto;
  padding-right: 4px;
}

.dir-chapter-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.dir-head-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.dir-chapter-head.is-clickable {
  cursor: pointer;
  padding: 4px 6px;
  margin-left: -6px;
  border-radius: 6px;
  user-select: none;
  transition: background 0.15s ease;
}

.dir-chapter-head.is-clickable:hover {
  background: var(--navy-50);
}

.dir-collapse-icon {
  font-size: 13px;
  color: var(--text-muted);
  flex-shrink: 0;
}

.dir-week {
  font-size: 11px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 1px 6px;
  border-radius: 4px;
  flex-shrink: 0;
  margin-left: auto;
}

.dir-chapter-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
}

.dir-kps {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-bottom: 7px;
}

.dir-kp-tag {
  font-size: 11px;
  color: var(--text-secondary);
  background: #f1f5f9;
  padding: 1px 7px;
  border-radius: 4px;
}

.dir-res-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.dir-res-item {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-light);
  background: #ffffff;
  cursor: pointer;
  transition: all 0.15s ease;
}

.dir-res-item:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.dir-res-item.is-active {
  border-color: var(--navy-800);
  background: var(--navy-100);
}

.res-status-icon {
  margin-top: 2px;
  font-size: 16px;
  color: var(--navy-700);
  flex-shrink: 0;
}

.dir-res-body {
  min-width: 0;
  flex: 1;
}

.dir-res-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.4;
}

.dir-res-meta {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 2px;
}

.dir-empty-sub {
  font-size: 12px;
  color: var(--text-muted);
  padding: 4px 0;
}

.viewer-pane {
  min-height: 600px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.viewer-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-light);
  flex-wrap: wrap;
}

.viewer-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}

.file-meta-text {
  font-size: 12px;
  color: var(--text-muted);
}

.viewer-title {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
  color: var(--navy-800);
}

.viewer-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.resume-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  border-radius: 8px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1d4ed8;
  font-size: 13px;
}

.viewer-stage {
  min-height: 420px;
}

.pdf-frame {
  width: 100%;
  height: 68vh;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #f8fafc;
}

.video-stage {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.video-player {
  width: 100%;
  max-height: 66vh;
  border-radius: 10px;
  background: #0f172a;
}

.audio-stage {
  padding: 20px 0;
}

.audio-card {
  max-width: 640px;
  margin: 0 auto;
  padding: 28px 24px;
  border-radius: 12px;
  background: linear-gradient(180deg, #f3f7fc 0%, #ffffff 100%);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}

.audio-icon-circle {
  width: 68px;
  height: 68px;
  border-radius: 50%;
  background: var(--navy-800);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
}

.audio-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--navy-800);
}

.audio-player {
  width: 100%;
}

.media-status-bar {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--text-muted);
}

.doc-fallback-card {
  padding: 52px 24px;
  text-align: center;
  border-radius: 10px;
  background: var(--navy-50);
  border: 1px dashed var(--border-color);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.doc-fallback-card h3 {
  margin: 6px 0 0;
  font-size: 16px;
  color: var(--navy-800);
}

.doc-fallback-card p {
  margin: 0 0 10px;
  max-width: 480px;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.65;
}

.doc-fallback-actions {
  display: flex;
  gap: 10px;
}

.transcript-panel {
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #fafcff;
  overflow: hidden;
}

.transcript-head {
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--navy-50);
  font-size: 13.5px;
  font-weight: 600;
  color: var(--navy-800);
  cursor: pointer;
}

.transcript-head span {
  display: flex;
  align-items: center;
  gap: 6px;
}

.transcript-content {
  margin: 0;
  padding: 14px 16px;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--text-secondary);
  max-height: 280px;
  overflow-y: auto;
}

@media (max-width: 1080px) {
  .learn-layout {
    grid-template-columns: 1fr;
  }
}
</style>
