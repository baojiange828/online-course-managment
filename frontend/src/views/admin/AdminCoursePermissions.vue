<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">课程与权限分配</h1>
        <p class="page-subtitle">左侧管理课程目录，右侧配置多教师授权、按班级/学生批量注册与选课申请审批</p>
      </div>
      <el-button type="primary" @click="openCreateCourse">
        <el-icon><Plus /></el-icon>
        新建课程
      </el-button>
    </div>

    <div class="split-layout">
      <!-- Left 42%: Course List -->
      <section class="surface-card left-pane">
        <div class="pane-toolbar">
          <el-input
            v-model.trim="courseKeyword"
            placeholder="搜索课程编号或名称"
            prefix-icon="Search"
            clearable
            @keyup.enter="fetchCourses"
          />
          <el-button @click="fetchCourses">搜索</el-button>
        </div>

        <div class="course-list" v-loading="coursesLoading">
          <div
            v-for="course in courses"
            :key="course.id"
            class="course-row-card"
            :class="{ 'is-selected': selectedCourse?.id === course.id }"
            @click="selectCourse(course)"
          >
            <div class="course-row-top">
              <div class="course-row-title-wrap">
                <span class="course-code-pill">{{ course.course_code }}</span>
                <span class="course-row-title">{{ course.title }}</span>
              </div>
              <div class="course-row-actions" @click.stop>
                <el-button link type="primary" size="small" @click="openEditCourse(course)">
                  编辑
                </el-button>
                <el-button link type="danger" size="small" @click="handleDeleteCourse(course)">
                  删除
                </el-button>
              </div>
            </div>

            <div class="course-row-meta">
              <span>{{ course.credit ?? 0 }} 学分</span>
              <span>{{ course.total_hours ?? 0 }} 学时</span>
              <span v-if="course.teachers?.length">
                授课教师：{{ course.teachers.map((t) => t.real_name).join('、') }}
              </span>
            </div>

            <div v-if="course.target_majors?.length" class="course-row-tags">
              <el-tag
                v-for="m in course.target_majors.slice(0, 3)"
                :key="m"
                size="small"
                effect="plain"
              >
                {{ m }}
              </el-tag>
            </div>
          </div>

          <el-empty v-if="!coursesLoading && courses.length === 0" description="暂无课程数据" />
        </div>
      </section>

      <!-- Right 58%: Permission Management Panel -->
      <section class="surface-card right-pane">
        <template v-if="selectedCourse">
          <div class="selected-banner">
            <div>
              <div class="selected-code">{{ selectedCourse.course_code }}</div>
              <h2 class="selected-title">{{ selectedCourse.title }}</h2>
              <p class="selected-desc">{{ selectedCourse.description || '暂无课程简介' }}</p>
            </div>
            <div class="selected-stats">
              <el-tag type="success" effect="light">已注册 {{ enrolledList.length }} 人</el-tag>
              <el-tag :type="pendingList.length > 0 ? 'warning' : 'info'" effect="light">
                待审批 {{ pendingList.length }} 人
              </el-tag>
            </div>
          </div>

          <el-tabs v-model="activeTab" class="perm-tabs">
            <!-- Tab 1: Multi-teacher assignment -->
            <el-tab-pane label="任课教师授权" name="teachers">
              <div class="tab-section">
                <div class="tab-tip">
                  支持一课多教师协同授课，至少指定一位主讲教师（Lead）。修改后请点击“保存教师授权”。
                </div>

                <div class="add-teacher-bar">
                  <el-select
                    v-model="teacherToAdd"
                    filterable
                    placeholder="选择要分配的教师"
                    style="flex: 1"
                  >
                    <el-option
                      v-for="t in availableTeachers"
                      :key="t.id"
                      :label="`${t.real_name}（${t.user_code} / ${t.username}）`"
                      :value="t.id"
                    />
                  </el-select>
                  <el-button type="primary" plain :disabled="!teacherToAdd" @click="addTeacherRow">
                    添加教师
                  </el-button>
                </div>

                <el-table :data="assignedTeachers" border stripe size="small" style="margin-top: 14px">
                  <el-table-column prop="real_name" label="教师姓名" min-width="120" />
                  <el-table-column prop="user_code" label="工号" width="120">
                    <template #default="{ row }">{{ row.user_code || '-' }}</template>
                  </el-table-column>
                  <el-table-column label="主讲教师" width="120" align="center">
                    <template #default="{ row }">
                      <el-switch v-model="row.is_lead" />
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="90" align="center">
                    <template #default="{ $index }">
                      <el-button link type="danger" size="small" @click="removeTeacherRow($index)">
                        移除
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>

                <div class="tab-footer-actions">
                  <el-button type="primary" :loading="savingTeachers" @click="saveTeachers">
                    保存教师授权
                  </el-button>
                </div>
              </div>
            </el-tab-pane>

            <!-- Tab 2: Batch Enroll by Class / Students -->
            <el-tab-pane label="学生批量授权" name="enroll">
              <div class="tab-section">
                <div class="batch-grid">
                  <!-- By Class -->
                  <div class="batch-box">
                    <div class="batch-box-title">
                      <el-icon><OfficeBuilding /></el-icon>
                      按班级一键批量授权
                    </div>
                    <p class="batch-box-desc">
                      自动将该班级所有在籍启用学生批量加入当前课程（后端调用存储过程幂等授权）。
                    </p>
                    <div class="batch-form-row">
                      <el-select
                        v-model="batchClassName"
                        filterable
                        allow-create
                        default-first-option
                        placeholder="选择或输入班级（如 计科2201）"
                        style="flex: 1"
                      >
                        <el-option v-for="cls in uniqueClasses" :key="cls" :label="cls" :value="cls" />
                      </el-select>
                      <el-button
                        type="primary"
                        :loading="enrollingByClass"
                        :disabled="!batchClassName"
                        @click="handleEnrollByClass"
                      >
                        一键授权
                      </el-button>
                    </div>
                  </div>

                  <!-- By Students -->
                  <div class="batch-box">
                    <div class="batch-box-title">
                      <el-icon><User /></el-icon>
                      按学生多选精准授权
                    </div>
                    <p class="batch-box-desc">支持按姓名、学号或班级检索并批量勾选多名学生直接授权注册。</p>
                    <div class="batch-form-row">
                      <el-select
                        v-model="selectedStudentIds"
                        multiple
                        filterable
                        collapse-tags
                        collapse-tags-tooltip
                        placeholder="搜索并选择学生"
                        style="flex: 1"
                      >
                        <el-option
                          v-for="s in allStudents"
                          :key="s.id"
                          :label="`${s.real_name}（${s.user_code} · ${s.class_name || '未分班'}）`"
                          :value="s.id"
                        />
                      </el-select>
                      <el-button
                        type="primary"
                        :loading="enrollingByStudents"
                        :disabled="selectedStudentIds.length === 0"
                        @click="handleEnrollByStudents"
                      >
                        确认授权
                      </el-button>
                    </div>
                  </div>
                </div>

                <div class="sub-table-title">已注册学生名单（{{ enrolledList.length }}）</div>
                <el-table :data="enrolledList" v-loading="enrollmentsLoading" border stripe size="small" max-height="300">
                  <el-table-column label="姓名" width="110">
                    <template #default="{ row }">{{ getStudentName(row) }}</template>
                  </el-table-column>
                  <el-table-column label="学号" width="125">
                    <template #default="{ row }">{{ getStudentCode(row) }}</template>
                  </el-table-column>
                  <el-table-column label="专业" min-width="130" show-overflow-tooltip>
                    <template #default="{ row }">{{ getStudentMajor(row) }}</template>
                  </el-table-column>
                  <el-table-column label="班级" width="110">
                    <template #default="{ row }">{{ getStudentClass(row) }}</template>
                  </el-table-column>
                  <el-table-column label="状态" width="90">
                    <template #default="{ row }">
                      <el-tag :type="getEnrollmentStatusMeta(row.status).type" size="small">
                        {{ getEnrollmentStatusMeta(row.status).label }}
                      </el-tag>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-tab-pane>

            <!-- Tab 3: Enrollment Request Review -->
            <el-tab-pane name="approvals">
              <template #label>
                <span>选课申请审批</span>
                <el-badge
                  v-if="pendingList.length > 0"
                  :value="pendingList.length"
                  style="margin-left: 6px"
                />
              </template>

              <div class="tab-section">
                <div class="approval-filter">
                  <el-radio-group v-model="approvalFilter" size="small">
                    <el-radio-button value="pending">待审核 ({{ pendingList.length }})</el-radio-button>
                    <el-radio-button value="all">全部记录 ({{ allEnrollments.length }})</el-radio-button>
                    <el-radio-button value="rejected">已驳回 ({{ rejectedList.length }})</el-radio-button>
                  </el-radio-group>
                  <el-button size="small" @click="fetchCourseEnrollments(selectedCourse.id)">刷新</el-button>
                </div>

                <el-table
                  :data="filteredApprovals"
                  v-loading="enrollmentsLoading"
                  border
                  stripe
                  size="small"
                  style="margin-top: 12px"
                >
                  <el-table-column label="学生姓名" width="110">
                    <template #default="{ row }">{{ getStudentName(row) }}</template>
                  </el-table-column>
                  <el-table-column label="学号" width="120">
                    <template #default="{ row }">{{ getStudentCode(row) }}</template>
                  </el-table-column>
                  <el-table-column label="专业 / 班级" min-width="160" show-overflow-tooltip>
                    <template #default="{ row }">
                      {{ getStudentMajor(row) }} · {{ getStudentClass(row) }}
                    </template>
                  </el-table-column>
                  <el-table-column label="状态" width="90">
                    <template #default="{ row }">
                      <el-tag :type="getEnrollmentStatusMeta(row.status).type" size="small">
                        {{ getEnrollmentStatusMeta(row.status).label }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="审批操作" width="150" fixed="right">
                    <template #default="{ row }">
                      <template v-if="row.status === 'pending'">
                        <el-button
                          link
                          type="success"
                          size="small"
                          :loading="reviewingId === row.id"
                          @click="handleReview(row, 'enrolled')"
                        >
                          通过
                        </el-button>
                        <el-button
                          link
                          type="danger"
                          size="small"
                          :loading="reviewingId === row.id"
                          @click="handleReview(row, 'rejected')"
                        >
                          驳回
                        </el-button>
                      </template>
                      <template v-else-if="row.status === 'rejected'">
                        <el-button
                          link
                          type="primary"
                          size="small"
                          :loading="reviewingId === row.id"
                          @click="handleReview(row, 'enrolled')"
                        >
                          重新通过
                        </el-button>
                      </template>
                      <span v-else class="muted-text">已处理</span>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-tab-pane>
          </el-tabs>
        </template>

        <el-empty v-else description="请在左侧选择一门课程进行权限分配" />
      </section>
    </div>

    <!-- Create / Edit Course Modal -->
    <el-dialog
      v-model="courseDialogVisible"
      :title="isEditingCourse ? '编辑课程信息' : '新建课程'"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-form ref="courseFormRef" :model="courseForm" :rules="courseRules" label-position="top">
        <div class="dialog-grid-2">
          <el-form-item label="课程编号" prop="course_code">
            <el-input v-model.trim="courseForm.course_code" placeholder="如 CS201" />
          </el-form-item>
          <el-form-item label="课程名称" prop="title">
            <el-input v-model.trim="courseForm.title" placeholder="如 数据结构与算法" />
          </el-form-item>
        </div>

        <div class="dialog-grid-3">
          <el-form-item label="学分" prop="credit">
            <el-input-number v-model="courseForm.credit" :min="0.5" :max="12" :step="0.5" style="width: 100%" />
          </el-form-item>
          <el-form-item label="总学时" prop="total_hours">
            <el-input-number v-model="courseForm.total_hours" :min="8" :max="200" :step="8" style="width: 100%" />
          </el-form-item>
          <el-form-item label="课程状态" prop="status">
            <el-select v-model="courseForm.status" style="width: 100%">
              <el-option label="已发布 / 开课中 (published)" value="published" />
              <el-option label="草稿 (draft)" value="draft" />
              <el-option label="已归档 (archived)" value="archived" />
            </el-select>
          </el-form-item>
        </div>

        <el-form-item label="面向专业（用于个性化课程推荐）">
          <el-select
            v-model="courseForm.target_majors"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入或选择面向专业"
            style="width: 100%"
          >
            <el-option v-for="m in presetMajors" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>

        <el-form-item label="课程标签">
          <el-select
            v-model="courseForm.tags"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入或选择标签，如 算法、Python、后端开发"
            style="width: 100%"
          >
            <el-option v-for="tag in presetTags" :key="tag" :label="tag" :value="tag" />
          </el-select>
        </el-form-item>

        <el-form-item label="先修前置课程">
          <el-select
            v-model="courseForm.prerequisite_ids"
            multiple
            filterable
            placeholder="选择先修课程（可选）"
            style="width: 100%"
          >
            <el-option
              v-for="c in courses.filter((x) => x.id !== editingCourseId)"
              :key="c.id"
              :label="`${c.course_code} ${c.title}`"
              :value="c.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="课程简介">
          <el-input
            v-model="courseForm.description"
            type="textarea"
            :rows="3"
            placeholder="简要说明课程培养目标与主要内容"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="courseDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingCourse" @click="submitCourseForm">保存课程</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  assignCourseTeachersApi,
  batchEnrollCourseApi,
  createCourseApi,
  deleteCourseApi,
  listAdminCoursesApi,
  listCourseEnrollmentsApi,
  listUsersApi,
  reviewEnrollmentApi,
  updateCourseApi
} from '@/api/admin'
import { getCourseDetailApi } from '@/api/course'
import type { CourseEnrollmentItem, CourseInfo, UserInfo } from '@/types'
import { getEnrollmentStatusMeta } from '@/utils/format'

