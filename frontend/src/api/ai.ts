import { request } from '@/utils/request'
import { streamSse, type SseCitationSource, type SseDonePayload, type SseErrorPayload } from '@/utils/sse'
import type {
  AiChatMessageItem,
  AiChatSessionItem,
  AiQuestionParseResponse,
  BatchAiGradingResponse,
  LessonPrepImportResponse,
  LessonPrepStructuredData,
  PaginatedData,
  PracticeCheckResponse,
  PracticeQuestionItem,
  QuestionBatchImportPayloadItem,
  QuestionBatchImportResponse,
  StudyNoteItem,
  StudyNoteSourceType,
  WrongQuestionsDiagnosisResponse
} from '@/types'

// ==================== Teacher: Lesson Prep ====================
export interface LessonPrepGeneratePayload {
  course_id: number
  topic: string
  objectives: string
  total_hours: number
  total_weeks: number
  extra_requirements?: string
}

export function streamLessonPrepGenerate(
  payload: LessonPrepGeneratePayload,
  handlers: {
    signal?: AbortSignal
    onDelta?: (chunk: string) => void
    onDone?: (payload: SseDonePayload & { structured_data?: LessonPrepStructuredData }) => void
    onError?: (err: SseErrorPayload) => void
  }
) {
  return streamSse({
    url: '/ai/lesson-prep/generate',
    method: 'POST',
    body: payload,
    signal: handlers.signal,
    onDelta: (content) => handlers.onDelta?.(content),
    onDone: (data) =>
      handlers.onDone?.(data as SseDonePayload & { structured_data?: LessonPrepStructuredData }),
    onError: handlers.onError
  })
}

export function importLessonPrepApi(
  courseId: number,
  data: {
    mode: 'append' | 'replace'
    syllabus_md: string
    chapters: LessonPrepStructuredData['chapters']
  }
) {
  return request<LessonPrepImportResponse>({
    url: `/courses/${courseId}/lesson-prep/import`,
    method: 'POST',
    data,
    timeout: 60000
  })
}

// ==================== Teacher: Batch AI Homework Grading ====================
export function batchAiGradingApi(homeworkId: number, submissionIds: number[]) {
  return request<BatchAiGradingResponse>({
    url: '/ai/grading/batch',
    method: 'POST',
    data: { homework_id: homeworkId, submission_ids: submissionIds },
    timeout: 180000
  })
}

// ==================== Teacher: AI Question Bank Parse & Batch Import ====================
export function aiParseQuestionsApi(courseId: number, formData: FormData) {
  return request<AiQuestionParseResponse>({
    url: `/courses/${courseId}/questions/ai-parse`,
    method: 'POST',
    data: formData,
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000
  })
}

export function batchImportQuestionsApi(courseId: number, items: QuestionBatchImportPayloadItem[]) {
  return request<QuestionBatchImportResponse>({
    url: `/courses/${courseId}/questions/batch-import`,
    method: 'POST',
    data: { items },
    timeout: 60000
  })
}

// ==================== Student: AI Chat Sessions ====================
export async function listAiSessionsApi(
  courseId: number,
  sessionType: 'qa' | 'summary' | 'wrong_diagnosis' = 'qa'
): Promise<AiChatSessionItem[]> {
  const res = await request<AiChatSessionItem[] | { items: AiChatSessionItem[]; total?: number }>({
    url: `/courses/${courseId}/ai/sessions`,
    method: 'GET',
    params: { session_type: sessionType }
  })
  return Array.isArray(res) ? res : res?.items || []
}

export function createAiSessionApi(
  courseId: number,
  data?: { title?: string; session_type?: 'qa' | 'summary' | 'wrong_diagnosis' }
) {
  return request<AiChatSessionItem>({
    url: `/courses/${courseId}/ai/sessions`,
    method: 'POST',
    data: { session_type: 'qa', ...(data || {}) }
  })
}

export function deleteAiSessionApi(sessionId: number) {
  return request<{ deleted_id: number }>({
    url: `/ai/sessions/${sessionId}`,
    method: 'DELETE'
  })
}

export async function listAiSessionMessagesApi(sessionId: number): Promise<AiChatMessageItem[]> {
  const res = await request<
    AiChatMessageItem[] | { session?: AiChatSessionItem; items: AiChatMessageItem[]; total?: number }
  >({
    url: `/ai/sessions/${sessionId}/messages`,
    method: 'GET'
  })
  const items = Array.isArray(res) ? res : res?.items || []
  return items.map((m) => ({
    ...m,
    citations: m.citations ?? m.citations_json ?? []
  }))
}

