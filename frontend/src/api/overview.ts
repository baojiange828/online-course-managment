import { request } from '@/utils/request'
import type { AdminOverviewData, StudentOverviewData, TeacherOverviewData } from '@/types'

export function getAdminOverviewApi() {
  return request<AdminOverviewData>({
    url: '/admin/overview',
    method: 'GET'
  })
}

export function getTeacherOverviewApi() {
  return request<TeacherOverviewData>({
    url: '/teacher/overview',
    method: 'GET'
  })
}

export function getStudentOverviewApi() {
  return request<StudentOverviewData>({
    url: '/student/overview',
    method: 'GET'
  })
}