const route = useRoute()

const coursesLoading = ref(false)
const courseKeyword = ref('')
const courses = ref<CourseInfo[]>([])
const selectedCourse = ref<CourseInfo | null>(null)
const activeTab = ref('teachers')

const allTeachers = ref<UserInfo[]>([])
const allStudents = ref<UserInfo[]>([])

// Teachers state
interface AssignedTeacherRow {
  teacher_id: number
  real_name: string
  user_code?: string
  is_lead: boolean
}
const assignedTeachers = ref<AssignedTeacherRow[]>([])
const teacherToAdd = ref<number | undefined>(undefined)
const savingTeachers = ref(false)

// Enrollments state
const enrollmentsLoading = ref(false)
const allEnrollments = ref<CourseEnrollmentItem[]>([])
const batchClassName = ref('')
const selectedStudentIds = ref<number[]>([])
const enrollingByClass = ref(false)
const enrollingByStudents = ref(false)
const approvalFilter = ref<'pending' | 'all' | 'rejected'>('pending')
const reviewingId = ref<number | null>(null)

const availableTeachers = computed(() => {
  const assignedIds = new Set(assignedTeachers.value.map((t) => t.teacher_id))
  return allTeachers.value.filter((t) => !assignedIds.has(t.id))
})

const uniqueClasses = computed(() => {
  const set = new Set<string>()
  allStudents.value.forEach((s) => {
    if (s.class_name) set.add(s.class_name)
  })
  return Array.from(set).sort()
})