// ==================== Student: AI Tutor SSE ====================
export function streamAiTutorQa(
  payload: { course_id: number; question: string; session_id?: number | null; top_k?: number },
  handlers: {
    signal?: AbortSignal
    onDelta?: (chunk: string) => void
    onCitations?: (sources: SseCitationSource[]) => void
    onDone?: (payload: SseDonePayload) => void
    onError?: (err: SseErrorPayload) => void
  }
) {
  return streamSse({
    url: '/ai/tutor/qa',
    method: 'POST',
    body: { top_k: 5, ...payload },
    signal: handlers.signal,
    onDelta: (content) => handlers.onDelta?.(content),
    onCitations: (sources) => handlers.onCitations?.(sources),
    onDone: handlers.onDone,
    onError: handlers.onError
  })
}

export function streamAiTutorSummarize(
  payload: {
    course_id: number
    resource_id?: number | null
    chapter_id?: number | null
    session_id?: number | null
    focus_prompt?: string
  },
  handlers: {
    signal?: AbortSignal
    onDelta?: (chunk: string) => void
    onCitations?: (sources: SseCitationSource[]) => void
    onDone?: (payload: SseDonePayload) => void
    onError?: (err: SseErrorPayload) => void
  }
) {
  return streamSse({
    url: '/ai/tutor/summarize',
    method: 'POST',
    body: payload,
    signal: handlers.signal,
    onDelta: (content) => handlers.onDelta?.(content),
    onCitations: (sources) => handlers.onCitations?.(sources),
    onDone: handlers.onDone,
    onError: handlers.onError
  })
}

export function streamAiWrongAnalysis(
  payload: {
    course_id: number
    wrong_question_id?: number | null
    question_id?: number | null
    homework_id?: number | null
    session_id?: number | null
  },
  handlers: {
    signal?: AbortSignal
    onDelta?: (chunk: string) => void
    onDone?: (payload: SseDonePayload) => void
    onError?: (err: SseErrorPayload) => void
  }
) {
  return streamSse({
    url: '/ai/tutor/wrong-analysis',
    method: 'POST',
    body: payload,
    signal: handlers.signal,
    onDelta: (content) => handlers.onDelta?.(content),
    onDone: handlers.onDone,
    onError: handlers.onError
  })
}

// ==================== Student: Study Notes ====================
export async function listStudyNotesApi(params: {
  course_id?: number
  chapter_id?: number
  source_type?: StudyNoteSourceType | ''
  keyword?: string
  page?: number
  page_size?: number
}): Promise<StudyNoteItem[]> {
  const cleanParams: Record<string, unknown> = {}
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') cleanParams[k] = v
  })
  const res = await request<StudyNoteItem[] | PaginatedData<StudyNoteItem>>({
    url: '/notes',
    method: 'GET',
    params: cleanParams
  })
  return Array.isArray(res) ? res : res?.items || []
}

export function createStudyNoteApi(data: {
  course_id: number
  chapter_id?: number | null
  knowledge_point_id?: number | null
  title: string
  content_md: string
}) {
  return request<StudyNoteItem>({
    url: '/notes',
    method: 'POST',
    data
  })
}

export function createNoteFromAiApi(data: {
  course_id: number
  source_type: 'ai_summary' | 'ai_qa'
  title?: string
  content_md?: string
  message_id?: number | null
  session_id?: number | null
  chapter_id?: number | null
  knowledge_point_id?: number | null
}) {
  return request<StudyNoteItem>({
    url: '/notes/from-ai',
    method: 'POST',
    data
  })
}

export function updateStudyNoteApi(
  noteId: number,
  data: Partial<{
    chapter_id: number | null
    knowledge_point_id: number | null
    title: string
    content_md: string
  }>
) {
  return request<StudyNoteItem>({
    url: `/notes/${noteId}`,
    method: 'PUT',
    data
  })
}

export function deleteStudyNoteApi(noteId: number) {
  return request<null>({
    url: `/notes/${noteId}`,
    method: 'DELETE'
  })
}

// ==================== Student: Dual-Source Wrong Questions Diagnosis & Practice ====================
export function getWrongQuestionsDiagnosisApi(courseId: number) {
  return request<WrongQuestionsDiagnosisResponse>({
    url: `/courses/${courseId}/wrong-questions/diagnosis`,
    method: 'GET'
  })
}

export async function getWrongQuestionsPracticeApi(
  courseId: number,
  params?: { knowledge_point_id?: number; limit?: number }
): Promise<PracticeQuestionItem[]> {
  const res = await request<
    PracticeQuestionItem[] | { course_id?: number; items: PracticeQuestionItem[]; total?: number }
  >({
    url: `/courses/${courseId}/wrong-questions/practice`,
    method: 'GET',
    params
  })
  return Array.isArray(res) ? res : res?.items || []
}

export function checkWrongPracticeApi(data: {
  question_id: number
  student_answer_json: unknown
  mark_mastered_if_correct?: boolean
  self_assessed_correct?: boolean
}) {
  return request<PracticeCheckResponse>({
    url: '/wrong-questions/practice/check',
    method: 'POST',
    data: { mark_mastered_if_correct: true, ...data }
  })
}
