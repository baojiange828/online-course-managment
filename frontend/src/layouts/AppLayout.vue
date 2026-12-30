<template>
  <div class="app-shell">
    <!-- Mobile Drawer Overlay -->
    <div v-if="mobileMenuOpen" class="mobile-backdrop" @click="mobileMenuOpen = false" />

    <!-- Academic Deep Navy Sidebar -->
    <aside class="app-sidebar" :class="{ 'is-mobile-open': mobileMenuOpen }">
      <div class="sidebar-brand" @click="goHome">
        <div class="brand-logo">
          <el-icon :size="20"><School /></el-icon>
        </div>
        <div class="brand-text">
          <div class="brand-title">在线课程管理系统</div>
          <div class="brand-role">{{ roleWorkbenchTitle }}</div>
        </div>
      </div>

      <!-- Dual-Layer Context Switch: Single-Course Workbench -->
      <template v-if="isCourseContext && courseId">
        <div class="context-header">
          <button type="button" class="back-btn" @click="exitCourseContext">
            <el-icon><ArrowLeft /></el-icon>
            <span>{{ backButtonLabel }}</span>
          </button>

          <div class="course-identity-card" v-loading="courseContext.loading">
            <div class="course-identity-code">
              {{ courseContext.currentCourse?.course_code || `COURSE-${courseId}` }}
            </div>
            <div class="course-identity-title" :title="courseContext.currentCourse?.title">
              {{ courseContext.currentCourse?.title || '加载课程信息中...' }}
            </div>
            <div class="course-identity-meta">
              <span v-if="courseContext.currentCourse?.credit">
                {{ courseContext.currentCourse.credit }} 学分
              </span>
              <span v-if="courseContext.currentCourse?.total_hours">
                {{ courseContext.currentCourse.total_hours }} 学时
              </span>
              <span v-if="auth.role === 'teacher' && courseContext.currentCourse?.student_count !== undefined">
                {{ courseContext.currentCourse.student_count }} 名学生
              </span>
            </div>
          </div>
        </div>

        <nav class="sidebar-nav">
          <div class="nav-group-label">
            {{ auth.role === 'teacher' ? '单课教学工作台' : '单课学习工作台' }}
          </div>
          <router-link
            v-for="item in courseMenuItems"
            :key="item.key"
            :to="item.to"
            class="nav-item"
            :class="{ 'is-active': activeCourseMenuKey === item.key }"
            @click="mobileMenuOpen = false"
          >
            <el-icon class="nav-icon"><component :is="item.icon" /></el-icon>
            <span class="nav-label">{{ item.label }}</span>
            <span
              v-if="item.alertCount && item.alertCount > 0"
              class="nav-alert-dot"
              :title="`有 ${item.alertCount} 项待处理`"
            >
              {{ item.alertCount > 99 ? '99+' : item.alertCount }}
            </span>
            <span v-else-if="item.badge" class="nav-badge">{{ item.badge }}</span>
          </router-link>
        </nav>
      </template>

      <!-- Dual-Layer Context Switch: Global Workbench -->
      <template v-else>
        <nav class="sidebar-nav">
          <div class="nav-group-label">{{ globalGroupLabel }}</div>
          <router-link
            v-for="item in globalMenuItems"
            :key="item.to"
            :to="item.to"
            class="nav-item"
            :class="{ 'is-active': activeGlobalMenuKey === item.to }"
            @click="mobileMenuOpen = false"
          >
            <el-icon class="nav-icon"><component :is="item.icon" /></el-icon>
            <span class="nav-label">{{ item.label }}</span>
          </router-link>
        </nav>
      </template>

      <div class="sidebar-footer">
        <div class="sidebar-user-mini">
          <div class="user-avatar">{{ userInitial }}</div>
          <div class="user-mini-info">
            <div class="user-mini-name">{{ auth.user?.real_name || auth.user?.username }}</div>
            <div class="user-mini-sub">
              {{ auth.user?.user_code }}
              <template v-if="auth.user?.class_name"> · {{ auth.user.class_name }}</template>
            </div>
          </div>
        </div>
      </div>
    </aside>

    <!-- Main Content Area -->
    <div class="app-main">
      <header class="app-topbar">
        <div class="topbar-left">
          <button
            type="button"
            class="mobile-menu-btn"
            aria-label="展开导航"
            @click="mobileMenuOpen = !mobileMenuOpen"
          >
            <el-icon :size="20"><Menu /></el-icon>
          </button>

          <div class="topbar-breadcrumb">
            <span v-if="isCourseContext && courseContext.currentCourse" class="crumb-course">
              {{ courseContext.currentCourse.title }}
            </span>
            <el-icon v-if="isCourseContext && courseContext.currentCourse" class="crumb-sep">
              <ArrowRight />
            </el-icon>
            <span class="crumb-current">{{ route.meta.title || '工作台' }}</span>
          </div>
        </div>

        <div class="topbar-right">
          <el-tag :type="getRoleTagType(auth.role)" effect="light" round size="small">
            {{ getRoleLabel(auth.role) }}
          </el-tag>

          <el-dropdown trigger="click" @command="handleUserCommand">
            <div class="user-trigger">
              <span class="user-name">{{ auth.user?.real_name || auth.user?.username }}</span>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>
                  <div class="dropdown-profile">
                    <div>{{ auth.user?.real_name }}（{{ auth.user?.username }}）</div>
                    <div v-if="auth.user?.major" class="dropdown-profile-sub">
                      {{ auth.user.major }} {{ auth.user.class_name || '' }}
                    </div>
                  </div>
                </el-dropdown-item>
                <el-dropdown-item divided command="password">
                  <el-icon><Key /></el-icon>
                  修改密码
                </el-dropdown-item>
                <el-dropdown-item command="logout">
                  <el-icon><SwitchButton /></el-icon>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="app-content">
        <router-view />
      </main>
    </div>

    <!-- Change Password Modal -->
    <el-dialog
      v-model="pwdDialogVisible"
      title="修改登录密码"
      width="420px"
      :close-on-click-modal="false"
      @closed="resetPwdForm"
    >
      <el-form
        ref="pwdFormRef"
        :model="pwdForm"
        :rules="pwdRules"
        label-position="top"
      >
        <el-form-item label="当前密码" prop="old_password">
          <el-input
            v-model="pwdForm.old_password"
            type="password"
            show-password
            placeholder="请输入当前密码"
          />
        </el-form-item>
        <el-form-item label="新密码" prop="new_password">
          <el-input
            v-model="pwdForm.new_password"
            type="password"
            show-password
            placeholder="至少 6 位字符"
          />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirm_password">
          <el-input
            v-model="pwdForm.confirm_password"
            type="password"
            show-password
            placeholder="请再次输入新密码"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="pwdSubmitting" @click="submitChangePassword">
          确认修改
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { getDefaultHomeByRole, useAuthStore } from '@/stores/auth'
import { useCourseContextStore } from '@/stores/courseContext'
import { getRoleLabel, getRoleTagType } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const courseContext = useCourseContextStore()

