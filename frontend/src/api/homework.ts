import axios from 'axios'
import { getStoredToken, request } from '@/utils/request'
import type {
  HomeworkItem,
  HomeworkSubmissionBrief,
  HomeworkSubmissionsResponse,
  PendingHomeworkItem,
  TeacherSubmissionItem
} from '@/types'

export function getPendingHomeworksApi() {
  return request<{ items: PendingHomeworkItem[]; total: number }>({
    url: '/homeworks/pending',
    method: 'get'
  })
}

export function getCourseHomeworksApi(courseId: number, chapterId?: number) {
  return request<{ items: HomeworkItem[]; total: number }>({
    url: `/courses/${courseId}/homeworks`,
    method: 'get',
    params: chapterId ? { chapter_id: chapterId } : undefined
  })
}

export function createHomeworkApi(
  courseId: number,
  data: {
    chapter_id?: number | null
    knowledge_point_id?: number | null
    title: string
    description: string
    reference_answer?: string | null
    grading_rubric?: string | null
    max_score: number
    allow_attachment: boolean
    deadline_at: string
  }
) {
  return request<HomeworkItem>({
    url: `/courses/${courseId}/homeworks`,
    method: 'post',
    data
  })
}

export function getHomeworkDetailApi(homeworkId: number) {
  return request<HomeworkItem>({
    url: `/homeworks/${homeworkId}`,
    method: 'get'
  })
}

export function updateHomeworkApi(
  homeworkId: number,
  data: Partial<{
    chapter_id: number | null
    knowledge_point_id: number | null
    title: string
    description: string
    reference_answer: string | null
    grading_rubric: string | null
    max_score: number
    allow_attachment: boolean
    deadline_at: string
  }>
) {
  return request<HomeworkItem>({
    url: `/homeworks/${homeworkId}`,
    method: 'put',
    data
  })
}

export function deleteHomeworkApi(homeworkId: number) {
  return request<null>({
    url: `/homeworks/${homeworkId}`,
    method: 'delete'
  })
}

export function submitHomeworkApi(homeworkId: number, formData: FormData) {
  return request<HomeworkSubmissionBrief>({
    url: `/homeworks/${homeworkId}/submissions`,
    method: 'post',
    data: formData
  })
}

export function getMySubmissionApi(homeworkId: number) {
  return request<HomeworkSubmissionBrief | null>({
    url: `/homeworks/${homeworkId}/submissions/my`,
    method: 'get'
  })
}

export function getHomeworkSubmissionsApi(
  homeworkId: number,
  params?: { class_id?: number; class_name?: string; status?: string; keyword?: string }
) {
  return request<HomeworkSubmissionsResponse>({
    url: `/homeworks/${homeworkId}/submissions`,
    method: 'get',
    params
  })
}

export function gradeSubmissionApi(
  submissionId: number,
  data: { final_score: number; teacher_comment?: string; action: 'publish' | 'save_draft' }
) {
  return request<TeacherSubmissionItem>({
    url: `/submissions/${submissionId}/grade`,
    method: 'put',
    data
  })
}

function triggerBlobDownload(blob: Blob, fallbackName: string, contentDisposition?: string) {
  let filename = fallbackName
  if (contentDisposition) {
    const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i)
    if (utf8Match?.[1]) {
      filename = decodeURIComponent(utf8Match[1])
    } else {
      const asciiMatch = contentDisposition.match(/filename="?([^"]+)"?/i)
      if (asciiMatch?.[1]) filename = asciiMatch[1]
    }
  }
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

export async function exportHomeworkSubmissionsZipApi(
  homeworkId: number,
  params?: { class_id?: number; class_name?: string }
) {
  const token = getStoredToken()
  const resp = await axios.get(`/api/v1/homeworks/${homeworkId}/submissions/export`, {
    params,
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  })
  triggerBlobDownload(
    resp.data,
    `homework_${homeworkId}_submissions.zip`,
    resp.headers['content-disposition']
  )
}

export async function downloadSubmissionAttachmentApi(submissionId: number, fallbackName?: string) {
  const token = getStoredToken()
  const resp = await axios.get(`/api/v1/submissions/${submissionId}/attachment`, {
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  })
  triggerBlobDownload(
    resp.data,
    fallbackName || `submission_${submissionId}_attachment`,
    resp.headers['content-disposition']
  )
}
