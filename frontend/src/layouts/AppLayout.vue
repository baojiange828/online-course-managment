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

        <nav ref="navRef" class="sidebar-nav">
          <div class="nav-group-label">
            {{ auth.role === 'teacher' ? '单课教学工作台' : '单课学习工作台' }}
          </div>
          <div class="nav-items-wrap">
            <div
              class="nav-liquid-pill"
              :class="{ 'is-visible': pillVisible, 'is-stretching': pillStretching }"
              :style="pillStyle"
              aria-hidden="true"
            />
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
          </div>
        </nav>
      </template>

      <!-- Dual-Layer Context Switch: Global Workbench -->
      <template v-else>
        <nav ref="navRef" class="sidebar-nav">
          <div class="nav-group-label">{{ globalGroupLabel }}</div>
          <div class="nav-items-wrap">
            <div
              class="nav-liquid-pill"
              :class="{ 'is-visible': pillVisible, 'is-stretching': pillStretching }"
              :style="pillStyle"
              aria-hidden="true"
            />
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
          </div>
        </nav>
      </template>

      <div class="sidebar-footer">
        <div
          class="sidebar-user-mini border-beam-dark-hover"
          v-spotlight="{ dark: true, maxTilt: 2.2 }"
        >
          <span class="beam-ring" aria-hidden="true" />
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

          <el-dropdown
            trigger="click"
            popper-class="glass-dropdown-popper"
            @command="handleUserCommand"
          >
            <div class="user-trigger border-beam-hover">
              <span class="beam-ring" aria-hidden="true" />
              <span class="user-trigger-avatar">{{ userInitial }}</span>
              <span class="user-name">{{ auth.user?.real_name || auth.user?.username }}</span>
              <el-icon class="user-caret"><ArrowDown /></el-icon>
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
                <el-dropdown-item command="logout" class="is-danger-item">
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
      class="glass-dialog"
      modal-class="glass-dialog-overlay"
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
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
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
      { key: 'lesson-prep', to: `/teacher/courses/${cid}/lesson-prep`, label: '智能备课', icon: 'MagicStick', badge: '', alertCount: 0 }
    ]
  }
  return [
    { key: 'resources', to: `/student/courses/${cid}/resources`, label: '教学资源', icon: 'FolderOpened', badge: '', alertCount: 0 },
    { key: 'homeworks', to: `/student/courses/${cid}/homeworks`, label: '课程作业', icon: 'EditPen', badge: '', alertCount: cur?.pending_homework_count || 0 },
    { key: 'quizzes', to: `/student/courses/${cid}/quizzes`, label: '在线测验与成绩', icon: 'DocumentChecked', badge: '', alertCount: 0 },
    { key: 'discussions', to: `/student/courses/${cid}/discussions`, label: '课程主题讨论', icon: 'ChatDotRound', badge: '', alertCount: 0 },
    { key: 'ai-tutor', to: `/student/courses/${cid}/ai-tutor`, label: 'AI导学与笔记', icon: 'ChatLineRound', badge: '', alertCount: 0 },
    { key: 'wrong-questions', to: `/student/courses/${cid}/wrong-questions`, label: '错题靶向练习', icon: 'Aim', badge: '', alertCount: 0 }
  ]
})

const activeGlobalMenuKey = computed(() => route.meta.activeMenuKey || route.path)
const activeCourseMenuKey = computed(() => route.meta.activeMenuKey || '')

// Liquid Glass Droplet Sliding Pill state
const navRef = ref<HTMLElement | null>(null)
const pillTop = ref(0)
const pillHeight = ref(42)
const pillVisible = ref(false)
const pillStretching = ref(false)
let stretchTimer: ReturnType<typeof setTimeout> | null = null

const pillStyle = computed(() => ({
  transform: `translate3d(0, ${pillTop.value}px, 0) scaleY(${pillStretching.value ? 1.16 : 1}) scaleX(${pillStretching.value ? 0.96 : 1})`,
  height: `${pillHeight.value}px`
}))

function updateLiquidPill(animateStretch: boolean) {
  nextTick(() => {
    const navEl = navRef.value
    if (!navEl) return
    const activeEl = navEl.querySelector('.nav-item.is-active') as HTMLElement | null
    if (!activeEl) {
      pillVisible.value = false
      return
    }
    const nextTop = activeEl.offsetTop
    const nextHeight = activeEl.offsetHeight
    const moved = pillVisible.value && Math.abs(nextTop - pillTop.value) > 4

    if (animateStretch && moved) {
      pillStretching.value = true
      if (stretchTimer) clearTimeout(stretchTimer)
      stretchTimer = setTimeout(() => {
        pillStretching.value = false
      }, 170)
    }

    pillTop.value = nextTop
    pillHeight.value = nextHeight
    pillVisible.value = true
  })
}

