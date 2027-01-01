<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">我的授课课程</h1>
      </div>
      <div class="toolbar">
        <el-input
          v-model.trim="keyword"
          placeholder="搜索课程编号或名称"
          prefix-icon="Search"
          clearable
          style="width: 240px"
        />
        <el-button plain @click="loadCourses">
          <el-icon><Refresh /></el-icon>
          刷新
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
            <span class="code-badge">{{ course.course_code }}</span>
            <div class="badges-right">
              <el-tag v-if="course.is_lead" type="primary" size="small" effect="dark">主讲</el-tag>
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
                v-if="(course.pending_grading_count || 0) > 0"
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

          <h3 class="card-title">{{ course.title }}</h3>
          <p class="card-desc ellipsis-2">{{ course.description || '点击进入课程工作台管理章节目录、知识点与多形态教学资源。' }}</p>

          <div class="card-meta-row">
            <span>{{ course.credit ?? '-' }} 学分</span>
            <span>{{ course.total_hours ?? '-' }} 学时</span>
            <span v-if="course.student_count !== undefined">{{ course.student_count }} 名学生</span>
            <span v-if="course.resource_count !== undefined">{{ course.resource_count }} 份资源</span>
          </div>

          <div v-if="course.tags?.length" class="card-tags">
            <el-tag v-for="t in course.tags.slice(0, 4)" :key="t" size="small" effect="plain">
              {{ t }}
            </el-tag>
          </div>

          <div class="card-footer">
            <span>进入章节与资源管理</span>
            <el-icon><ArrowRight /></el-icon>
          </div>
        </div>
      </div>

      <div v-else class="surface-card">
        <el-empty description="暂无匹配的授课课程" />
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
  router.push(`/teacher/courses/${courseId}/resources`)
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

.code-badge {
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 3px 9px;
  border-radius: 6px;
}

.badges-right {
  display: flex;
  gap: 6px;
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

.card-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.card-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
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
