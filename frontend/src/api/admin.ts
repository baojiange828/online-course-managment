import { request } from '@/utils/request'
import type {
  CourseEnrollmentItem,
  CourseInfo,
  EnrollmentStatus,
  PaginatedData,
  UserInfo,
  UserRole
} from '@/types'

export interface UserQueryParams {
  role?: UserRole | ''
  major?: string
  class_name?: string
  keyword?: string
  is_active?: boolean
  page?: number
  page_size?: number
}

export interface CreateUserPayload {
  username: string
  password: string
  real_name: string
  role: UserRole
  user_code: string
  major?: string | null
  class_name?: string | null
  email?: string | null
  phone?: string | null
  is_active?: boolean
}

export interface UpdateUserPayload {
  real_name?: string
  role?: UserRole
  user_code?: string
  major?: string | null
  class_name?: string | null
  email?: string | null
  phone?: string | null
  is_active?: boolean
  password?: string
}

export function listUsersApi(params: UserQueryParams) {
  const cleanParams: Record<string, unknown> = {}
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      cleanParams[k] = v
    }
  })
  return request<PaginatedData<UserInfo>>({
    url: '/admin/users',
    method: 'GET',
    params: cleanParams
  })
}

export function createUserApi(data: CreateUserPayload) {
  return request<UserInfo>({
    url: '/admin/users',
    method: 'POST',
    data
  })
}

export function updateUserApi(userId: number, data: UpdateUserPayload) {
  return request<UserInfo>({
    url: `/admin/users/${userId}`,
    method: 'PUT',
    data
  })
}

export function deleteUserApi(userId: number) {
  return request<null>({
    url: `/admin/users/${userId}`,
    method: 'DELETE'
  })
}

export interface CourseQueryParams {
  keyword?: string
  status?: string
  page?: number
  page_size?: number
}

export interface CourseFormPayload {
  course_code: string
  title: string
  description?: string | null
  syllabus_content?: string | null
  target_majors?: string[]
  tags?: string[]
  prerequisite_ids?: number[]
  credit?: number
  total_hours?: number
  status?: string
}

export function listAdminCoursesApi(params: CourseQueryParams = {}) {
  const cleanParams: Record<string, unknown> = {}
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      cleanParams[k] = v
    }
  })
  return request<PaginatedData<CourseInfo>>({
    url: '/admin/courses',
    method: 'GET',
    params: cleanParams
  })
}

export function createCourseApi(data: CourseFormPayload) {
  return request<CourseInfo>({
    url: '/admin/courses',
    method: 'POST',
    data
  })
}

export function updateCourseApi(courseId: number, data: Partial<CourseFormPayload>) {
  return request<CourseInfo>({
    url: `/admin/courses/${courseId}`,
    method: 'PUT',
    data
  })
}

export function deleteCourseApi(courseId: number) {
  return request<null>({
    url: `/admin/courses/${courseId}`,
    method: 'DELETE'
  })
}

export function assignCourseTeachersApi(
  courseId: number,
  teachers: Array<{ teacher_id: number; is_lead: boolean }>
) {
  return request<unknown>({
    url: `/admin/courses/${courseId}/teachers`,
    method: 'PUT',
    data: { teachers }
  })
}

export function listCourseEnrollmentsApi(
  courseId: number,
  params: { status?: EnrollmentStatus | ''; class_name?: string; page?: number; page_size?: number } = {}
) {
  const cleanParams: Record<string, unknown> = {}
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      cleanParams[k] = v
    }
  })
  return request<PaginatedData<CourseEnrollmentItem> | CourseEnrollmentItem[]>({
    url: `/admin/courses/${courseId}/enrollments`,
    method: 'GET',
    params: cleanParams
  })
}

export function batchEnrollCourseApi(
  courseId: number,
  payload: { mode: 'by_class' | 'by_students'; class_name?: string; student_ids?: number[] }
) {
  return request<{ affected_count?: number; enrolled_count?: number } | unknown>({
    url: `/admin/courses/${courseId}/enrollments`,
    method: 'POST',
    data: payload
  })
}

export function reviewEnrollmentApi(enrollmentId: number, status: 'enrolled' | 'rejected') {
  return request<CourseEnrollmentItem>({
    url: `/admin/enrollments/${enrollmentId}`,
    method: 'PUT',
    data: { status }
  })
}