const enrolledList = computed(() => allEnrollments.value.filter((e) => e.status === 'enrolled'))
const pendingList = computed(() => allEnrollments.value.filter((e) => e.status === 'pending'))
const rejectedList = computed(() => allEnrollments.value.filter((e) => e.status === 'rejected'))

const filteredApprovals = computed(() => {
  if (approvalFilter.value === 'pending') return pendingList.value
  if (approvalFilter.value === 'rejected') return rejectedList.value
  return allEnrollments.value
})

function getStudentName(row: CourseEnrollmentItem) {
  return row.student?.real_name || row.real_name || row.student_name || row.username || `学生#${row.student_id}`
}
function getStudentCode(row: CourseEnrollmentItem) {
  return row.student?.user_code || row.user_code || '-'
}
function getStudentMajor(row: CourseEnrollmentItem) {
  return row.student?.major || row.major || '-'
}
function getStudentClass(row: CourseEnrollmentItem) {
  return row.student?.class_name || row.class_name || '-'
}

async function fetchBaseUsers() {
  const [teacherRes, studentRes] = await Promise.all([
    listUsersApi({ role: 'teacher', page: 1, page_size: 100 }),
    listUsersApi({ role: 'student', page: 1, page_size: 100 })
  ])
  allTeachers.value = teacherRes.items || []
  allStudents.value = studentRes.items || []
}

