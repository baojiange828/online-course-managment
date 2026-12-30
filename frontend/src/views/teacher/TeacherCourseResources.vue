<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">章节与教学资源管理</h1>
        <p class="page-subtitle">维护课程多级章节树与知识点标签，上传 PDF / PPTX / DOCX / 音视频资源及讲稿文本</p>
      </div>
      <div class="header-actions">
        <el-button plain @click="openCreateChapter(null)">
          <el-icon><FolderAdd /></el-icon>
          新增一级章节
        </el-button>
        <el-button type="primary" @click="openUploadDialog">
          <el-icon><Upload /></el-icon>
          上传教学资源
        </el-button>
      </div>
    </div>

    <div class="resource-workbench">
      <!-- Left: Chapter & Knowledge Point Tree -->
      <section class="surface-card chapter-pane" v-loading="treeLoading">
        <div class="section-header">
          <h2 class="section-title">课程章节与知识点树</h2>
          <div style="display: flex; align-items: center; gap: 6px">
            <el-button
              v-if="flatChapters.length"
              link
              type="info"
              size="small"
              @click="toggleAllChapters"
            >
              {{ isAllCollapsed ? '全部展开' : '全部收起' }}
            </el-button>
            <el-button
              v-if="selectedChapterId !== null"
              link
              type="primary"
              size="small"
              @click="selectedChapterId = null"
            >
              查看全部资源
            </el-button>
          </div>
        </div>

        <div v-if="flatChapters.length" class="chapter-tree-list">
          <div
            v-for="item in visibleChapters"
            :key="item.node.id"
            class="chapter-block"
            :style="{ marginLeft: `${item.depth * 18}px` }"
          >
            <div
              class="chapter-row"
              :class="{ 'is-selected': selectedChapterId === item.node.id }"
              @click="selectedChapterId = item.node.id"
            >
              <div class="chapter-row-main">
                <button
                  type="button"
                  class="chapter-toggle-btn"
                  :title="isCollapsed(item.node.id) ? '展开小节' : '收起小节'"
                  @click.stop="toggleChapterCollapse(item.node.id)"
                >
                  <el-icon>
                    <ArrowRight v-if="isCollapsed(item.node.id)" />
                    <ArrowDown v-else />
                  </el-icon>
                </button>
                <span class="chapter-title">{{ item.node.title }}</span>
                <span v-if="item.node.week_no" class="week-pill">第{{ item.node.week_no }}周</span>
                <span class="chapter-res-count">{{ item.node.resources?.length || 0 }} 份资料</span>
              </div>

              <div class="chapter-row-ops" @click.stop>
                <el-tooltip content="添加子章节" placement="top">
                  <el-button link type="primary" size="small" @click="openCreateChapter(item.node.id)">
                    <el-icon><Plus /></el-icon>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="添加知识点" placement="top">
                  <el-button link type="success" size="small" @click="openCreateKp(item.node)">
                    <el-icon><PriceTag /></el-icon>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="编辑章节" placement="top">
                  <el-button link type="primary" size="small" @click="openEditChapter(item.node)">
                    <el-icon><Edit /></el-icon>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="删除章节" placement="top">
                  <el-button link type="danger" size="small" @click="handleDeleteChapter(item.node)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </el-tooltip>
              </div>
            </div>

            <template v-if="!isCollapsed(item.node.id)">
              <div v-if="item.node.summary" class="chapter-summary">{{ item.node.summary }}</div>

              <!-- Knowledge Points under this chapter -->
              <div v-if="item.node.knowledge_points?.length" class="kp-list">
                <div
                  v-for="kp in item.node.knowledge_points"
                  :key="kp.id"
                  class="kp-chip"
                >
                  <el-tag :type="getDifficultyMeta(kp.difficulty).type" size="small" effect="plain">
                    {{ getDifficultyMeta(kp.difficulty).label }}
                  </el-tag>
                  <span class="kp-name">{{ kp.name }}</span>
                  <div class="kp-ops">
                    <el-button link type="primary" size="small" @click="openEditKp(kp)">编辑</el-button>
                    <el-button link type="danger" size="small" @click="handleDeleteKp(kp)">删除</el-button>
                  </div>
                </div>
              </div>
            </template>
          </div>
        </div>

        <el-empty v-else description="暂无章节，请先点击右上角「新增一级章节」" />
      </section>

      <!-- Right: Resource List & Actions -->
      <section class="surface-card resource-pane" v-loading="resourcesLoading">
        <div class="section-header">
          <h2 class="section-title">
            {{ selectedChapterTitle ? `${selectedChapterTitle} · 教学资源` : '全部课程教学资源' }}
          </h2>
          <div class="res-filters">
            <el-select
              v-model="filterType"
              placeholder="资源类型"
              clearable
              size="small"
              style="width: 130px"
            >
              <el-option label="教学大纲" value="syllabus" />
              <el-option label="教学课件" value="slide" />
              <el-option label="文档讲义" value="handout" />
              <el-option label="教学录像" value="video" />
              <el-option label="教学录音" value="audio" />
              <el-option label="其他资料" value="other" />
            </el-select>
          </div>
        </div>

        <el-alert
          v-if="hasFailedVectorResource"
          type="warning"
          show-icon
          :closable="false"
          class="vector-alert-banner"
          title="存在向量索引失败的教学资源"
          description="扫描版纯图片 PDF 因无法提取文本会导致向量索引失败。建议改传可选中文本版 PDF，或点击对应资源的「编辑」补充讲稿文本后点击「重建索引」。"
        />

        <el-table :data="displayedResources" stripe border style="width: 100%" class="res-table">
          <el-table-column label="资源标题与文件" min-width="148">
            <template #default="{ row }">
              <div class="res-title-cell">{{ row.title }}</div>
              <div class="res-file-sub">
                <span>{{ row.file_name }}</span>
                <span v-if="row.file_size"> · {{ formatFileSize(row.file_size) }}</span>
              </div>
              <div v-if="row.transcript_text" class="transcript-badge">
                <el-icon><Document /></el-icon>
                已附带讲稿文本（{{ row.transcript_text.length }} 字）
              </div>
            </template>
          </el-table-column>

          <el-table-column label="类型" width="96">
            <template #default="{ row }">
              <el-tag size="small" effect="plain">{{ getResourceTypeLabel(row.resource_type) }}</el-tag>
            </template>
          </el-table-column>

          <el-table-column label="所属章节" min-width="96" show-overflow-tooltip>
            <template #default="{ row }">{{ getChapterName(row.chapter_id) }}</template>
          </el-table-column>

          <el-table-column label="向量状态" width="92">
            <template #default="{ row }">
              <div class="vector-status-cell">
                <el-tag :type="getVectorStatusMeta(row.vector_status).type" size="small">
                  {{ getVectorStatusMeta(row.vector_status).label }}
                </el-tag>
                <el-tooltip
                  v-if="row.vector_status === 'failed'"
                  content="提取文本为空或解析失败（常见于扫描版纯图片 PDF），建议改传可选中文本版 PDF，或在「编辑」中补充讲稿文本后点击「重建索引」"
                  placement="top"
                >
                  <el-icon class="vector-fail-icon"><WarningFilled /></el-icon>
                </el-tooltip>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="操作" width="156">
            <template #default="{ row }">
              <div class="res-ops-row">
                <el-button link type="primary" size="small" @click="handlePreviewResource(row)">
                  预览
                </el-button>
                <el-button link type="primary" size="small" @click="handleDownloadResource(row)">
                  下载
                </el-button>
                <el-button
                  link
                  type="warning"
                  size="small"
                  :loading="reindexingIds.has(row.id)"
                  @click="handleReindexResource(row)"
                >
                  重建索引
                </el-button>
                <el-button link type="primary" size="small" @click="openEditResource(row)">
                  编辑
                </el-button>
                <el-button link type="danger" size="small" @click="handleDeleteResource(row)">
                  删除
                </el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>

    <!-- Chapter Modal -->
    <el-dialog
      v-model="chapterDialogVisible"
      :title="editingChapterId ? '编辑章节' : '新增章节'"
      width="480px"
      :close-on-click-modal="false"
    >
      <el-form ref="chapterFormRef" :model="chapterForm" :rules="chapterRules" label-position="top">
        <el-form-item label="章节标题" prop="title">
          <el-input v-model.trim="chapterForm.title" placeholder="如 第1章 线性表与链表" />
        </el-form-item>
        <div class="dialog-grid-2">
          <el-form-item label="授课周次（可选）">
            <el-input-number v-model="chapterForm.week_no" :min="1" :max="24" style="width: 100%" />
          </el-form-item>
          <el-form-item label="排序权重">
            <el-input-number v-model="chapterForm.sort_order" :min="0" :max="999" style="width: 100%" />
          </el-form-item>
        </div>
        <el-form-item label="章节摘要">
          <el-input v-model="chapterForm.summary" type="textarea" :rows="3" placeholder="简述本章学习目标与重点" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="chapterDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="chapterSubmitting" @click="submitChapter">保存</el-button>
      </template>
    </el-dialog>

    <!-- Knowledge Point Modal -->
    <el-dialog
      v-model="kpDialogVisible"
      :title="editingKpId ? '编辑知识点' : '新增知识点'"
      width="480px"
      :close-on-click-modal="false"
    >
      <el-form ref="kpFormRef" :model="kpForm" :rules="kpRules" label-position="top">
        <el-form-item label="知识点名称" prop="name">
          <el-input v-model.trim="kpForm.name" placeholder="如 单链表插入与删除时间复杂度" />
        </el-form-item>
        <div class="dialog-grid-2">
          <el-form-item label="难度等级">
            <el-select v-model="kpForm.difficulty" style="width: 100%">
              <el-option label="基础 (easy)" value="easy" />
              <el-option label="中等 (medium)" value="medium" />
              <el-option label="进阶 (hard)" value="hard" />
            </el-select>
          </el-form-item>
          <el-form-item label="排序权重">
            <el-input-number v-model="kpForm.sort_order" :min="0" :max="999" style="width: 100%" />
          </el-form-item>
        </div>
        <el-form-item label="知识点说明">
          <el-input v-model="kpForm.description" type="textarea" :rows="3" placeholder="选填，描述该知识点的考核要求" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="kpDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="kpSubmitting" @click="submitKp">保存</el-button>
      </template>
    </el-dialog>

    <!-- Upload Resource Modal -->
    <el-dialog
      v-model="uploadDialogVisible"
      title="上传教学资源"
      width="580px"
      :close-on-click-modal="false"
    >
      <el-form ref="uploadFormRef" :model="uploadForm" :rules="uploadRules" label-position="top">
        <el-form-item label="资源标题" prop="title">
          <el-input v-model.trim="uploadForm.title" placeholder="如 第1讲 线性表核心课件" />
        </el-form-item>

        <div class="dialog-grid-2">
          <el-form-item label="资源类型" prop="resource_type">
            <el-select v-model="uploadForm.resource_type" style="width: 100%">
              <el-option label="教学大纲 (syllabus)" value="syllabus" />
              <el-option label="教学课件 (slide)" value="slide" />
              <el-option label="文档讲义 (handout)" value="handout" />
              <el-option label="教学录像 (video)" value="video" />
              <el-option label="教学录音 (audio)" value="audio" />
              <el-option label="其他资料 (other)" value="other" />
            </el-select>
          </el-form-item>

          <el-form-item label="关联章节" prop="chapter_id">
            <el-select v-model="uploadForm.chapter_id" placeholder="请选择所属章节" style="width: 100%">
              <el-option
                v-for="item in flatChapters"
                :key="item.node.id"
                :label="`${'— '.repeat(item.depth)}${item.node.title}`"
                :value="item.node.id"
              />
            </el-select>
          </el-form-item>
        </div>

        <el-form-item label="关联知识点（可选）">
          <el-select
            v-model="uploadForm.knowledge_point_id"
            clearable
            placeholder="先选章节以筛选知识点"
            style="width: 100%"
          >
            <el-option
              v-for="kp in uploadChapterKps"
              :key="kp.id"
              :label="kp.name"
              :value="kp.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="上传文件（文档 ≤ 20MB，音视频 ≤ 300MB）" required>
          <el-upload
            ref="uploadWidgetRef"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
            :on-remove="handleFileRemove"
            drag
            style="width: 100%"
          >
            <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
            <div class="el-upload__text">拖拽文件到此处，或 <em>点击选择文件</em></div>
            <template #tip>
              <div class="el-upload__tip">
                支持 PDF / PPTX / DOCX / TXT / MD / MP4 / WEBM / MP3 / WAV / M4A 等格式
              </div>
            </template>
          </el-upload>
        </el-form-item>

        <el-form-item label="音视频讲稿 / 字幕文本（transcript_text，可选）">
          <el-input
            v-model="uploadForm.transcript_text"
            type="textarea"
            :rows="4"
            placeholder="上传教学录音或录像时，可附带讲稿或字幕文本，便于学生对照学习与 AI 知识库向量化检索"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">开始上传</el-button>
      </template>
    </el-dialog>

    <!-- Edit Resource Metadata Modal -->
    <el-dialog
      v-model="editResDialogVisible"
      title="编辑教学资源信息"
      width="540px"
      :close-on-click-modal="false"
    >
      <el-form :model="editResForm" label-position="top">
        <el-form-item label="资源标题">
          <el-input v-model.trim="editResForm.title" />
        </el-form-item>
        <div class="dialog-grid-2">
          <el-form-item label="资源类型">
            <el-select v-model="editResForm.resource_type" style="width: 100%">
              <el-option label="教学大纲" value="syllabus" />
              <el-option label="教学课件" value="slide" />
              <el-option label="文档讲义" value="handout" />
              <el-option label="教学录像" value="video" />
              <el-option label="教学录音" value="audio" />
              <el-option label="其他资料" value="other" />
            </el-select>
          </el-form-item>
          <el-form-item label="关联章节">
            <el-select v-model="editResForm.chapter_id" placeholder="请选择所属章节" style="width: 100%">
              <el-option
                v-for="item in flatChapters"
                :key="item.node.id"
                :label="`${'— '.repeat(item.depth)}${item.node.title}`"
                :value="item.node.id"
              />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="音视频讲稿 / 字幕文本（transcript_text）">
          <el-input
            v-model="editResForm.transcript_text"
            type="textarea"
            :rows="5"
            placeholder="可补充或修改讲稿文本"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editResDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingResEdit" @click="submitEditResource">保存修改</el-button>
      </template>
    </el-dialog>

    <!-- Preview Dialog -->
    <el-dialog
      v-model="previewVisible"
      :title="`资源预览：${previewResource?.title || ''}`"
      width="78%"
      top="5vh"
      destroy-on-close
    >
      <div v-loading="previewLoading" class="preview-body">
        <template v-if="previewMedia">
          <iframe
            v-if="isPdfResource(previewResource?.file_name, previewResource?.mime_type)"
            :src="previewMedia.preview_url"
            class="preview-iframe"
          />
          <video
            v-else-if="isVideoResource(previewResource?.resource_type, previewResource?.file_name, previewResource?.mime_type)"
            :src="previewMedia.preview_url"
            controls
            class="preview-video"
          />
          <div
            v-else-if="isAudioResource(previewResource?.resource_type, previewResource?.file_name, previewResource?.mime_type)"
            class="preview-audio-wrap"
          >
            <audio :src="previewMedia.preview_url" controls style="width: 100%" />
            <div v-if="previewResource?.transcript_text" class="preview-transcript">
              <h4>附带讲稿 / 字幕文本</h4>
              <pre>{{ previewResource.transcript_text }}</pre>
            </div>
          </div>
          <div v-else class="preview-fallback">
            <el-icon :size="44" color="#1b365d"><Document /></el-icon>
            <p>当前文件（{{ previewResource?.file_name }}）为办公文档格式，请直接下载查看。</p>
            <el-button type="primary" @click="openUrl(previewMedia.download_url)">
              <el-icon><Download /></el-icon>
              立即下载文件
            </el-button>
          </div>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  ElMessage,
  ElMessageBox,
  type FormInstance,
  type FormRules,
  type UploadFile,
  type UploadInstance
} from 'element-plus'
import {
  createChapterApi,
  createKnowledgePointApi,
  deleteChapterApi,
  deleteKnowledgePointApi,
  listCourseChaptersApi,
  updateChapterApi,
  updateKnowledgePointApi
} from '@/api/course'
import {
  deleteCourseResourceApi,
  getResourceMediaTokenApi,
  listCourseResourcesApi,
  reindexResourceApi,
  updateCourseResourceApi,
  uploadCourseResourceApi
} from '@/api/resource'
import type {
  ChapterNode,
  CourseResource,
  DifficultyLevel,
  KnowledgePoint,
  MediaTokenResponse
} from '@/types'
import {
  formatFileSize,
  getDifficultyMeta,
  getResourceTypeLabel,
  getVectorStatusMeta,
  isAudioResource,
  isPdfResource,
  isVideoResource
} from '@/utils/format'

