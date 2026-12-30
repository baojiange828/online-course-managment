import axios from 'axios'
import { getStoredToken, request } from '@/utils/request'
import type {
  DifficultyLevel,
  PaginatedData,
  QuestionItem,
  QuestionOptionItem,
  QuestionType,
  QuizAttemptDetail,
  QuizAttemptListItem,
  QuizDetail,
  QuizItem,
  QuizStatus,
  StudentCourseGradesData,
  TeacherCourseGradeStatsData
} from '@/types'

// ---------------- Question Bank ----------------
export function getQuestionsApi(
  courseId: number,
  params?: {
    chapter_id?: number
    knowledge_point_id?: number
    question_type?: QuestionType | ''
    difficulty?: DifficultyLevel | ''
    keyword?: string
    page?: number
    page_size?: number
  }
) {
  return request<PaginatedData<QuestionItem>>({
    url: `/courses/${courseId}/questions`,
    method: 'get',
    params
  })
}

export function createQuestionApi(
  courseId: number,
  data: {
    chapter_id: number
    knowledge_point_id: number
    question_type: QuestionType
    stem: string
    options_json?: QuestionOptionItem[] | null
    answer_json: unknown
    analysis?: string | null
    difficulty: DifficultyLevel
  }
) {
  return request<QuestionItem>({
    url: `/courses/${courseId}/questions`,
    method: 'post',
    data
  })
}

export function updateQuestionApi(
  questionId: number,
  data: Partial<{
    chapter_id: number
    knowledge_point_id: number
    question_type: QuestionType
    stem: string
    options_json: QuestionOptionItem[] | null
    answer_json: unknown
    analysis: string | null
    difficulty: DifficultyLevel
  }>
) {
  return request<QuestionItem>({
    url: `/questions/${questionId}`,
    method: 'put',
    data
  })
}

export function deleteQuestionApi(questionId: number) {
  return request<null>({
    url: `/questions/${questionId}`,
    method: 'delete'
  })
}

// ---------------- Quizzes ----------------
export function autoPreviewQuizApi(
  courseId: number,
  auto_rules: Array<{
    question_type?: QuestionType | null
    count: number
    score_per_question: number
    difficulty?: DifficultyLevel | null
    knowledge_point_ids?: number[] | null
  }>
) {
  return request<{
    items: Array<{ question_id: number; score: number; sort_order: number; question: QuestionItem }>
    total_score: number
  }>({
    url: `/courses/${courseId}/quizzes/auto-preview`,
    method: 'post',
    data: { auto_rules }
  })
}

export function getCourseQuizzesApi(courseId: number) {
  return request<{ items: QuizItem[]; total: number }>({
    url: `/courses/${courseId}/quizzes`,
    method: 'get'
  })
}

export function createQuizApi(
  courseId: number,
  data: {
    chapter_id?: number | null
    title: string
    description?: string | null
    start_at: string
    end_at: string
    duration_minutes: number
    max_attempts: number
    status: QuizStatus
    questions?: Array<{ question_id: number; score: number; sort_order?: number }>
    auto_rules?: Array<{
      question_type?: QuestionType | null
      count: number
      score_per_question: number
      difficulty?: DifficultyLevel | null
      knowledge_point_ids?: number[] | null
    }>
  }
) {
  return request<QuizDetail>({
    url: `/courses/${courseId}/quizzes`,
    method: 'post',
    data
  })
}

export function getQuizDetailApi(quizId: number) {
  return request<QuizDetail>({
    url: `/quizzes/${quizId}`,
    method: 'get'
  })
}

export function updateQuizApi(
  quizId: number,
  data: Partial<{
    chapter_id: number | null
    title: string
    description: string | null
    start_at: string
    end_at: string
    duration_minutes: number
    max_attempts: number
    status: QuizStatus
    questions: Array<{ question_id: number; score: number; sort_order?: number }>
  }>
) {
  return request<QuizDetail>({
    url: `/quizzes/${quizId}`,
    method: 'put',
    data
  })
}

export function deleteQuizApi(quizId: number) {
  return request<null>({
    url: `/quizzes/${quizId}`,
    method: 'delete'
  })
}

// ---------------- Attempts ----------------
export function startQuizAttemptApi(quizId: number) {
  return request<QuizAttemptDetail>({
    url: `/quizzes/${quizId}/attempts`,
    method: 'post'
  })
}

export function getQuizAttemptsApi(quizId: number) {
  return request<{ items: QuizAttemptListItem[]; total: number }>({
    url: `/quizzes/${quizId}/attempts`,
    method: 'get'
  })
}

export function getAttemptDetailApi(attemptId: number) {
  return request<QuizAttemptDetail>({
    url: `/quiz-attempts/${attemptId}`,
    method: 'get'
  })
}

export function saveQuizAttemptDraftApi(
  attemptId: number,
  answers: Array<{ question_id: number; answer: unknown }>
) {
  return request<{ attempt_id: number; saved_count: number; status: string }>({
    url: `/quiz-attempts/${attemptId}/draft`,
    method: 'put',
    data: { answers }
  })
}

export function submitQuizAttemptApi(
  attemptId: number,
  answers: Array<{ question_id: number; answer: unknown }>
) {
  return request<QuizAttemptDetail>({
    url: `/quiz-attempts/${attemptId}/submit`,
    method: 'post',
    data: { answers }
  })
}

export function gradeQuizAttemptApi(
  attemptId: number,
  items: Array<{
    question_id: number
    score: number
    is_correct?: boolean
    teacher_feedback?: string
  }>
) {
  return request<QuizAttemptDetail>({
    url: `/quiz-attempts/${attemptId}/grade`,
    method: 'put',
    data: { items }
  })
}

// ---------------- Grades & Export ----------------
export function getMyCourseGradesApi(courseId: number) {
  return request<StudentCourseGradesData>({
    url: `/courses/${courseId}/grades/my`,
    method: 'get'
  })
}

export function getTeacherCourseGradeStatsApi(courseId: number, classId?: number) {
  return request<TeacherCourseGradeStatsData>({
    url: `/courses/${courseId}/grades/stats`,
    method: 'get',
    params: classId ? { class_id: classId } : undefined
  })
}

export async function exportCourseGradesApi(
  courseId: number,
  format: 'csv' | 'xlsx',
  classId?: number
) {
  const token = getStoredToken()
  const resp = await axios.get(`/api/v1/courses/${courseId}/grades/export`, {
    params: { format, ...(classId ? { class_id: classId } : {}) },
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  })
  const cd = resp.headers['content-disposition'] as string | undefined
  let filename = `course_${courseId}_grades.${format}`
  if (cd) {
    const m = cd.match(/filename\*=UTF-8''([^;]+)/i)
    if (m?.[1]) filename = decodeURIComponent(m[1])
  }
  const url = window.URL.createObjectURL(resp.data)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  window.URL.revokeObjectURL(url)
}