async function fetchCourses() {
  coursesLoading.value = true
  try {
    const res = await listAdminCoursesApi({
      keyword: courseKeyword.value || undefined,
      page: 1,
      page_size: 100
    })
    courses.value = res.items || []

    const queryCourseId = Number(route.query.courseId)
    const targetId = selectedCourse.value?.id || (Number.isFinite(queryCourseId) ? queryCourseId : null)
    const found = courses.value.find((c) => c.id === targetId) || courses.value[0] || null
    if (found) {
      await selectCourse(found)
    } else {
      selectedCourse.value = null
    }
  } finally {
    coursesLoading.value = false
  }
}

async function selectCourse(course: CourseInfo) {
  selectedCourse.value = course
  try {
    const detail = await getCourseDetailApi(course.id)
    selectedCourse.value = detail
    assignedTeachers.value = (detail.teachers || []).map((t) => ({
      teacher_id: t.teacher_id ?? t.id ?? 0,
      real_name: t.real_name,
      user_code: t.user_code,
      is_lead: Boolean(t.is_lead)
    }))
  } catch {
    assignedTeachers.value = (course.teachers || []).map((t) => ({
      teacher_id: t.teacher_id ?? t.id ?? 0,
      real_name: t.real_name,
      user_code: t.user_code,
      is_lead: Boolean(t.is_lead)
    }))
  }
  await fetchCourseEnrollments(course.id)
}