const mobileMenuOpen = ref(false)

const isCourseContext = computed(() => Boolean(route.meta.inCourseContext))
const courseId = computed<number | null>(() => {
  const raw = route.params.courseId
  if (!raw) return null
  const num = Number(raw)
  return Number.isFinite(num) ? num : null
})

watch(
  [isCourseContext, courseId, () => route.fullPath],
  ([inCtx, cid]) => {
    if (inCtx && cid) {
      courseContext.loadCourse(cid, true).catch(() => {
        // Error toast handled by interceptor
      })
    } else if (!inCtx) {
      courseContext.clearCourse()
    }
  },
  { immediate: true }
)

const roleWorkbenchTitle = computed(() => {
  if (auth.role === 'admin') return '管理员端工作台'
  if (auth.role === 'teacher') return '教师端教学工作台'
  if (auth.role === 'student') return '学生端学习工作台'
  return '教学平台'
})

const globalGroupLabel = computed(() => {
  if (auth.role === 'admin') return '平台教务管控'
  if (auth.role === 'teacher') return '全局教学导航'
  return '全局学习导航'
})

const backButtonLabel = computed(() =>
  auth.role === 'teacher' ? '返回授课列表' : '返回我的课程'
)

const globalMenuItems = computed(() => {
  if (auth.role === 'admin') {
    return [
      { to: '/admin/overview', label: '平台总览', icon: 'DataBoard' },
      { to: '/admin/users', label: '用户管理', icon: 'User' },
      { to: '/admin/courses/permissions', label: '课程与权限分配', icon: 'Key' }
    ]
  }
  if (auth.role === 'teacher') {
    return [
      { to: '/teacher/overview', label: '教学概览', icon: 'DataBoard' },
      { to: '/teacher/courses', label: '我的授课课程', icon: 'Reading' }
    ]
  }
  return [
    { to: '/student/overview', label: '学习概览', icon: 'DataBoard' },
    { to: '/student/courses', label: '我的课程', icon: 'Reading' },
    { to: '/student/recommendations', label: '课程推荐', icon: 'Compass' }
  ]
})