watch(
  [activeGlobalMenuKey, activeCourseMenuKey, isCourseContext],
  ([, , inCtx], [, , prevInCtx]) => {
    updateLiquidPill(inCtx === prevInCtx)
  },
  { flush: 'post' }
)

watch(
  [globalMenuItems, courseMenuItems],
  () => updateLiquidPill(false),
  { flush: 'post' }
)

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
        type: 'warning',
        customClass: 'glass-message-box'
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
  updateLiquidPill(false)
})

onBeforeUnmount(() => {
  auth.stopHeartbeat()
  if (stretchTimer) clearTimeout(stretchTimer)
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
  background:
    radial-gradient(circle at 15% 18%, rgba(99, 102, 241, 0.24) 0%, transparent 48%),
    radial-gradient(circle at 85% 78%, rgba(56, 189, 248, 0.16) 0%, transparent 50%),
    linear-gradient(180deg, #162e54 0%, #102442 52%, #0c1b33 100%);
  color: #ffffff;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 30;
  box-shadow: 4px 0 24px rgba(10, 22, 46, 0.22);
  overflow: hidden;
}

.app-sidebar::before {
  content: '';
  position: absolute;
  top: 22%;
  left: -40%;
  width: 190%;
  height: 76px;
  transform: rotate(-18deg);
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(147, 197, 253, 0.14) 45%,
    rgba(255, 255, 255, 0.16) 55%,
    transparent 100%
  );
  pointer-events: none;
  filter: blur(8px);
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
  border-radius: 10px;
  background: linear-gradient(145deg, rgba(255, 255, 255, 0.22) 0%, rgba(147, 197, 253, 0.1) 100%);
  border: 1px solid rgba(255, 255, 255, 0.24);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.42);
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
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(12px);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22);
  color: #ffffff;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.18s ease, transform 0.18s ease;
}

.back-btn:hover {
  background: rgba(255, 255, 255, 0.16);
  transform: translateX(-2px);
}

.course-identity-card {
  background: linear-gradient(145deg, rgba(255, 255, 255, 0.14) 0%, rgba(147, 197, 253, 0.06) 100%);
  backdrop-filter: blur(16px) saturate(160%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
  border: 1px solid rgba(255, 255, 255, 0.2);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.34),
    0 6px 18px rgba(6, 15, 34, 0.22);
  border-radius: 12px;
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
  position: relative;
  flex: 1;
  padding: 14px 12px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}

.nav-items-wrap {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

/* Liquid Glass Droplet Sliding Selection Pill */
.nav-liquid-pill {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  border-radius: 12px;
  pointer-events: none;
  z-index: 0;
  opacity: 0;
  background: linear-gradient(
    135deg,
    rgba(255, 255, 255, 0.24) 0%,
    rgba(147, 197, 253, 0.14) 55%,
    rgba(255, 255, 255, 0.18) 100%
  );
  backdrop-filter: blur(18px) saturate(185%);
  -webkit-backdrop-filter: blur(18px) saturate(185%);
  border: 1px solid rgba(255, 255, 255, 0.34);
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.62),
    inset 0 -1px 1px rgba(147, 197, 253, 0.22),
    0 8px 22px rgba(5, 13, 30, 0.32);
  transform-origin: center center;
  will-change: transform, height;
  transition:
    transform 0.38s cubic-bezier(0.22, 1.18, 0.36, 1),
    height 0.26s ease,
    opacity 0.2s ease;
}

.nav-liquid-pill.is-visible {
  opacity: 1;
}

.nav-liquid-pill.is-stretching {
  box-shadow:
    inset 0 1px 2px rgba(255, 255, 255, 0.78),
    inset 0 -1px 2px rgba(125, 211, 252, 0.36),
    0 10px 26px rgba(56, 189, 248, 0.22);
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
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  color: rgba(226, 232, 240, 0.8);
  font-size: 14px;
  font-weight: 500;
  transition: background 0.16s ease, color 0.18s ease;
}

.nav-item:hover:not(.is-active) {
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
}

.nav-item.is-active {
  background: transparent;
  color: #ffffff;
  font-weight: 600;
  text-shadow: 0 1px 8px rgba(7, 18, 40, 0.35);
}

