import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getCourseDetailApi } from '@/api/course'
import type { CourseInfo } from '@/types'

export const useCourseContextStore = defineStore('courseContext', () => {
  const currentCourse = ref<CourseInfo | null>(null)
  const loading = ref(false)

  async function loadCourse(courseId: number, force = false) {
    if (!force && currentCourse.value?.id === courseId) {
      return currentCourse.value
    }
    loading.value = true
    try {
      const detail = await getCourseDetailApi(courseId)
      currentCourse.value = detail
      return detail
    } finally {
      loading.value = false
    }
  }

  function clearCourse() {
    currentCourse.value = null
  }

  return {
    currentCourse,
    loading,
    loadCourse,
    clearCourse
  }
})
