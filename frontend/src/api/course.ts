import { request } from '@/utils/request'
import type {
  ChapterNode,
  CourseEnrollmentItem,
  CourseInfo,
  DifficultyLevel,
  EnrollmentStatus,
  KnowledgePoint,
  PaginatedData
} from '@/types'

export async function listMyCoursesApi(): Promise<CourseInfo[]> {
  const res = await request<CourseInfo[] | { items: CourseInfo[] }>({
    url: '/courses/my',
    method: 'GET',
    params: { page: 1, page_size: 100 }
  })
  return Array.isArray(res) ? res : res?.items || []
}

export function getCourseDetailApi(courseId: number) {
  return request<CourseInfo>({
    url: `/courses/${courseId}`,
    method: 'GET'
  })
}

export function requestEnrollCourseApi(courseId: number) {
  return request<unknown>({
    url: `/courses/${courseId}/enroll-request`,
    method: 'POST'
  })
}

export function listTeacherCourseEnrollmentsApi(
  courseId: number,
  params: { status?: EnrollmentStatus | ''; keyword?: string; page?: number; page_size?: number } = {}
) {
  const cleanParams: Record<string, unknown> = {}
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      cleanParams[k] = v
    }
  })
  return request<PaginatedData<CourseEnrollmentItem>>({
    url: `/courses/${courseId}/enrollments`,
    method: 'GET',
    params: cleanParams
  })
}

export function reviewCourseEnrollmentApi(
  courseId: number,
  enrollmentId: number,
  status: 'enrolled' | 'rejected'
) {
  return request<CourseEnrollmentItem>({
    url: `/courses/${courseId}/enrollments/${enrollmentId}`,
    method: 'PUT',
    data: { status }
  })
}

export async function listCourseChaptersApi(courseId: number): Promise<ChapterNode[]> {
  const res = await request<ChapterNode[] | { items: ChapterNode[] }>({
    url: `/courses/${courseId}/chapters`,
    method: 'GET'
  })
  return Array.isArray(res) ? res : res?.items || []
}

export interface ChapterPayload {
  parent_id?: number | null
  title: string
  week_no?: number | null
  summary?: string | null
  sort_order?: number
}

export function createChapterApi(courseId: number, data: ChapterPayload) {
  return request<ChapterNode>({
    url: `/courses/${courseId}/chapters`,
    method: 'POST',
    data
  })
}

export function updateChapterApi(chapterId: number, data: Partial<ChapterPayload>) {
  return request<ChapterNode>({
    url: `/chapters/${chapterId}`,
    method: 'PUT',
    data
  })
}

export function deleteChapterApi(chapterId: number) {
  return request<null>({
    url: `/chapters/${chapterId}`,
    method: 'DELETE'
  })
}

export interface KnowledgePointPayload {
  name: string
  description?: string | null
  difficulty?: DifficultyLevel
  sort_order?: number
}

export function createKnowledgePointApi(chapterId: number, data: KnowledgePointPayload) {
  return request<KnowledgePoint>({
    url: `/chapters/${chapterId}/knowledge-points`,
    method: 'POST',
    data
  })
}

export function updateKnowledgePointApi(kpId: number, data: Partial<KnowledgePointPayload>) {
  return request<KnowledgePoint>({
    url: `/knowledge-points/${kpId}`,
    method: 'PUT',
    data
  })
}

export function deleteKnowledgePointApi(kpId: number) {
  return request<null>({
    url: `/knowledge-points/${kpId}`,
    method: 'DELETE'
  })
}
