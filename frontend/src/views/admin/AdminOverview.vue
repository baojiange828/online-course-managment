<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">平台运行总览</h1>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadOverview">
          <el-icon><Refresh /></el-icon>
          刷新数据
        </el-button>
        <el-button type="primary" @click="router.push('/admin/courses/permissions')">
          <el-icon><Key /></el-icon>
          前往课程与权限分配
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    >
      <template #default>
        <el-button link type="primary" @click="loadOverview">点击重试</el-button>
      </template>
    </el-alert>

    <!-- 6 KPI Cards -->
    <div class="kpi-grid-6 fx-wake-in">
      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">平台总用户数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.total_users ?? 0" />
          </div>
          <div class="kpi-sub">全部角色注册账号</div>
        </div>
        <div class="kpi-icon" style="background: rgba(234, 240, 248, 0.85); color: #1b365d">
          <el-icon><UserFilled /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">在籍学生数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.student_count ?? 0" />
          </div>
          <div class="kpi-sub">学生端学习用户</div>
        </div>
        <div class="kpi-icon" style="background: rgba(230, 244, 255, 0.88); color: #2b6cb0">
          <el-icon><User /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">任课教师数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.teacher_count ?? 0" />
          </div>
          <div class="kpi-sub">教师端授课用户</div>
        </div>
        <div class="kpi-icon" style="background: rgba(240, 253, 250, 0.88); color: #0d9488">
          <el-icon><Avatar /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">开课总数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.course_count ?? 0" />
          </div>
          <div class="kpi-sub">平台在建与开课总数</div>
        </div>
        <div class="kpi-icon" style="background: rgba(238, 242, 255, 0.88); color: #4338ca">
          <el-icon><Reading /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">活跃教学班级</div>
          <div class="kpi-value">
            <CountUp :value="overview?.active_class_count ?? 0" />
          </div>
          <div class="kpi-sub">已维护班级数量</div>
        </div>
        <div class="kpi-icon" style="background: rgba(240, 253, 244, 0.88); color: #16a34a">
          <el-icon><OfficeBuilding /></el-icon>
        </div>
      </div>

      <div
        class="kpi-card border-beam-hover clickable-card"
        v-spotlight
        @click="router.push('/admin/courses/permissions')"
      >
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">课程权限配置</div>
          <div class="kpi-value">
            <CountUp :value="overview?.course_count ?? 0" />
          </div>
          <div class="kpi-sub">分配教师权限与按班批量注册</div>
        </div>
        <div class="kpi-icon" style="background: rgba(255, 251, 235, 0.88); color: #d97706">
          <el-icon><Key /></el-icon>
        </div>
      </div>
    </div>

    <!-- Quick Actions & Recent Courses -->
    <div class="overview-lower">
      <div class="surface-card">
        <div class="section-header">
          <h2 class="section-title">近期课程概览</h2>
          <el-button link type="primary" @click="router.push('/admin/courses/permissions')">
            管理全部课程
            <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>

        <el-table :data="overview?.recent_courses || []" stripe border style="width: 100%">
          <el-table-column prop="course_code" label="课程编号" width="120" />
          <el-table-column prop="title" label="课程名称" min-width="180" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="course-title-cell">{{ row.title }}</span>
            </template>
          </el-table-column>
          <el-table-column label="学分 / 学时" width="125">
            <template #default="{ row }">
              {{ row.credit ?? '-' }} 学分 / {{ row.total_hours ?? '-' }} 学时
            </template>
          </el-table-column>
          <el-table-column label="授课教师" min-width="140">
            <template #default="{ row }">
              <div class="tag-wrap">
                <el-tag
                  v-for="teacher in row.teacher_names || []"
                  :key="teacher"
                  size="small"
                  effect="plain"
                >
                  {{ teacher }}
                </el-tag>
                <span v-if="!row.teacher_names?.length" class="muted-text">待分配</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="选课人数" width="120">
            <template #default="{ row }">
              <el-tag size="small" type="success" effect="light">
                在修 {{ row.enrolled_count ?? 0 }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="95">
            <template #default="{ row }">
              <el-tag
                size="small"
                :type="row.status === 'active' || row.status === 'published' ? 'success' : 'info'"
              >
                {{ formatCourseStatus(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                @click="router.push({ path: '/admin/courses/permissions', query: { courseId: String(row.id) } })"
              >
                权限分配
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="surface-card quick-panel">
        <div class="section-header">
          <h2 class="section-title">高频教务入口</h2>
        </div>

        <div class="quick-list">
          <div class="quick-item" @click="router.push('/admin/users')">
            <div class="quick-item-icon" style="background: #eaf0f8; color: #1b365d">
              <el-icon :size="20"><User /></el-icon>
            </div>
            <div class="quick-item-body">
              <div class="quick-item-title">用户账号与分班维护</div>
              <div class="quick-item-desc">按角色/专业/班级检索，维护师生账号与启停状态</div>
            </div>
            <el-icon class="quick-arrow"><ArrowRight /></el-icon>
          </div>

          <div class="quick-item" @click="router.push('/admin/courses/permissions')">
            <div class="quick-item-icon" style="background: #f0fdfa; color: #0d9488">
              <el-icon :size="20"><Key /></el-icon>
            </div>
            <div class="quick-item-body">
              <div class="quick-item-title">课程建设与多教师授权</div>
              <div class="quick-item-desc">创建编辑课程信息、分配主讲/协同教师权限</div>
            </div>
            <el-icon class="quick-arrow"><ArrowRight /></el-icon>
          </div>

          <div class="quick-item" @click="router.push('/admin/courses/permissions')">
            <div class="quick-item-icon" style="background: #fffbeb; color: #d97706">
              <el-icon :size="20"><Finished /></el-icon>
            </div>
            <div class="quick-item-body">
              <div class="quick-item-title">按班级批量注册授权</div>
              <div class="quick-item-desc">一键按预置教学班批量导入学生课程学习权限</div>
            </div>
            <el-icon class="quick-arrow"><ArrowRight /></el-icon>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import CountUp from '@/components/CountUp.vue'
import { getAdminOverviewApi } from '@/api/overview'
import type { AdminOverviewData } from '@/types'

const router = useRouter()
const loading = ref(false)
const loadError = ref('')
const overview = ref<AdminOverviewData | null>(null)

function formatCourseStatus(status?: string) {
  if (status === 'active' || status === 'published') return '开课中'
  if (status === 'archived') return '已归档'
  if (status === 'draft') return '草稿'
  return status || '开课中'
}

async function loadOverview() {
  loading.value = true
  loadError.value = ''
  try {
    overview.value = await getAdminOverviewApi()
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '加载平台总览数据失败，请重试'
  } finally {
    loading.value = false
  }
}

onMounted(loadOverview)
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.clickable-card {
  cursor: pointer;
}

.overview-lower {
  display: grid;
  grid-template-columns: minmax(0, 1.75fr) minmax(300px, 1fr);
  gap: 20px;
  align-items: start;
}

.course-title-cell {
  font-weight: 600;
  color: var(--navy-800);
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.muted-text {
  color: var(--text-muted);
  font-size: 12px;
}

.quick-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.quick-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px;
  border: 1px solid rgba(255, 255, 255, 0.85);
  border-radius: var(--radius-md);
  background: var(--glass-inner-bg);
  box-shadow: 0 2px 10px rgba(27, 54, 93, 0.04);
  cursor: pointer;
  transition: all 0.18s ease;
}

.quick-item:hover {
  border-color: rgba(47, 90, 148, 0.35);
  background: rgba(255, 255, 255, 0.88);
}

.quick-item-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.quick-item-body {
  flex: 1;
  min-width: 0;
}

.quick-item-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 3px;
}

.quick-item-desc {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.45;
}

.quick-arrow {
  color: var(--text-muted);
}

@media (max-width: 1080px) {
  .overview-lower {
    grid-template-columns: 1fr;
  }
}
</style>