const courseMenuItems = computed(() => {
  const cid = courseId.value
  if (!cid) return []
  const cur = courseContext.currentCourse
  if (auth.role === 'teacher') {
    return [
      { key: 'resources', to: `/teacher/courses/${cid}/resources`, label: '章节与资源', icon: 'FolderOpened', badge: '', alertCount: 0 },
      { key: 'enrollments', to: `/teacher/courses/${cid}/enrollments`, label: '选课申请审批', icon: 'Finished', badge: '', alertCount: cur?.pending_enrollment_count || 0 },
      { key: 'homeworks', to: `/teacher/courses/${cid}/homeworks`, label: '作业与智能评阅', icon: 'EditPen', badge: '', alertCount: cur?.pending_grading_count || 0 },
      { key: 'quizzes', to: `/teacher/courses/${cid}/quizzes`, label: '题库与测验', icon: 'DocumentChecked', badge: '', alertCount: 0 },
      { key: 'discussions', to: `/teacher/courses/${cid}/discussions`, label: '课程讨论管理', icon: 'ChatDotRound', badge: '', alertCount: 0 },
      { key: 'lesson-prep', to: `/teacher/courses/${cid}/lesson-prep`, label: '智能备课', icon: 'MagicStick', badge: 'V3', alertCount: 0 }
    ]
  }
  return [
    { key: 'resources', to: `/student/courses/${cid}/resources`, label: '教学资源', icon: 'FolderOpened', badge: '', alertCount: 0 },
    { key: 'homeworks', to: `/student/courses/${cid}/homeworks`, label: '课程作业', icon: 'EditPen', badge: '', alertCount: cur?.pending_homework_count || 0 },
    { key: 'quizzes', to: `/student/courses/${cid}/quizzes`, label: '在线测验与成绩', icon: 'DocumentChecked', badge: '', alertCount: 0 },
    { key: 'discussions', to: `/student/courses/${cid}/discussions`, label: '课程主题讨论', icon: 'ChatDotRound', badge: '', alertCount: 0 },
    { key: 'ai-tutor', to: `/student/courses/${cid}/ai-tutor`, label: 'AI导学与笔记', icon: 'ChatLineRound', badge: 'V3', alertCount: 0 },
    { key: 'wrong-questions', to: `/student/courses/${cid}/wrong-questions`, label: '错题靶向练习', icon: 'Aim', badge: 'V3', alertCount: 0 }
  ]
})

const activeGlobalMenuKey = computed(() => route.meta.activeMenuKey || route.path)
const activeCourseMenuKey = computed(() => route.meta.activeMenuKey || '')

const userInitial = computed(() => {
  const name = auth.user?.real_name || auth.user?.username || 'U'
  return name.slice(0, 1).toUpperCase()
})

function goHome() {
  router.push(getDefaultHomeByRole(auth.role))
}

function exitCourseContext() {
  mobileMenuOpen.value = false
  router.push(auth.role === 'teacher' ? '/teacher/courses' : '/student/courses')
}

// Change Password Dialog
const pwdDialogVisible = ref(false)
const pwdSubmitting = ref(false)
const pwdFormRef = ref<FormInstance>()
const pwdForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const pwdRules: FormRules = {
  old_password: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '新密码至少需要 6 位字符', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: '请再次确认新密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== pwdForm.new_password) {
          callback(new Error('两次输入的新密码不一致'))
        } else {
          callback()
        }
      },
      trigger: 'blur'
    }
  ]
}

function resetPwdForm() {
  pwdForm.old_password = ''
  pwdForm.new_password = ''
  pwdForm.confirm_password = ''
  pwdFormRef.value?.clearValidate()
}

async function submitChangePassword() {
  if (!pwdFormRef.value) return
  const valid = await pwdFormRef.value.validate().catch(() => false)
  if (!valid) return

  pwdSubmitting.value = true
  try {
    await auth.changePassword({
      old_password: pwdForm.old_password,
      new_password: pwdForm.new_password
    })
    ElMessage.success('密码修改成功，请妥善保管新密码')
    pwdDialogVisible.value = false
  } finally {
    pwdSubmitting.value = false
  }
}

async function handleUserCommand(command: string) {
  if (command === 'password') {
    pwdDialogVisible.value = true
    return
  }
  if (command === 'logout') {
    try {
      await ElMessageBox.confirm('确定要退出当前账号吗？', '退出登录', {
        confirmButtonText: '确认退出',
        cancelButtonText: '取消',
        type: 'warning'
      })
      await auth.logout()
      courseContext.clearCourse()
      router.push('/login')
    } catch {
      // cancelled
    }
  }
}

onMounted(() => {
  if (auth.isAuthenticated) {
    auth.startHeartbeat()
  }
})

