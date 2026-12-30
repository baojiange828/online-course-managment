<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">选课申请审批</h1>
        <p class="page-subtitle">审核学生提交的本课程自主选课申请，并查看当前在修学生名单</p>
      </div>
      <el-button plain @click="fetchEnrollments">
        <el-icon><Refresh /></el-icon>
        刷新名单
      </el-button>
    </div>

    <!-- Summary KPI Row -->
    <div class="summary-grid">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">待审批选课申请</div>
          <div
            class="kpi-value"
            :style="{ color: pendingCount > 0 ? '#d97706' : '#1b365d' }"
          >
            {{ pendingCount }}
          </div>
          <div class="kpi-sub">等待任课教师审核</div>
        </div>
        <div class="kpi-icon" style="background: #fffbeb; color: #d97706">
          <el-icon><BellFilled /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">已注册在修学生</div>
          <div class="kpi-value">{{ enrolledCount }}</div>
          <div class="kpi-sub">已获得本课学习权限</div>
        </div>
        <div class="kpi-icon" style="background: #f0fdf4; color: #16a34a">
          <el-icon><UserFilled /></el-icon>
        </div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">已驳回申请</div>
          <div class="kpi-value">{{ rejectedCount }}</div>
          <div class="kpi-sub">可按需重新审核通过</div>
        </div>
        <div class="kpi-icon" style="background: #fef2f2; color: #dc2626">
          <el-icon><CircleCloseFilled /></el-icon>
        </div>
      </div>
    </div>

    <!-- Main Table -->
    <div class="surface-card">
      <div class="toolbar">
        <el-radio-group v-model="statusFilter" size="default">
          <el-radio-button value="pending">待审核 ({{ pendingCount }})</el-radio-button>
          <el-radio-button value="enrolled">已注册 ({{ enrolledCount }})</el-radio-button>
          <el-radio-button value="rejected">已驳回 ({{ rejectedCount }})</el-radio-button>
          <el-radio-button value="all">全部 ({{ allEnrollments.length }})</el-radio-button>
        </el-radio-group>

        <el-input
          v-model.trim="keyword"
          placeholder="搜索学生姓名 / 学号 / 班级"
          prefix-icon="Search"
          clearable
          style="width: 240px"
        />
      </div>

      <el-alert
        v-if="loadError"
        :title="loadError"
        type="error"
        show-icon
        :closable="false"
        style="margin-bottom: 14px"
      />

      <el-table
        :data="filteredRows"
        v-loading="loading"
        border
        style="width: 100%"
        :row-class-name="enrollmentRowClass"
      >
        <el-table-column prop="user_code" label="学号" width="110" />
        <el-table-column prop="real_name" label="真实姓名" width="115">
          <template #default="{ row }">
            <span style="font-weight: 600">{{ row.real_name || row.username }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="username" label="用户名" width="120" show-overflow-tooltip />
        <el-table-column prop="major" label="所属专业" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.major || '-' }}</template>
        </el-table-column>
        <el-table-column prop="class_name" label="所属班级" width="115">
          <template #default="{ row }">{{ row.class_name || '-' }}</template>
        </el-table-column>
        <el-table-column label="申请 / 注册时间" width="160">
          <template #default="{ row }">{{ formatDateTime(row.enrolled_at) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="95" align="center">
          <template #default="{ row }">
            <el-tag :type="getEnrollmentStatusMeta(row.status).type" size="small">
              {{ getEnrollmentStatusMeta(row.status).label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="审批操作" width="150" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'pending'">
              <el-button
                link
                type="success"
                :loading="reviewingId === row.id"
                @click="handleReview(row, 'enrolled')"
              >
                通过
              </el-button>
              <el-button
                link
                type="danger"
                :loading="reviewingId === row.id"
                @click="handleReview(row, 'rejected')"
              >
                驳回
              </el-button>
            </template>
            <template v-else-if="row.status === 'rejected'">
              <el-button
                link
                type="primary"
                :loading="reviewingId === row.id"
                @click="handleReview(row, 'enrolled')"
              >
                重新通过
              </el-button>
            </template>
            <span v-else class="muted-text">已注册</span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { listTeacherCourseEnrollmentsApi, reviewCourseEnrollmentApi } from '@/api/course'
import { useCourseContextStore } from '@/stores/courseContext'
import type { CourseEnrollmentItem } from '@/types'
import { formatDateTime, getEnrollmentStatusMeta } from '@/utils/format'

const route = useRoute()
const courseContext = useCourseContextStore()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const loadError = ref('')
const allEnrollments = ref<CourseEnrollmentItem[]>([])
const statusFilter = ref<'pending' | 'enrolled' | 'rejected' | 'all'>('pending')
const keyword = ref('')
const reviewingId = ref<number | null>(null)

const pendingCount = computed(() => allEnrollments.value.filter((e) => e.status === 'pending').length)
const enrolledCount = computed(() => allEnrollments.value.filter((e) => e.status === 'enrolled').length)
const rejectedCount = computed(() => allEnrollments.value.filter((e) => e.status === 'rejected').length)

const filteredRows = computed(() => {
  const kw = keyword.value.toLowerCase()
  return allEnrollments.value.filter((row) => {
    if (statusFilter.value !== 'all' && row.status !== statusFilter.value) return false
    if (!kw) return true
    return (
      (row.real_name || '').toLowerCase().includes(kw) ||
      (row.username || '').toLowerCase().includes(kw) ||
      (row.user_code || '').toLowerCase().includes(kw) ||
      (row.class_name || '').toLowerCase().includes(kw)
    )
  })
})

async function fetchEnrollments() {
  if (!Number.isFinite(courseId.value)) return
  loading.value = true
  loadError.value = ''
  try {
    const res = await listTeacherCourseEnrollmentsApi(courseId.value, { page: 1, page_size: 100 })
    allEnrollments.value = res.items || []
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '加载选课名单失败，请重试'
  } finally {
    loading.value = false
  }
}

function enrollmentRowClass({ row }: { row: CourseEnrollmentItem }) {
  return row.status === 'pending' ? 'pending-enrollment-row' : ''
}

async function handleReview(row: CourseEnrollmentItem, status: 'enrolled' | 'rejected') {
  reviewingId.value = row.id
  try {
    await reviewCourseEnrollmentApi(courseId.value, row.id, status)
    ElMessage.success(status === 'enrolled' ? `已通过 ${row.real_name} 的选课申请` : `已驳回 ${row.real_name} 的选课申请`)
    await Promise.all([
      fetchEnrollments(),
      courseContext.loadCourse(courseId.value, true)
    ])
  } finally {
    reviewingId.value = null
  }
}

watch(courseId, () => {
  fetchEnrollments()
})

onMounted(fetchEnrollments)
</script>

<style scoped>
.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
}

.muted-text {
  color: var(--text-muted);
  font-size: 12.5px;
}

:deep(.pending-enrollment-row > td) {
  background-color: #fff5f5 !important;
  border-top: 1.5px solid #ef4444 !important;
  border-bottom: 1.5px solid #ef4444 !important;
}

:deep(.pending-enrollment-row > td:first-child) {
  border-left: 4px solid #dc2626 !important;
}

:deep(.pending-enrollment-row > td:last-child) {
  border-right: 1.5px solid #ef4444 !important;
}

@media (max-width: 768px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
