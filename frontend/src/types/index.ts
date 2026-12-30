export type UserRole = 'admin' | 'teacher' | 'student'

export type EnrollmentStatus = 'pending' | 'enrolled' | 'rejected'

export type VectorStatus = 'pending' | 'indexed' | 'failed' | 'not_applicable'

export type DifficultyLevel = 'easy' | 'medium' | 'hard'

export type ResourceType =
  | 'syllabus'
  | 'handout'
  | 'slide'
  | 'video'
  | 'audio'
  | 'other'
  | string

export interface ApiEnvelope<T = unknown> {
  code: number
  message: string
  data: T
}

export interface PaginatedData<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface ClassBrief {
  id: number
  major_id: number
  name: string
  grade_year: number
}

export interface MajorWithClasses {
  id: number
  discipline: string
  major_category: string
  name: string
  code: string
  classes: ClassBrief[]
}

export interface MajorCategoryTreeNode {
  value: string
  label: string
  children: MajorWithClasses[]
}

export interface DisciplineTreeNode {
  value: string
  label: string
  children: MajorCategoryTreeNode[]
}

export interface ClassDetailItem {
  id: number
  major_id: number
  major_name: string
  discipline: string
  major_category: string
  name: string
  grade_year: number
}

export interface MajorsTreeResponse {
  tree: DisciplineTreeNode[]
  majors: MajorWithClasses[]
  classes: ClassDetailItem[]
}

export interface UserInfo {
  id: number
  user_code: string
  username: string
  real_name: string
  role: UserRole
  major_id?: number | null
  major?: string | null
  discipline?: string | null
  major_category?: string | null
  class_id?: number | null
  class_name?: string | null
  enrollment_year?: number | null
  title?: string | null
  department?: string | null
  email?: string | null
  phone?: string | null
  is_active: boolean
  created_at?: string
  updated_at?: string
}

export interface LoginPayload {
  user_code: string
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: UserInfo
}

export interface RegisterPayload {
  role: 'student' | 'teacher'
  user_code: string
  username: string
  password: string
  real_name: string
  major_id?: number
  class_id?: number
  title?: string
  department?: string
  email?: string
  phone?: string
}

export interface ChangePasswordPayload {
  old_password: string
  new_password: string
}

export interface CourseTeacherItem {
  id?: number
  teacher_id: number
  username?: string
  real_name: string
  user_code?: string
  is_lead: boolean
  assigned_at?: string
}

export interface CourseInfo {
  id: number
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
  created_by?: number
  created_at?: string
  updated_at?: string
  teachers?: CourseTeacherItem[]
  student_count?: number
  resource_count?: number
  completed_resources?: number
  total_resources?: number
  progress_percent?: number
  pending_grading_count?: number
  pending_enrollment_count?: number
  pending_homework_count?: number | null
  enrollment_status?: EnrollmentStatus | null
  is_lead?: boolean
}

export interface CourseEnrollmentItem {
  id: number
  course_id: number
  student_id: number
  status: EnrollmentStatus
  final_score?: number | null
  enrolled_at?: string | null
  approved_at?: string | null
  username?: string
  real_name?: string
  student_name?: string
  user_code?: string
  major?: string | null
  class_name?: string | null
  student?: UserInfo
}

export interface KnowledgePoint {
  id: number
  course_id?: number
  chapter_id: number
  name: string
  description?: string | null
  difficulty: DifficultyLevel
  sort_order: number
}

export interface ResourceProgress {
  is_completed: boolean
  last_position_sec: number
  completed_at?: string | null
  updated_at?: string | null
}

export interface CourseResource {
  id: number
  course_id: number
  chapter_id?: number | null
  knowledge_point_id?: number | null
  title: string
  resource_type: ResourceType
  file_name: string
  file_path?: string
  file_size?: number
  mime_type?: string | null
  transcript_text?: string | null
  vector_status: VectorStatus
  uploaded_by?: number
  created_at?: string
  updated_at?: string
  progress?: ResourceProgress | null
}

export interface ChapterNode {
  id: number
  course_id: number
  parent_id: number | null
  title: string
  week_no?: number | null
  summary?: string | null
  sort_order: number
  children: ChapterNode[]
  knowledge_points: KnowledgePoint[]
  resources: CourseResource[]
}

export interface MediaTokenResponse {
  token: string
  expires_in: number
  preview_url: string
  download_url: string
}