onBeforeUnmount(() => {
  auth.stopHeartbeat()
})
</script>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background-color: var(--canvas-bg);
}

.app-sidebar {
  width: var(--sidebar-width);
  background: linear-gradient(180deg, #1b365d 0%, #142a4a 100%);
  color: #ffffff;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 30;
  box-shadow: 2px 0 12px rgba(16, 36, 64, 0.16);
}

.sidebar-brand {
  height: var(--topbar-height);
  padding: 0 18px;
  display: flex;
  align-items: center;
  gap: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  cursor: pointer;
}

.brand-logo {
  width: 36px;
  height: 36px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.14);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #ffffff;
  flex-shrink: 0;
}

.brand-title {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.02em;
  line-height: 1.25;
}

.brand-role {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.68);
  margin-top: 2px;
}

.context-header {
  padding: 14px 14px 10px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.back-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 7px 10px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s ease;
}

.back-btn:hover {
  background: rgba(255, 255, 255, 0.18);
}

.course-identity-card {
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 9px;
  padding: 11px 12px;
}

.course-identity-code {
  font-size: 11px;
  font-weight: 600;
  color: #93c5fd;
  letter-spacing: 0.04em;
  margin-bottom: 4px;
}

.course-identity-title {
  font-size: 14px;
  font-weight: 600;
  color: #ffffff;
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.course-identity-meta {
  margin-top: 7px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.72);
}

.sidebar-nav {
  flex: 1;
  padding: 14px 12px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-group-label {
  font-size: 11px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.5);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 4px 10px 8px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  color: rgba(255, 255, 255, 0.82);
  font-size: 14px;
  font-weight: 500;
  transition: background 0.16s ease, color 0.16s ease;
}

.nav-item:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #ffffff;
}

.nav-item.is-active {
  background: #ffffff;
  color: var(--navy-800);
  font-weight: 600;
  box-shadow: 0 3px 10px rgba(10, 22, 42, 0.22);
}

.nav-icon {
  font-size: 17px;
  flex-shrink: 0;
}

.nav-label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.nav-badge {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  color: rgba(255, 255, 255, 0.85);
}

.nav-alert-dot {
  min-width: 19px;
  height: 19px;
  padding: 0 5px;
  border-radius: 999px;
  background: #ef4444;
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
  box-shadow: 0 0 0 2px rgba(239, 68, 68, 0.28);
  flex-shrink: 0;
}

.nav-item.is-active .nav-badge {
  background: var(--navy-100);
  color: var(--navy-800);
}

.sidebar-footer {
  padding: 12px 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.sidebar-user-mini {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
  font-weight: 700;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.user-mini-info {
  min-width: 0;
}

.user-mini-name {
  font-size: 13px;
  font-weight: 600;
  color: #ffffff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-mini-sub {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.65);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.app-main {
  flex: 1;
  margin-left: var(--sidebar-width);
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.app-topbar {
  height: var(--topbar-height);
  background: var(--card-bg);
  border-bottom: 1px solid var(--border-color);
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  position: sticky;
  top: 0;
  z-index: 20;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.mobile-menu-btn {
  display: none;
  border: 1px solid var(--border-color);
  background: #ffffff;
  border-radius: 6px;
  width: 34px;
  height: 34px;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: var(--navy-800);
}

.topbar-breadcrumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  min-width: 0;
}

.crumb-course {
  color: var(--text-secondary);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 280px;
}

.crumb-sep {
  color: var(--text-muted);
  font-size: 13px;
}

.crumb-current {
  font-weight: 700;
  color: var(--text-primary);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.user-trigger {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  padding: 6px 10px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-primary);
  transition: background 0.15s ease;
}

.user-trigger:hover {
  background: var(--navy-50);
}

.dropdown-profile {
  font-size: 13px;
  color: var(--text-primary);
  font-weight: 600;
}

.dropdown-profile-sub {
  font-size: 12px;
  color: var(--text-muted);
  font-weight: 400;
  margin-top: 2px;
}

.app-content {
  flex: 1;
  padding: 22px 24px 32px;
  max-width: 1480px;
  width: 100%;
  margin: 0 auto;
}

.mobile-backdrop {
  display: none;
}

@media (max-width: 960px) {
  .app-sidebar {
    transform: translateX(-100%);
    transition: transform 0.22s ease;
  }
  .app-sidebar.is-mobile-open {
    transform: translateX(0);
  }
  .app-main {
    margin-left: 0;
  }
  .mobile-menu-btn {
    display: inline-flex;
  }
  .mobile-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.45);
    z-index: 25;
  }
  .app-content {
    padding: 16px;
  }
}
</style>