const route = useRoute()
const courseId = computed(() => Number(route.params.courseId))

const treeLoading = ref(false)
const resourcesLoading = ref(false)
const chapters = ref<ChapterNode[]>([])
const resources = ref<CourseResource[]>([])
const selectedChapterId = ref<number | null>(null)
const filterType = ref('')

interface FlatChapter {
  node: ChapterNode
  depth: number
}

const flatChapters = computed<FlatChapter[]>(() => {
  const result: FlatChapter[] = []
  const walk = (nodes: ChapterNode[], depth: number) => {
    nodes.forEach((n) => {
      result.push({ node: n, depth })
      if (n.children?.length) {
        walk(n.children, depth + 1)
      }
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

const chapterMap = computed(() => {
  const map = new Map<number, ChapterNode>()
  flatChapters.value.forEach(({ node }) => map.set(node.id, node))
  return map
})

const selectedChapterTitle = computed(() =>
  selectedChapterId.value ? chapterMap.value.get(selectedChapterId.value)?.title || '' : ''
)

const displayedResources = computed(() => {
  return resources.value.filter((r) => {
    if (selectedChapterId.value !== null && r.chapter_id !== selectedChapterId.value) {
      return false
    }
    if (filterType.value && r.resource_type !== filterType.value) {
      return false
    }
    return true
  })
})

const hasFailedVectorResource = computed(() =>
  displayedResources.value.some((r) => r.vector_status === 'failed')
)

const reindexingIds = ref<Set<number>>(new Set())

async function handleReindexResource(row: CourseResource) {
  const next = new Set(reindexingIds.value)
  next.add(row.id)
  reindexingIds.value = next
  try {
    const res = await reindexResourceApi(row.id)
    if (res.vector_status === 'indexed') {
      ElMessage.success(
        res.message ||
          `「${row.title}」向量索引重建成功${res.chunk_count ? `（共 ${res.chunk_count} 个文本切片）` : ''}`
      )
    } else if (res.vector_status === 'failed') {
      ElMessage.warning(
        res.message ||
          (res.is_scanned_pdf
            ? `「${row.title}」疑似扫描版纯图片 PDF（提取文本为空），请改传可选中文本版 PDF 或在「编辑」中补充讲稿文本`
            : `「${row.title}」向量索引失败：请改传可选中文本版 PDF 或在「编辑」中补充讲稿文本`)
      )
    } else if (res.vector_status === 'not_applicable') {
      ElMessage.info(res.message || `「${row.title}」当前无需向量索引（音视频资源可补充讲稿后再索引）`)
    } else {
      ElMessage.success(res.message || '已触发重建索引')
    }
    await loadAll()
  } catch {
    // Error toast handled by interceptor
    await loadAll()
  } finally {
    const done = new Set(reindexingIds.value)
    done.delete(row.id)
    reindexingIds.value = done
  }
}

function getChapterName(cid?: number | null) {
  if (!cid) return '未归类'
  return chapterMap.value.get(cid)?.title || `章节#${cid}`
}

async function loadAll() {
  if (!courseId.value) return
  treeLoading.value = true
  resourcesLoading.value = true
  try {
    const [chapterTree, resList] = await Promise.all([
      listCourseChaptersApi(courseId.value),
      listCourseResourcesApi(courseId.value, { page: 1, page_size: 100 })
    ])
    chapters.value = chapterTree
    resources.value = resList
  } finally {
    treeLoading.value = false
    resourcesLoading.value = false
  }
}

watch(courseId, () => {
  selectedChapterId.value = null
  loadAll()
})

onMounted(loadAll)

// Chapter CRUD
const chapterDialogVisible = ref(false)
const editingChapterId = ref<number | null>(null)
const chapterSubmitting = ref(false)
const chapterFormRef = ref<FormInstance>()
const chapterForm = reactive({
  parent_id: null as number | null,
  title: '',
  week_no: 1 as number | undefined,
  summary: '',
  sort_order: 1
})
const chapterRules: FormRules = {
  title: [{ required: true, message: '请输入章节标题', trigger: 'blur' }]
}

function openCreateChapter(parentId: number | null) {
  editingChapterId.value = null
  chapterForm.parent_id = parentId
  chapterForm.title = ''
  chapterForm.week_no = flatChapters.value.length + 1
  chapterForm.summary = ''
  chapterForm.sort_order = flatChapters.value.length + 1
  chapterDialogVisible.value = true
  setTimeout(() => chapterFormRef.value?.clearValidate(), 0)
}

function openEditChapter(node: ChapterNode) {
  editingChapterId.value = node.id
  chapterForm.parent_id = node.parent_id
  chapterForm.title = node.title
  chapterForm.week_no = node.week_no ?? undefined
  chapterForm.summary = node.summary || ''
  chapterForm.sort_order = node.sort_order ?? 1
  chapterDialogVisible.value = true
  setTimeout(() => chapterFormRef.value?.clearValidate(), 0)
}

async function submitChapter() {
  if (!chapterFormRef.value) return
  const valid = await chapterFormRef.value.validate().catch(() => false)
  if (!valid) return

  chapterSubmitting.value = true
  try {
    const payload = {
      parent_id: chapterForm.parent_id,
      title: chapterForm.title,
      week_no: chapterForm.week_no ?? null,
      summary: chapterForm.summary || null,
      sort_order: chapterForm.sort_order
    }
    if (editingChapterId.value) {
      await updateChapterApi(editingChapterId.value, payload)
      ElMessage.success('章节已更新')
    } else {
      await createChapterApi(courseId.value, payload)
      ElMessage.success('章节创建成功')
    }
    chapterDialogVisible.value = false
    await loadAll()
  } finally {
    chapterSubmitting.value = false
  }
}

async function handleDeleteChapter(node: ChapterNode) {
  try {
    await ElMessageBox.confirm(`确定删除章节「${node.title}」及其下属结构吗？`, '删除章节', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteChapterApi(node.id)
    if (selectedChapterId.value === node.id) {
      selectedChapterId.value = null
    }
    ElMessage.success('章节已删除')
    await loadAll()
  } catch {
    // cancelled
  }
}

// Knowledge Point CRUD
const kpDialogVisible = ref(false)
const editingKpId = ref<number | null>(null)
const kpTargetChapterId = ref<number | null>(null)
const kpSubmitting = ref(false)
const kpFormRef = ref<FormInstance>()
const kpForm = reactive({
  name: '',
  difficulty: 'medium' as DifficultyLevel,
  description: '',
  sort_order: 1
})
const kpRules: FormRules = {
  name: [{ required: true, message: '请输入知识点名称', trigger: 'blur' }]
}

function openCreateKp(chapter: ChapterNode) {
  editingKpId.value = null
  kpTargetChapterId.value = chapter.id
  kpForm.name = ''
  kpForm.difficulty = 'medium'
  kpForm.description = ''
  kpForm.sort_order = (chapter.knowledge_points?.length || 0) + 1
  kpDialogVisible.value = true
  setTimeout(() => kpFormRef.value?.clearValidate(), 0)
}

function openEditKp(kp: KnowledgePoint) {
  editingKpId.value = kp.id
  kpTargetChapterId.value = kp.chapter_id
  kpForm.name = kp.name
  kpForm.difficulty = kp.difficulty || 'medium'
  kpForm.description = kp.description || ''
  kpForm.sort_order = kp.sort_order ?? 1
  kpDialogVisible.value = true
  setTimeout(() => kpFormRef.value?.clearValidate(), 0)
}

async function submitKp() {
  if (!kpFormRef.value) return
  const valid = await kpFormRef.value.validate().catch(() => false)
  if (!valid) return

  kpSubmitting.value = true
  try {
    const payload = {
      name: kpForm.name,
      difficulty: kpForm.difficulty,
      description: kpForm.description || null,
      sort_order: kpForm.sort_order
    }
    if (editingKpId.value) {
      await updateKnowledgePointApi(editingKpId.value, payload)
      ElMessage.success('知识点已更新')
    } else if (kpTargetChapterId.value) {
      await createKnowledgePointApi(kpTargetChapterId.value, payload)
      ElMessage.success('知识点创建成功')
    }
    kpDialogVisible.value = false
    await loadAll()
  } finally {
    kpSubmitting.value = false
  }
}

async function handleDeleteKp(kp: KnowledgePoint) {
  try {
    await ElMessageBox.confirm(`确定删除知识点「${kp.name}」吗？`, '删除知识点', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteKnowledgePointApi(kp.id)
    ElMessage.success('知识点已删除')
    await loadAll()
  } catch {
    // cancelled
  }
}

// Upload Resource
const uploadDialogVisible = ref(false)
const uploading = ref(false)
const uploadFormRef = ref<FormInstance>()
const uploadWidgetRef = ref<UploadInstance>()
const selectedFile = ref<File | null>(null)

const uploadForm = reactive({
  title: '',
  resource_type: 'slide',
  chapter_id: undefined as number | undefined,
  knowledge_point_id: undefined as number | undefined,
  transcript_text: ''
})

const uploadRules: FormRules = {
  title: [{ required: true, message: '请输入资源标题', trigger: 'blur' }],
  resource_type: [{ required: true, message: '请选择资源类型', trigger: 'change' }],
  chapter_id: [{ required: true, message: '请选择所属章节', trigger: 'change' }]
}

const uploadChapterKps = computed(() => {
  if (!uploadForm.chapter_id) return []
  return chapterMap.value.get(uploadForm.chapter_id)?.knowledge_points || []
})

watch(
  () => uploadForm.chapter_id,
  () => {
    uploadForm.knowledge_point_id = undefined
  }
)

function openUploadDialog() {
  uploadForm.title = ''
  uploadForm.resource_type = 'slide'
  uploadForm.chapter_id = selectedChapterId.value ?? flatChapters.value[0]?.node.id
  uploadForm.knowledge_point_id = undefined
  uploadForm.transcript_text = ''
  selectedFile.value = null
  uploadWidgetRef.value?.clearFiles()
  uploadDialogVisible.value = true
}

function handleFileChange(uploadFile: UploadFile) {
  selectedFile.value = uploadFile.raw || null
  if (selectedFile.value && !uploadForm.title) {
    uploadForm.title = selectedFile.value.name.replace(/\.[^/.]+$/, '')
  }
  const lower = (selectedFile.value?.name || '').toLowerCase()
  if (['.mp4', '.webm', '.mov', '.mkv'].some((ext) => lower.endsWith(ext))) {
    uploadForm.resource_type = 'video'
  } else if (['.mp3', '.wav', '.m4a', '.aac'].some((ext) => lower.endsWith(ext))) {
    uploadForm.resource_type = 'audio'
  } else if (lower.endsWith('.pptx') || lower.endsWith('.ppt')) {
    uploadForm.resource_type = 'slide'
  } else if (lower.endsWith('.pdf') || lower.endsWith('.docx') || lower.endsWith('.md')) {
    uploadForm.resource_type = 'handout'
  }
}

function handleFileRemove() {
  selectedFile.value = null
}

async function submitUpload() {
  if (!uploadFormRef.value) return
  const valid = await uploadFormRef.value.validate().catch(() => false)
  if (!valid) return
  if (!selectedFile.value) {
    ElMessage.warning('请先选择要上传的文件')
    return
  }
  const lowerName = selectedFile.value.name.toLowerCase()
  const isMediaFile = ['.mp4', '.webm', '.mov', '.mkv', '.mp3', '.wav', '.m4a', '.ogg', '.aac'].some(
    (ext) => lowerName.endsWith(ext)
  )
  const maxBytes = isMediaFile ? 300 * 1024 * 1024 : 20 * 1024 * 1024
  if (selectedFile.value.size > maxBytes) {
    ElMessage.warning(`文件大小超出限制（${isMediaFile ? '音视频上限 300MB' : '文档上限 20MB'}）`)
    return
  }

  const fd = new FormData()
  fd.append('title', uploadForm.title)
  fd.append('resource_type', uploadForm.resource_type)
  if (uploadForm.chapter_id) fd.append('chapter_id', String(uploadForm.chapter_id))
  if (uploadForm.knowledge_point_id) {
    fd.append('knowledge_point_id', String(uploadForm.knowledge_point_id))
  }
  if (uploadForm.transcript_text.trim()) {
    fd.append('transcript_text', uploadForm.transcript_text.trim())
  }
  fd.append('file', selectedFile.value)

  uploading.value = true
  try {
    await uploadCourseResourceApi(courseId.value, fd)
    ElMessage.success('教学资源上传成功')
    uploadDialogVisible.value = false
    await loadAll()
  } finally {
    uploading.value = false
  }
}

// Edit Resource
const editResDialogVisible = ref(false)
const editingResId = ref<number | null>(null)
const savingResEdit = ref(false)
const editResForm = reactive({
  title: '',
  resource_type: 'handout',
  chapter_id: undefined as number | undefined,
  transcript_text: ''
})

function openEditResource(row: CourseResource) {
  editingResId.value = row.id
  editResForm.title = row.title
  editResForm.resource_type = row.resource_type
  editResForm.chapter_id = row.chapter_id ?? undefined
  editResForm.transcript_text = row.transcript_text || ''
  editResDialogVisible.value = true
}

async function submitEditResource() {
  if (!editingResId.value) return
  savingResEdit.value = true
  try {
    await updateCourseResourceApi(editingResId.value, {
      title: editResForm.title,
      resource_type: editResForm.resource_type,
      ...(editResForm.chapter_id !== undefined ? { chapter_id: editResForm.chapter_id } : {}),
      transcript_text: editResForm.transcript_text || null
    })
    ElMessage.success('资源信息已更新')
    editResDialogVisible.value = false
    await loadAll()
  } finally {
    savingResEdit.value = false
  }
}

async function handleDeleteResource(row: CourseResource) {
  try {
    await ElMessageBox.confirm(`确定删除教学资源「${row.title}」吗？`, '删除资源', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteCourseResourceApi(row.id)
    ElMessage.success('资源已删除')
    await loadAll()
  } catch {
    // cancelled
  }
}

// Preview & Download via media-token
const previewVisible = ref(false)
const previewLoading = ref(false)
const previewResource = ref<CourseResource | null>(null)
const previewMedia = ref<MediaTokenResponse | null>(null)

async function handlePreviewResource(row: CourseResource) {
  previewResource.value = row
  previewMedia.value = null
  previewVisible.value = true
  previewLoading.value = true
  try {
    previewMedia.value = await getResourceMediaTokenApi(row.id)
  } finally {
    previewLoading.value = false
  }
}

async function handleDownloadResource(row: CourseResource) {
  const media = await getResourceMediaTokenApi(row.id)
  openUrl(media.download_url)
}

function openUrl(url: string) {
  window.open(url, '_blank')
}
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.resource-workbench {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.chapter-pane,
.resource-pane {
  min-height: 560px;
  min-width: 0;
}

.chapter-tree-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.chapter-block {
  border-left: 2px solid var(--border-color);
  padding-left: 10px;
}

.chapter-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 8px;
  background: #fafcff;
  border: 1px solid var(--border-color);
  cursor: pointer;
  transition: all 0.15s ease;
}

.chapter-row:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.chapter-row.is-selected {
  border-color: var(--navy-800);
  background: var(--navy-100);
}

.chapter-row-main {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  min-width: 0;
}

.chapter-toggle-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  padding: 0;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  flex-shrink: 0;
}

.chapter-toggle-btn:hover {
  background: rgba(27, 54, 93, 0.08);
  color: var(--navy-800);
}

.week-pill {
  font-size: 11px;
  font-weight: 600;
  color: var(--navy-800);
  background: #ffffff;
  border: 1px solid var(--border-color);
  padding: 1px 6px;
  border-radius: 4px;
}

.chapter-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.chapter-res-count {
  font-size: 11px;
  color: var(--text-muted);
}

.chapter-row-ops {
  display: flex;
  flex-shrink: 0;
}

.chapter-summary {
  margin: 5px 4px 0;
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.45;
}

.kp-list {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.kp-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 6px;
  background: #ffffff;
  border: 1px dashed var(--border-color);
  font-size: 12.5px;
}

.kp-name {
  flex: 1;
  color: var(--text-primary);
}

.kp-ops {
  display: flex;
  flex-shrink: 0;
}

.res-title-cell {
  font-weight: 600;
  color: var(--text-primary);
}

.res-file-sub {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.transcript-badge {
  margin-top: 4px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--accent-teal);
}

.vector-alert-banner {
  margin-bottom: 14px;
}

.vector-status-cell {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.vector-fail-icon {
  color: #dc2626;
  font-size: 15px;
  cursor: help;
}

.res-ops-row {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 7px;
}

.res-ops-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  row-gap: 4px;
  column-gap: 8px;
}

.res-ops-row :deep(.el-button + .el-button) {
  margin-left: 0;
}

.res-ops-row :deep(.el-button) {
  padding: 2px 1px;
}

.dialog-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 14px;
}

.preview-body {
  min-height: 360px;
}

.preview-iframe {
  width: 100%;
  height: 70vh;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.preview-video {
  width: 100%;
  max-height: 70vh;
  border-radius: 8px;
  background: #000000;
}

.preview-audio-wrap {
  padding: 18px 8px;
}

.preview-transcript {
  margin-top: 18px;
  background: var(--navy-50);
  padding: 14px 16px;
  border-radius: 8px;
}

.preview-transcript h4 {
  margin: 0 0 8px;
  font-size: 14px;
  color: var(--navy-800);
}

.preview-transcript pre {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.65;
  color: var(--text-secondary);
}

.preview-fallback {
  padding: 56px 20px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  color: var(--text-secondary);
}

@media (max-width: 1360px) {
  .resource-workbench {
    grid-template-columns: 270px minmax(0, 1fr);
  }
}

@media (max-width: 1120px) {
  .resource-workbench {
    grid-template-columns: 1fr;
  }
}
</style>