async function fetchCourseEnrollments(courseId: number) {
  enrollmentsLoading.value = true
  try {
    const res = await listCourseEnrollmentsApi(courseId, { page: 1, page_size: 100 })
    allEnrollments.value = Array.isArray(res) ? res : res?.items || []
  } finally {
    enrollmentsLoading.value = false
  }
}

function addTeacherRow() {
  if (!teacherToAdd.value) return
  const t = allTeachers.value.find((x) => x.id === teacherToAdd.value)
  if (!t) return
  assignedTeachers.value.push({
    teacher_id: t.id,
    real_name: t.real_name,
    user_code: t.user_code,
    is_lead: assignedTeachers.value.length === 0
  })
  teacherToAdd.value = undefined
}

function removeTeacherRow(index: number) {
  assignedTeachers.value.splice(index, 1)
}

async function saveTeachers() {
  if (!selectedCourse.value) return
  savingTeachers.value = true
  try {
    await assignCourseTeachersApi(
      selectedCourse.value.id,
      assignedTeachers.value.map((t) => ({
        teacher_id: t.teacher_id,
        is_lead: t.is_lead
      }))
    )
    ElMessage.success('任课教师授权已保存')
    await fetchCourses()
  } finally {
    savingTeachers.value = false
  }
}

async function handleEnrollByClass() {
  if (!selectedCourse.value || !batchClassName.value) return
  enrollingByClass.value = true
  try {
    await batchEnrollCourseApi(selectedCourse.value.id, {
      mode: 'by_class',
      class_name: batchClassName.value
    })
    ElMessage.success(`已完成班级「${batchClassName.value}」批量授权`)
    batchClassName.value = ''
    await fetchCourseEnrollments(selectedCourse.value.id)
  } finally {
    enrollingByClass.value = false
  }
}