export interface RecentCourseBrief {
  id: number
  course_code: string
  title: string
  status: string
  credit: number
  total_hours: number
  teacher_names: string[]
  enrolled_count: number
  pending_count: number
  created_at?: string
}

export interface AdminOverviewData {
  total_users: number
  student_count: number
  teacher_count: number
  course_count: number
  active_class_count: number
  pending_enrollment_count: number
  recent_courses: RecentCourseBrief[]
}

export interface TeacherOverviewCourse {
  id: number
  course_code: string
  title: string
  student_count: number
  resource_count: number
  pending_grading_count: number
  pending_enrollment_count?: number
  description?: string | null
  credit?: number
  total_hours?: number
}

export interface TeacherOverviewData {
  course_count: number
  total_students: number
  pending_grading_count: number
  pending_enrollment_count?: number
  resource_count: number
  courses: TeacherOverviewCourse[]
}

export interface PendingHomeworkItem {
  homework_id: number
  course_id: number
  course_title: string
  homework_title: string
  deadline_at: string
  remaining_seconds: number
  is_overdue: boolean
  is_urgent: boolean
}

export interface StudentCourseProgressItem {
  course_id: number
  course_code: string
  title: string
  completed_resources: number
  total_resources: number
  progress_percent: number
}

export interface WeakKnowledgePointItem {
  course_id: number
  course_title: string
  chapter_id?: number | null
  knowledge_point_id: number
  knowledge_point_name: string
  weak_count: number
}

export interface StudentOverviewData {
  enrolled_course_count: number
  pending_homework_count: number
  avg_progress_percent: number
  weak_kp_count: number
  pending_homeworks: PendingHomeworkItem[]
  course_progress: StudentCourseProgressItem[]
  weak_knowledge_points: WeakKnowledgePointItem[]
}

export interface RecommendationCourseItem {
  course_id: number
  course_code: string
  title: string
  description?: string | null
  target_majors: string[]
  tags: string[]
  credit?: number
  total_hours?: number
  teachers: Array<string | { id?: number; real_name?: string; name?: string }>
  match_score: number
  reasons: string | string[]
  enrollment_status: EnrollmentStatus | null
}

// ==================== V2.0: Homework ====================
export type SubmissionStatus = 'submitted' | 'ai_grading' | 'ai_draft' | 'published'

export interface HomeworkSubmissionBrief {
  id: number
  homework_id: number
  student_id: number
  content_text?: string | null
  attachment_name?: string | null
  has_attachment: boolean
  status: SubmissionStatus
  final_score?: number | null
  teacher_comment?: string | null
  submit_count: number
  submitted_at: string
  published_at?: string | null
  updated_at?: string | null
}

export interface HomeworkItem {
  id: number
  course_id: number
  chapter_id?: number | null
  chapter_title?: string | null
  knowledge_point_id?: number | null
  knowledge_point_name?: string | null
  title: string
  description: string
  reference_answer?: string | null
  grading_rubric?: string | null
  max_score: number
  allow_attachment: boolean
  deadline_at: string
  remaining_seconds: number
  is_overdue: boolean
  is_urgent: boolean
  created_by: number
  created_at: string
  updated_at: string
  total_students?: number | null
  submitted_count?: number | null
  graded_count?: number | null
  my_submission?: HomeworkSubmissionBrief | null
}

export interface TeacherSubmissionItem {
  id: number
  homework_id: number
  student_id: number
  student_no: string
  student_name: string
  username: string
  major_name?: string | null
  class_id?: number | null
  class_name?: string | null
  content_text?: string | null
  attachment_name?: string | null
  has_attachment: boolean
  extracted_text_preview?: string | null
  status: SubmissionStatus
  final_score?: number | null
  teacher_comment?: string | null
  graded_by?: number | null
  submit_count: number
  submitted_at: string
  published_at?: string | null
  ai_grading_record?: AiGradingRecordItem | null
}

export interface HomeworkSubmissionsResponse {
  homework: HomeworkItem
  classes: Array<{ id: number; name: string }>
  items: TeacherSubmissionItem[]
  total: number
}

// ==================== V2.0: Quiz & Grades ====================
export type QuestionType = 'single_choice' | 'multi_choice' | 'true_false' | 'short_answer'
export type QuizStatus = 'draft' | 'published' | 'closed'
export type QuizAttemptStatus = 'in_progress' | 'submitted' | 'graded'