.nav-item.is-active .nav-icon {
  color: #bae6fd;
  filter: drop-shadow(0 0 6px rgba(125, 211, 252, 0.65));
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
  position: relative;
  padding: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.sidebar-footer::before {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(
    180px circle at 22% 85%,
    rgba(56, 189, 248, 0.16) 0%,
    transparent 70%
  );
  pointer-events: none;
}

.sidebar-user-mini {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 11px;
  border-radius: 13px;
  background: linear-gradient(
    135deg,
    rgba(255, 255, 255, 0.17) 0%,
    rgba(147, 197, 253, 0.09) 55%,
    rgba(255, 255, 255, 0.13) 100%
  );
  backdrop-filter: blur(18px) saturate(180%);
  -webkit-backdrop-filter: blur(18px) saturate(180%);
  border: 1px solid rgba(255, 255, 255, 0.26);
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.5),
    inset 0 -1px 1px rgba(147, 197, 253, 0.18),
    0 8px 22px rgba(4, 12, 28, 0.34);
  transition: background 0.22s ease, border-color 0.22s ease, box-shadow 0.24s ease;
}

.sidebar-user-mini:hover {
  background: linear-gradient(
    135deg,
    rgba(255, 255, 255, 0.24) 0%,
    rgba(147, 197, 253, 0.15) 55%,
    rgba(255, 255, 255, 0.19) 100%
  );
  border-color: rgba(255, 255, 255, 0.38);
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.66),
    inset 0 -1px 1px rgba(125, 211, 252, 0.28),
    0 12px 26px rgba(4, 12, 28, 0.42);
}

.user-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: linear-gradient(
    145deg,
    rgba(255, 255, 255, 0.3) 0%,
    rgba(125, 211, 252, 0.18) 100%
  );
  border: 1px solid rgba(255, 255, 255, 0.36);
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.58),
    0 3px 10px rgba(4, 12, 28, 0.28);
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
  text-shadow: 0 1px 6px rgba(4, 12, 28, 0.35);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-mini-sub {
  font-size: 11px;
  color: rgba(226, 232, 240, 0.78);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.app-main {
  position: relative;
  flex: 1;
  margin-left: var(--sidebar-width);
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: linear-gradient(145deg, #e9f1fc 0%, #f3f7fd 48%, #edf2fc 100%);
}

/* Soft Glacier Aurora Ambient Backdrop so Light Liquid Glass cards visibly refract light */
.app-main::before {
  content: '';
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  left: var(--sidebar-width);
  pointer-events: none;
  z-index: 0;
  background:
    radial-gradient(620px circle at 14% 12%, rgba(56, 189, 248, 0.22) 0%, transparent 62%),
    radial-gradient(680px circle at 88% 18%, rgba(99, 102, 241, 0.17) 0%, transparent 60%),
    radial-gradient(720px circle at 54% 92%, rgba(125, 211, 252, 0.22) 0%, transparent 62%),
    linear-gradient(
      122deg,
      transparent 22%,
      rgba(255, 255, 255, 0.62) 45%,
      rgba(186, 230, 253, 0.28) 54%,
      transparent 72%
    );
}

.app-topbar {
  height: var(--topbar-height);
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.76) 0%,
    rgba(246, 250, 255, 0.64) 100%
  );
  backdrop-filter: blur(20px) saturate(180%);
  -webkit-backdrop-filter: blur(20px) saturate(180%);
  border-bottom: 1px solid rgba(255, 255, 255, 0.88);
  box-shadow:
    inset 0 -1px 0 rgba(148, 163, 184, 0.16),
    0 4px 20px rgba(27, 54, 93, 0.05);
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
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 5px 12px 5px 6px;
  border-radius: 999px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--navy-900);
  background: linear-gradient(
    145deg,
    rgba(255, 255, 255, 0.78) 0%,
    rgba(238, 245, 255, 0.62) 100%
  );
  backdrop-filter: blur(14px) saturate(175%);
  -webkit-backdrop-filter: blur(14px) saturate(175%);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.96),
    0 3px 12px rgba(27, 54, 93, 0.07);
  transition: background 0.2s ease, box-shadow 0.22s ease, transform 0.2s ease;
}

.user-trigger:hover {
  background: linear-gradient(
    145deg,
    rgba(255, 255, 255, 0.94) 0%,
    rgba(234, 243, 255, 0.8) 100%
  );
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.98),
    0 6px 18px rgba(27, 54, 93, 0.12);
  transform: translateY(-1px);
}

.user-trigger-avatar {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: linear-gradient(135deg, #1b365d 0%, #2b6cb0 100%);
  color: #ffffff;
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 6px rgba(27, 54, 93, 0.24);
}

.user-caret {
  font-size: 12px;
  color: var(--text-secondary);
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
  position: relative;
  z-index: 1;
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
  .app-main::before {
    left: 0;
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
