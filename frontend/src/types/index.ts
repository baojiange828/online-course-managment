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