export interface QuestionOptionItem {
  key: string
  text: string
}

export interface QuestionItem {
  id: number
  course_id: number
  chapter_id: number
  chapter_title?: string | null
  knowledge_point_id: number
  knowledge_point_name?: string | null
  question_type: QuestionType
  stem: string
  options_json?: QuestionOptionItem[] | null
  answer_json?: unknown
  analysis?: string | null
  difficulty: DifficultyLevel
  created_by: number
  created_at: string
  updated_at?: string
}

export interface QuizItem {
  id: number
  course_id: number
  chapter_id?: number | null
  chapter_title?: string | null
  title: string
  description?: string | null
  start_at: string
  end_at: string
  duration_minutes: number
  total_score: number
  max_attempts: number
  status: QuizStatus
  question_count: number
  // Teacher fields
  submitted_attempt_count?: number
  pending_review_count?: number
  // Student fields
  used_attempts?: number
  finished_attempts?: number
  active_attempt_id?: number | null
  latest_attempt_id?: number | null
  latest_status?: QuizAttemptStatus | null
  best_score?: number | null
  can_start?: boolean
  is_not_started_yet?: boolean
  is_ended?: boolean
  created_at: string
}

export interface QuizQuestionDetail extends QuestionItem {
  quiz_question_id: number
  question_id: number
  score: number
  sort_order: number
}

export interface QuizDetail extends QuizItem {
  questions: QuizQuestionDetail[]
}

export interface QuizAttemptQuestion {
  question_id: number
  score: number
  sort_order: number
  question_type: QuestionType
  stem: string
  options_json?: QuestionOptionItem[] | null
  difficulty: DifficultyLevel
  chapter_title?: string | null
  knowledge_point_name?: string | null
  student_answer_json?: unknown
  answer_json?: unknown
  analysis?: string | null
  is_correct?: boolean | null
  earned_score?: number
  teacher_feedback?: string | null
}

export interface QuizAttemptDetail {
  id: number
  quiz_id: number
  course_id: number
  quiz_title: string
  quiz_total_score: number
  duration_minutes: number
  student_id: number
  student_no: string
  student_name: string
  class_name: string
  attempt_no: number
  status: QuizAttemptStatus
  objective_score: number
  subjective_score: number
  total_score: number
  started_at: string
  submitted_at?: string | null
  graded_at?: string | null
  remaining_seconds: number
  questions: QuizAttemptQuestion[]
}

export interface QuizAttemptListItem {
  id: number
  quiz_id: number
  student_id: number
  student_no: string
  student_name: string
  major_name: string
  class_id: number
  class_name: string
  attempt_no: number
  status: QuizAttemptStatus
  objective_score: number
  subjective_score: number
  total_score: number
  pending_subjective_count: number
  started_at: string
  submitted_at?: string | null
  graded_at?: string | null
}

export interface StudentCourseGradesData {
  course_id: number
  course_title: string
  published_homework_count: number
  avg_homework_score?: number | null
  graded_quiz_count: number
  avg_quiz_score?: number | null
  final_score?: number | null
  effective_hw_weight: number
  effective_quiz_weight: number
  homework_items: Array<{
    homework_id: number
    title: string
    knowledge_point_name?: string | null
    max_score: number
    deadline_at: string
    status: string
    final_score?: number | null
    teacher_comment?: string | null
    submitted_at?: string | null
    published_at?: string | null
  }>
  quiz_items: Array<{
    quiz_id: number
    title: string
    total_score: number
    attempt_count: number
    max_attempts: number
    status: string
    objective_score?: number | null
    subjective_score?: number | null
    best_score?: number | null
    latest_attempt_id?: number | null
    submitted_at?: string | null
  }>
  wrong_questions: Array<{
    id: number
    question_id: number
    question_type: QuestionType
    difficulty: DifficultyLevel
    stem: string
    options_json?: QuestionOptionItem[] | null
    answer_json: unknown
    analysis?: string | null
    last_wrong_answer_json?: unknown
    knowledge_point_id: number
    knowledge_point_name: string
    chapter_id: number
    chapter_title: string
    wrong_count: number
    is_mastered: boolean
    last_wrong_at: string
  }>
}

