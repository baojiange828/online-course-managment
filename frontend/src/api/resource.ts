import { request } from '@/utils/request'
import type {
  CourseResource,
  MediaTokenResponse,
  PaginatedData,
  ResourceProgress
} from '@/types'

export async function listCourseResourcesApi(
  courseId: number,
  params: { chapter_id?: number; resource_type?: string; page?: number; page_size?: number } = {}
): Promise<CourseResource[]> {
  const cleanParams: Record<string, unknown> = {}
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      cleanParams[k] = v
    }
  })
  const res = await request<CourseResource[] | PaginatedData<CourseResource>>({
    url: `/courses/${courseId}/resources`,
    method: 'GET',
    params: cleanParams
  })
  return Array.isArray(res) ? res : res?.items || []
}

export function uploadCourseResourceApi(courseId: number, formData: FormData) {
  return request<CourseResource>({
    url: `/courses/${courseId}/resources`,
    method: 'POST',
    data: formData,
    timeout: 120000
  })
}

export interface UpdateResourcePayload {
  title?: string
  resource_type?: string
  chapter_id?: number
  knowledge_point_id?: number | null
  transcript_text?: string | null
}

export function updateCourseResourceApi(resourceId: number, data: UpdateResourcePayload) {
  return request<CourseResource>({
    url: `/resources/${resourceId}`,
    method: 'PUT',
    data
  })
}

export function deleteCourseResourceApi(resourceId: number) {
  return request<null>({
    url: `/resources/${resourceId}`,
    method: 'DELETE'
  })
}

export function getResourceMediaTokenApi(resourceId: number) {
  return request<MediaTokenResponse>({
    url: `/resources/${resourceId}/media-token`,
    method: 'GET'
  })
}

export function updateResourceProgressApi(
  resourceId: number,
  payload: { is_completed?: boolean; last_position_sec?: number }
) {
  return request<ResourceProgress>({
    url: `/resources/${resourceId}/progress`,
    method: 'PUT',
    data: payload
  })
}

export interface ResourceIndexResponse {
  resource_id: number
  course_id?: number
  vector_status: 'pending' | 'indexed' | 'failed' | 'not_applicable'
  chunk_count?: number
  is_scanned_pdf?: boolean
  message?: string
}

export function reindexResourceApi(resourceId: number) {
  return request<ResourceIndexResponse>({
    url: `/resources/${resourceId}/index`,
    method: 'POST',
    timeout: 120000
  })
}
