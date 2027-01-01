<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">我的课程</h1>
      </div>
      <div class="toolbar">
        <el-input
          v-model.trim="keyword"
          placeholder="搜索课程名称或编号"
          prefix-icon="Search"
          clearable
          style="width: 230px"
        />
        <el-button type="primary" plain @click="router.push('/student/recommendations')">
          <el-icon><Compass /></el-icon>
          发现推荐课程
        </el-button>
      </div>
    </div>

    <div v-loading="loading">
      <div v-if="filteredCourses.length" class="course-grid">
        <div
          v-for="course in filteredCourses"
          :key="course.id"
          class="course-card border-beam-hover"
          v-spotlight="{ maxTilt: 2.4 }"
          @click="enterCourse(course.id)"
        >
          <span class="beam-ring" aria-hidden="true" />
          <div class="card-top">
            <span class="code-pill">{{ course.course_code }}</span>
            <span class="credit-meta">{{ course.credit ?? 0 }} 学分 · {{ course.total_hours ?? 0 }} 学时</span>
          </div>

          <h3 class="card-title">{{ course.title }}</h3>
          <p class="card-desc ellipsis-2">
            {{ course.description || '点击进入课程学习工作台查阅教学课件、观看教学录像并同步学习进度。' }}
          </p>

          <div v-if="course.teachers?.length" class="teacher-line">
            <el-icon><User /></el-icon>
            <span>任课教师：{{ course.teachers.map((t) => t.real_name).join('、') }}</span>
          </div>

          <div class="progress-block">
            <div class="progress-meta">
              <span>学习进度</span>
              <span class="progress-val">
                {{ course.completed_resources ?? 0 }}/{{ course.total_resources ?? course.resource_count ?? 0 }}
                ({{ Math.round(course.progress_percent ?? 0) }}%)
              </span>
            </div>
            <el-progress
              :percentage="Math.min(100, Math.round(course.progress_percent ?? 0))"
              :stroke-width="7"
              :show-text="false"
              color="#1b365d"
            />
          </div>

          <div class="card-footer">
            <span>进入课程学习工作台</span>
            <el-icon><ArrowRight /></el-icon>
          </div>
        </div>
      </div>

      <div v-else class="surface-card">
        <el-empty description="您暂未注册任何课程，可前往课程推荐页浏览并申请选课">
          <el-button type="primary" @click="router.push('/student/recommendations')">
            前往课程推荐
          </el-button>
        </el-empty>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listMyCoursesApi } from '@/api/course'
import type { CourseInfo } from '@/types'

const router = useRouter()
const loading = ref(false)
const keyword = ref('')
const courses = ref<CourseInfo[]>([])

const filteredCourses = computed(() => {
  const kw = keyword.value.toLowerCase()
  if (!kw) return courses.value
  return courses.value.filter(
    (c) =>
      c.title.toLowerCase().includes(kw) ||
      c.course_code.toLowerCase().includes(kw) ||
      (c.description || '').toLowerCase().includes(kw)
  )
})

async function loadCourses() {
  loading.value = true
  try {
    courses.value = await listMyCoursesApi()
  } finally {
    loading.value = false
  }
}

function enterCourse(courseId: number) {
  router.push(`/student/courses/${courseId}/resources`)
}

onMounted(loadCourses)
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 10px;
}

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.code-pill {
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 3px 9px;
  border-radius: 6px;
}

.credit-meta {
  font-size: 12px;
  color: var(--text-muted);
}

.card-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
}

.card-desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-secondary);
  min-height: 40px;
}

.teacher-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.progress-block {
  background: var(--glass-inner-tint);
  border: 1px solid rgba(191, 219, 254, 0.45);
  padding: 10px 12px;
  border-radius: 10px;
}

.progress-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 6px;
}

.progress-val {
  font-weight: 600;
  color: var(--navy-800);
}

.card-footer {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid var(--border-light);
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
  color: var(--navy-800);
}
</style>