export interface TeacherCourseGradeStatsData {
  course_id: number
  course_title: string
  summary: {
    student_count: number
    graded_count: number
    avg_score?: number | null
    max_score?: number | null
    min_score?: number | null
    pass_rate: number
    excellent_rate: number
    effective_hw_weight: number
    effective_quiz_weight: number
  }
  class_stats: Array<{
    class_id: number
    class_name: string
    major_id: number
    major_name: string
    student_count: number
    graded_count: number
    avg_score?: number | null
    max_score?: number | null
    min_score?: number | null
    pass_rate: number
    excellent_rate: number
  }>
  score_distribution: Array<{ label: string; count: number }>
  knowledge_point_stats: Array<{
    knowledge_point_id: number
    knowledge_point_name: string
    score_rate: number
    sample_count: number
  }>
  students: Array<{
    student_id: number
    student_no: string
    real_name: string
    major_id: number
    major_name: string
    class_id: number
    class_name: string
    published_homework_count: number
    avg_homework_score?: number | null
    graded_quiz_count: number
    avg_quiz_score?: number | null
    final_score?: number | null
  }>
}

// ==================== V2.0: Discussions ====================
export interface DiscussionReplyItem {
  id: number
  topic_id: number
  parent_reply_id?: number | null
  parent_author_name?: string | null
  author_id: number
  author_name: string
  author_username: string
  author_role: UserRole
  content: string
  created_at: string
  descendant_count?: number
  children: DiscussionReplyItem[]
}

export interface DiscussionTopicItem {
  id: number
  course_id: number
  chapter_id?: number | null
  chapter_title?: string | null
  author_id: number
  author_name: string
  author_username: string
  author_role: UserRole
  title: string
  content: string
  is_pinned: boolean
  reply_count: number
  created_at: string
  updated_at: string
}

export interface DiscussionTopicDetail extends DiscussionTopicItem {
  replies: DiscussionReplyItem[]
}

// ==================== V3.0: AI Engine, Lesson Prep, Grading, Tutor, Notes, Wrong Diagnosis ====================
export type AiReviewStatus = 'pending_review' | 'approved' | 'modified' | 'rejected'

export interface AiGradingDeductionItem {
  item: string
  deduct: number
  reason: string
}

export interface AiGradingRecordItem {
  id: number
  submission_id: number
  model_name?: string | null
  suggested_score: number
  deduction_details: AiGradingDeductionItem[]
  suggested_comment: string
  review_status: AiReviewStatus
  reviewed_by?: number | null
  reviewed_score?: number | null
  review_note?: string | null
  is_truncated?: boolean
  pii_masked_summary?: string | Record<string, number> | null
  created_at?: string
  reviewed_at?: string | null
}

export interface BatchAiGradingResultItem {
  submission_id: number
  status: string
  degraded_to_manual?: boolean
  error_message?: string | null
  ai_grading_record?: AiGradingRecordItem | null
}

export interface BatchAiGradingResponse {
  homework_id?: number
  total: number
  succeeded: number
  failed: number
  skipped?: number
  results: BatchAiGradingResultItem[]
}

export interface LessonPrepKpDraft {
  name: string
  description: string
  difficulty: DifficultyLevel
}

export interface LessonPrepChapterDraft {
  title: string
  week_no: number | null
  summary: string
  knowledge_points: LessonPrepKpDraft[]
}

export interface LessonPrepStructuredData {
  syllabus_md: string
  chapters: LessonPrepChapterDraft[]
}

export interface LessonPrepImportResponse {
  course_id: number
  mode: 'append' | 'replace'
  syllabus_updated?: boolean
  imported_chapters: number
  imported_knowledge_points: number
  chapter_ids?: number[]
}

export interface AiCitationItem {
  resource_id: number
  file_name: string
  page_or_section?: string
  similarity?: number
  title?: string
  chapter_id?: number | null
}

export interface AiChatSessionItem {
  id: number
  course_id: number
  user_id?: number
  session_type?: string
  title: string
  created_at?: string
  updated_at?: string
  message_count?: number
}

export interface AiChatMessageItem {
  id: number
  session_id: number
  role: 'user' | 'assistant' | 'system'
  content: string
  citations?: AiCitationItem[] | null
  citations_json?: AiCitationItem[] | null
  token_usage?: number | null
  created_at?: string
}

export type StudyNoteSourceType = 'manual' | 'ai_summary' | 'ai_qa'

