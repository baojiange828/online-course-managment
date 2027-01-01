<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">教学概览</h1>
      </div>
      <div class="header-actions">
        <el-button plain @click="loadOverview">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="router.push('/teacher/courses')">
          <el-icon><Reading /></el-icon>
          进入我的授课课程
        </el-button>
      </div>
    </div>

    <!-- 4 KPI Cards -->
    <div class="kpi-grid fx-wake-in">
      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">负责授课数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.course_count ?? 0" />
          </div>
          <div class="kpi-sub">当前已授权课程</div>
        </div>
        <div class="kpi-icon" style="background: rgba(234, 240, 248, 0.85); color: #1b365d">
          <el-icon><Reading /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">授课学生总数</div>
          <div class="kpi-value">
            <CountUp :value="overview?.total_students ?? 0" />
          </div>
          <div class="kpi-sub">各课程已注册学生人次</div>
        </div>
        <div class="kpi-icon" style="background: rgba(230, 244, 255, 0.88); color: #2b6cb0">
          <el-icon><User /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">待审批选课申请</div>
          <div
            class="kpi-value"
            :style="{ color: (overview?.pending_enrollment_count ?? 0) > 0 ? '#d97706' : '#1b365d' }"
          >
            <CountUp :value="overview?.pending_enrollment_count ?? 0" />
          </div>
          <div class="kpi-sub">学生自主选课待任课教师审批</div>
        </div>
        <div class="kpi-icon" style="background: rgba(255, 251, 235, 0.88); color: #d97706">
          <el-icon><BellFilled /></el-icon>
        </div>
      </div>

      <div class="kpi-card border-beam-hover" v-spotlight>
        <span class="beam-ring" aria-hidden="true" />
        <div>
          <div class="kpi-label">已上传教学资源</div>
          <div class="kpi-value">
            <CountUp :value="overview?.resource_count ?? 0" />
          </div>
          <div class="kpi-sub">课件 / 文档 / 音视频总数</div>
        </div>
        <div class="kpi-icon" style="background: rgba(240, 253, 250, 0.88); color: #0d9488">
          <el-icon><FolderOpened /></el-icon>
        </div>
      </div>
    </div>

    <!-- Teaching Courses Grid -->
    <div class="surface-card">
      <div class="section-header">
        <h2 class="section-title">所授课程快捷入口</h2>
        <el-button link type="primary" @click="router.push('/teacher/courses')">
          查看全部课程
          <el-icon><ArrowRight /></el-icon>
        </el-button>
      </div>

      <div v-if="overview?.courses?.length" class="course-grid">
        <div
          v-for="course in overview.courses"
          :key="course.id"
          class="course-card border-beam-hover"
          v-spotlight="{ maxTilt: 2.4 }"
          @click="enterCourse(course.id)"
        >
          <span class="beam-ring" aria-hidden="true" />
          <div class="course-card-top">
            <span class="course-code-tag">{{ course.course_code }}</span>
            <div style="display: flex; gap: 6px; align-items: center">
              <el-tag
                v-if="(course.pending_enrollment_count || 0) > 0"
                type="danger"
                size="small"
                effect="light"
                style="cursor: pointer"
                @click.stop="router.push(`/teacher/courses/${course.id}/enrollments`)"
              >
                待审选课 {{ course.pending_enrollment_count }}
              </el-tag>
              <el-tag
                v-if="course.pending_grading_count > 0"
                type="warning"
                size="small"
                effect="light"
                style="cursor: pointer"
                @click.stop="router.push(`/teacher/courses/${course.id}/homeworks`)"
              >
                待评阅 {{ course.pending_grading_count }}
              </el-tag>
            </div>
          </div>

          <div class="course-card-title">{{ course.title }}</div>

          <div class="course-metrics">
            <div class="metric-pill">
              <el-icon><User /></el-icon>
              <span>{{ course.student_count }} 名学生</span>
            </div>
            <div class="metric-pill">
              <el-icon><FolderOpened /></el-icon>
              <span>{{ course.resource_count }} 份资源</span>
            </div>
          </div>

          <div class="course-card-footer">
            <span class="enter-hint">进入单课教学工作台</span>
            <el-icon><ArrowRight /></el-icon>
          </div>
        </div>
      </div>

      <el-empty v-else description="暂未分配授课课程，请联系管理员在课程与权限分配页授权" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import CountUp from '@/components/CountUp.vue'
import { getTeacherOverviewApi } from '@/api/overview'
import type { TeacherOverviewData } from '@/types'

const router = useRouter()
const loading = ref(false)
const overview = ref<TeacherOverviewData | null>(null)

async function loadOverview() {
  loading.value = true
  try {
    overview.value = await getTeacherOverviewApi()
  } catch {
    // Error toast handled by interceptor
  } finally {
    loading.value = false
  }
}

function enterCourse(courseId: number) {
  router.push(`/teacher/courses/${courseId}/resources`)
}

onMounted(loadOverview)
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.course-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.course-code-tag {
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 3px 9px;
  border-radius: 6px;
}

.course-card-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.35;
}

.course-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--glass-inner-tint);
  border: 1px solid rgba(191, 219, 254, 0.45);
}

.metric-pill {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: var(--text-secondary);
}

.course-card-footer {
  margin-top: auto;
  padding-top: 8px;
  border-top: 1px solid var(--border-light);
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
  color: var(--navy-800);
}
</style>
