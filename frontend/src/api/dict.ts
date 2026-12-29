import { request } from '@/utils/request'
import type { ClassDetailItem, MajorsTreeResponse } from '@/types'

export function getMajorsTreeApi() {
  return request<MajorsTreeResponse>({
    url: '/dict/majors-tree',
    method: 'GET'
  })
}

export function listClassesApi(majorId?: number) {
  return request<{ items: ClassDetailItem[] }>({
    url: '/dict/classes',
    method: 'GET',
    params: majorId ? { major_id: majorId } : undefined
  })
}