export interface StudyNoteItem {
  id: number
  student_id?: number
  course_id: number
  course_title?: string | null
  chapter_id?: number | null
  chapter_title?: string | null
  knowledge_point_id?: number | null
  knowledge_point_name?: string | null
  source_type: StudyNoteSourceType
  title: string
  content_md: string
  created_at?: string
  updated_at?: string
}

export interface RecommendedReviewResource {
  id: number
  title: string
  resource_type: ResourceType
  file_name: string
  chapter_id?: number | null
  knowledge_point_id?: number | null
}

export interface WeakHomeworkRecord {
  homework_id: number
  submission_id?: number
  title: string
  knowledge_point_id: number
  knowledge_point_name?: string | null
  chapter_id?: number | null
  chapter_title?: string | null
  final_score: number
  max_score: number
  score_rate: number
  teacher_comment?: string | null
  published_at?: string | null
}

export interface WrongQuestionRecordBrief {
  id: number
  question_id: number
  question_type: QuestionType
  difficulty: DifficultyLevel
  stem: string
  options_json?: QuestionOptionItem[] | null
  answer_json?: unknown
  last_wrong_answer_json?: unknown
  analysis?: string | null
  source_type?: string | null
  wrong_count: number
  is_mastered: boolean
  ai_diagnosis?: string | null
  knowledge_point_id: number
  knowledge_point_name?: string | null
  chapter_id?: number | null
  chapter_title?: string | null
  last_wrong_at?: string | null
}

export interface WeakKnowledgePointDiagnosisItem {
  knowledge_point_id: number
  knowledge_point_name: string
  difficulty?: DifficultyLevel
  chapter_id?: number | null
  chapter_title?: string | null
  unmastered_quiz_count: number
  weak_homework_count: number
  total_wrong_times: number
  sources: Array<'quiz' | 'homework' | string>
  latest_wrong_at?: string | null
  practice_question_count?: number
  recommended_resources: RecommendedReviewResource[]
}

export interface WrongQuestionsDiagnosisSummary {
  weak_kp_count: number
  unmastered_wrong_count: number
  weak_homework_count: number
  total_wrong_times: number
}

export interface WrongQuestionsDiagnosisResponse {
  course_id: number
  course_title?: string
  summary: WrongQuestionsDiagnosisSummary
  weak_knowledge_points: WeakKnowledgePointDiagnosisItem[]
  wrong_questions: WrongQuestionRecordBrief[]
  weak_homeworks: WeakHomeworkRecord[]
}

export interface PracticeQuestionItem {
  question_id: number
  course_id?: number
  chapter_id?: number | null
  chapter_title?: string | null
  knowledge_point_id: number
  knowledge_point_name?: string | null
  question_type: QuestionType
  stem: string
  options_json?: QuestionOptionItem[] | null
  difficulty: DifficultyLevel
  is_from_wrong_book?: boolean
  wrong_question_id?: number | null
  wrong_count?: number
  is_mastered?: boolean
}

export interface PracticeCheckResponse {
  question_id: number
  is_correct: boolean
  answer_json: unknown
  analysis?: string | null
  wrong_question_id?: number | null
  is_mastered: boolean
  wrong_count?: number
}

// ==================== V3.0+: AI Question Bank Smart Import ====================
export interface AiParsedQuestionDraft {
  chapter_id?: number | null
  chapter_title?: string | null
  knowledge_point_id?: number | null
  knowledge_point_name?: string | null
  question_type: QuestionType
  stem: string
  options_json?: QuestionOptionItem[] | null
  answer_json: unknown
  analysis: string
  difficulty: DifficultyLevel
  warnings: string[]
}

export interface AiQuestionParseResponse {
  course_id: number
  source_name: string
  extracted_char_count: number
  is_truncated: boolean
  pii_masked_summary: string
  total_parsed: number
  warnings: string[]
  items: AiParsedQuestionDraft[]
}

export interface QuestionBatchImportPayloadItem {
  chapter_id: number
  knowledge_point_id: number
  question_type: QuestionType
  stem: string
  options_json?: QuestionOptionItem[] | null
  answer_json: unknown
  analysis?: string | null
  difficulty: DifficultyLevel
}

export interface QuestionBatchImportResponse {
  course_id: number
  imported_count: number
  question_ids: number[]
}
