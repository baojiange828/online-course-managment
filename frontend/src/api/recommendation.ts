import { request } from '@/utils/request'
import type { RecommendationCourseItem } from '@/types'

export async function getRecommendedCoursesApi(): Promise<RecommendationCourseItem[]> {
  const res = await request<{ items: RecommendationCourseItem[] } | RecommendationCourseItem[]>({
    url: '/recommendations/courses',
    method: 'GET'
  })
  return Array.isArray(res) ? res : res?.items || []
}