async function handleEnrollByStudents() {
  if (!selectedCourse.value || selectedStudentIds.value.length === 0) return
  enrollingByStudents.value = true
  try {
    await batchEnrollCourseApi(selectedCourse.value.id, {
      mode: 'by_students',
      student_ids: selectedStudentIds.value
    })
    ElMessage.success(`已完成 ${selectedStudentIds.value.length} 名学生授权`)
    selectedStudentIds.value = []
    await fetchCourseEnrollments(selectedCourse.value.id)
  } finally {
    enrollingByStudents.value = false
  }
}

async function handleReview(row: CourseEnrollmentItem, status: 'enrolled' | 'rejected') {
  if (!selectedCourse.value) return
  reviewingId.value = row.id
  try {
    await reviewEnrollmentApi(row.id, status)
    ElMessage.success(status === 'enrolled' ? '已通过选课申请' : '已驳回选课申请')
    await fetchCourseEnrollments(selectedCourse.value.id)
  } finally {
    reviewingId.value = null
  }
}

// Course CRUD Modal
const presetMajors = [
  '计算机科学与技术',
  '软件工程',
  '数据科学与大数据技术',
  '人工智能',
  '网络工程',
  '信息安全'
]
const presetTags = ['编程基础', '算法', '数据库', '机器学习', '软件工程', 'Web开发', '人工智能', '系统架构']

const courseDialogVisible = ref(false)
const isEditingCourse = ref(false)
const editingCourseId = ref<number | null>(null)
const savingCourse = ref(false)
const courseFormRef = ref<FormInstance>()

const courseForm = reactive({
  course_code: '',
  title: '',
  description: '',
  credit: 3,
  total_hours: 48,
  status: 'published',
  target_majors: [] as string[],
  tags: [] as string[],
  prerequisite_ids: [] as number[]
})

const courseRules: FormRules = {
  course_code: [{ required: true, message: '请输入课程编号', trigger: 'blur' }],
  title: [{ required: true, message: '请输入课程名称', trigger: 'blur' }]
}

function openCreateCourse() {
  isEditingCourse.value = false
  editingCourseId.value = null
  Object.assign(courseForm, {
    course_code: '',
    title: '',
    description: '',
    credit: 3,
    total_hours: 48,
    status: 'published',
    target_majors: [],
    tags: [],
    prerequisite_ids: []
  })
  courseDialogVisible.value = true
  setTimeout(() => courseFormRef.value?.clearValidate(), 0)
}

function openEditCourse(course: CourseInfo) {
  isEditingCourse.value = true
  editingCourseId.value = course.id
  Object.assign(courseForm, {
    course_code: course.course_code,
    title: course.title,
    description: course.description || '',
    credit: course.credit ?? 3,
    total_hours: course.total_hours ?? 48,
    status: course.status || 'published',
    target_majors: [...(course.target_majors || [])],
    tags: [...(course.tags || [])],
    prerequisite_ids: [...(course.prerequisite_ids || [])]
  })
  courseDialogVisible.value = true
  setTimeout(() => courseFormRef.value?.clearValidate(), 0)
}

async function submitCourseForm() {
  if (!courseFormRef.value) return
  const valid = await courseFormRef.value.validate().catch(() => false)
  if (!valid) return

  savingCourse.value = true
  try {
    const payload = {
      course_code: courseForm.course_code,
      title: courseForm.title,
      description: courseForm.description || null,
      credit: courseForm.credit,
      total_hours: courseForm.total_hours,
      status: courseForm.status,
      target_majors: courseForm.target_majors,
      tags: courseForm.tags,
      prerequisite_ids: courseForm.prerequisite_ids
    }
    if (isEditingCourse.value && editingCourseId.value) {
      await updateCourseApi(editingCourseId.value, payload)
      ElMessage.success('课程信息已更新')
    } else {
      const created = await createCourseApi(payload)
      selectedCourse.value = created
      ElMessage.success('新课程创建成功')
    }
    courseDialogVisible.value = false
    await fetchCourses()
  } finally {
    savingCourse.value = false
  }
}

async function handleDeleteCourse(course: CourseInfo) {
  try {
    await ElMessageBox.confirm(
      `确定删除课程「${course.title} (${course.course_code})」吗？`,
      '删除课程确认',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
    )
    await deleteCourseApi(course.id)
    ElMessage.success('课程已删除')
    if (selectedCourse.value?.id === course.id) {
      selectedCourse.value = null
    }
    await fetchCourses()
  } catch {
    // cancelled
  }
}

onMounted(async () => {
  await Promise.all([fetchBaseUsers(), fetchCourses()])
})
</script>

<style scoped>
.split-layout {
  display: grid;
  grid-template-columns: 42% minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.left-pane,
.right-pane {
  min-height: 580px;
}

.pane-toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}

.course-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 640px;
  overflow-y: auto;
  padding-right: 4px;
}

.course-row-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 13px 14px;
  cursor: pointer;
  background: #ffffff;
  transition: all 0.15s ease;
}

.course-row-card:hover {
  border-color: var(--navy-600);
  background: var(--navy-50);
}

.course-row-card.is-selected {
  border-color: var(--navy-800);
  background: var(--navy-50);
  box-shadow: inset 3px 0 0 var(--navy-800);
}

.course-row-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.course-row-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.course-code-pill {
  font-size: 11px;
  font-weight: 700;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 2px 7px;
  border-radius: 5px;
}

.course-row-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-primary);
}

.course-row-actions {
  display: flex;
  flex-shrink: 0;
}

.course-row-meta {
  margin-top: 7px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--text-secondary);
}

.course-row-tags {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.selected-banner {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-light);
  margin-bottom: 8px;
}

.selected-code {
  font-size: 12px;
  font-weight: 700;
  color: var(--accent-blue);
  margin-bottom: 3px;
}

.selected-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--navy-800);
}

.selected-desc {
  margin: 5px 0 0;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.selected-stats {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.tab-section {
  padding-top: 6px;
}

.tab-tip {
  font-size: 13px;
  color: var(--text-secondary);
  background: var(--navy-50);
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  margin-bottom: 14px;
}

.add-teacher-bar {
  display: flex;
  gap: 10px;
}

.tab-footer-actions {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

.batch-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
  margin-bottom: 18px;
}

.batch-box {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 14px 16px;
  background: #fafcff;
}

.batch-box-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--navy-800);
  margin-bottom: 5px;
}

.batch-box-desc {
  margin: 0 0 10px;
  font-size: 12px;
  color: var(--text-muted);
}

.batch-form-row {
  display: flex;
  gap: 10px;
}

.sub-table-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 10px;
}

.approval-filter {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.muted-text {
  font-size: 12px;
  color: var(--text-muted);
}

.dialog-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 16px;
}

.dialog-grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0 14px;
}

@media (max-width: 1100px) {
  .split-layout {
    grid-template-columns: 1fr;
  }
}
</style>
