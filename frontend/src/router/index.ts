import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import AppLayout from '@/layouts/AppLayout.vue'
import { getDefaultHomeByRole, useAuthStore } from '@/stores/auth'
import type { UserRole } from '@/types'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    requiresAuth?: boolean
    roles?: UserRole[]
    inCourseContext?: boolean
    activeMenuKey?: string
  }
}

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: () => {
      const auth = useAuthStore()
      return auth.isAuthenticated ? getDefaultHomeByRole(auth.role) : '/login'
    }
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/public/LoginView.vue'),
    meta: { title: '用户登录', requiresAuth: false }
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/public/RegisterView.vue'),
    meta: { title: '用户注册', requiresAuth: false }
  },
  {
    path: '/admin',
    component: AppLayout,
    redirect: '/admin/overview',
    meta: { requiresAuth: true, roles: ['admin'] },
    children: [
      {
        path: 'overview',
        name: 'AdminOverview',
        component: () => import('@/views/admin/AdminOverview.vue'),
        meta: { title: '平台总览', requiresAuth: true, roles: ['admin'], activeMenuKey: '/admin/overview' }
      },
      {
        path: 'users',
        name: 'AdminUsers',
        component: () => import('@/views/admin/AdminUsers.vue'),
        meta: { title: '用户管理', requiresAuth: true, roles: ['admin'], activeMenuKey: '/admin/users' }
      },
      {
        path: 'courses/permissions',
        name: 'AdminCoursePermissions',
        component: () => import('@/views/admin/AdminCoursePermissions.vue'),
        meta: {
          title: '课程与权限分配',
          requiresAuth: true,
          roles: ['admin'],
          activeMenuKey: '/admin/courses/permissions'
        }
      }
    ]
  },
  {
    path: '/teacher',
    component: AppLayout,
    redirect: '/teacher/overview',
    meta: { requiresAuth: true, roles: ['teacher'] },
    children: [
      {
        path: 'overview',
        name: 'TeacherOverview',
        component: () => import('@/views/teacher/TeacherOverview.vue'),
        meta: { title: '教学概览', requiresAuth: true, roles: ['teacher'], activeMenuKey: '/teacher/overview' }
      },
      {
        path: 'courses',
        name: 'TeacherCourses',
        component: () => import('@/views/teacher/TeacherCourses.vue'),
        meta: {
          title: '我的授课课程',
          requiresAuth: true,
          roles: ['teacher'],
          activeMenuKey: '/teacher/courses'
        }
      },
      {
        path: 'courses/:courseId',
        redirect: (to) => `/teacher/courses/${to.params.courseId}/resources`
      },
      {
        path: 'courses/:courseId/resources',
        name: 'TeacherCourseResources',
        component: () => import('@/views/teacher/TeacherCourseResources.vue'),
        meta: {
          title: '章节与资源管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'resources'
        }
      },
      {
        path: 'courses/:courseId/enrollments',
        name: 'TeacherCourseEnrollments',
        component: () => import('@/views/teacher/TeacherCourseEnrollments.vue'),
        meta: {
          title: '选课申请审批',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'enrollments'
        }
      },
      {
        path: 'courses/:courseId/lesson-prep',
        name: 'TeacherLessonPrep',
        component: () => import('@/views/teacher/TeacherLessonPrep.vue'),
        meta: {
          title: '智能备课工作台',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'lesson-prep'
        }
      },
      {
        path: 'courses/:courseId/homeworks',
        name: 'TeacherHomeworks',
        component: () => import('@/views/teacher/TeacherHomeworks.vue'),
        meta: {
          title: '作业与评阅',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'homeworks'
        }
      },
      {
        path: 'courses/:courseId/homeworks/:homeworkId/grading',
        name: 'TeacherHomeworkGrading',
        component: () => import('@/views/teacher/TeacherHomeworkGrading.vue'),
        meta: {
          title: '作业批改工作台',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'homeworks'
        }
      },
      {
        path: 'courses/:courseId/questions',
        name: 'TeacherQuestions',
        component: () => import('@/views/teacher/TeacherQuestions.vue'),
        meta: {
          title: '测验题库管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/quizzes',
        name: 'TeacherQuizzes',
        component: () => import('@/views/teacher/TeacherQuizzes.vue'),
        meta: {
          title: '题库与测验管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/grades',
        name: 'TeacherCourseGrades',
        component: () => import('@/views/teacher/TeacherCourseGrades.vue'),
        meta: {
          title: '课程成绩统计看板',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/discussions',
        name: 'TeacherDiscussions',
        component: () => import('@/views/teacher/TeacherDiscussions.vue'),
        meta: {
          title: '课程讨论管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'discussions'
        }
      }
    ]
  },
  {
    path: '/student',
    component: AppLayout,
    redirect: '/student/overview',
    meta: { requiresAuth: true, roles: ['student'] },
    children: [
      {
        path: 'overview',
        name: 'StudentOverview',
        component: () => import('@/views/student/StudentOverview.vue'),
        meta: { title: '学习概览', requiresAuth: true, roles: ['student'], activeMenuKey: '/student/overview' }
      },
      {
        path: 'courses',
        name: 'StudentCourses',
        component: () => import('@/views/student/StudentCourses.vue'),
        meta: { title: '我的课程', requiresAuth: true, roles: ['student'], activeMenuKey: '/student/courses' }
      },
      {
        path: 'recommendations',
        name: 'StudentRecommendations',
        component: () => import('@/views/student/StudentRecommendations.vue'),
        meta: {
          title: '课程推荐',
          requiresAuth: true,
          roles: ['student'],
          activeMenuKey: '/student/recommendations'
        }
      },
      {
        path: 'courses/:courseId',
        redirect: (to) => `/student/courses/${to.params.courseId}/resources`
      },
      {
        path: 'courses/:courseId/resources',
        name: 'StudentCourseResources',
        component: () => import('@/views/student/StudentCourseResources.vue'),
        meta: {
          title: '教学资源学习',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'resources'
        }
      },
      {
        path: 'courses/:courseId/homeworks',
        name: 'StudentHomeworks',
        component: () => import('@/views/student/StudentHomeworks.vue'),
        meta: {
          title: '课程作业',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'homeworks'
        }
      },
      {
        path: 'courses/:courseId/homeworks/:homeworkId',
        name: 'StudentHomeworkDetail',
        component: () => import('@/views/student/StudentHomeworkDetail.vue'),
        meta: {
          title: '作业详情与提交',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'homeworks'
        }
      },
      {
        path: 'courses/:courseId/quizzes',
        name: 'StudentQuizzes',
        component: () => import('@/views/student/StudentQuizzes.vue'),
        meta: {
          title: '在线测验与成绩',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/quizzes/:quizId/attempt',
        name: 'StudentQuizAttempt',
        component: () => import('@/views/student/StudentQuizAttempt.vue'),
        meta: {
          title: '在线测验答题',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/grades',
        name: 'StudentCourseGrades',
        component: () => import('@/views/student/StudentCourseGrades.vue'),
        meta: {
          title: '个人课程成绩概况',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/quiz-wrong-questions',
        name: 'StudentCourseWrongBook',
        component: () => import('@/views/student/StudentCourseWrongBook.vue'),
        meta: {
          title: '本课错题记录',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes'
        }
      },
      {
        path: 'courses/:courseId/ai-tutor',
        name: 'StudentAiTutor',
        component: () => import('@/views/student/StudentAiTutor.vue'),
        meta: {
          title: 'AI导学与笔记',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'ai-tutor'
        }
      },
      {
        path: 'courses/:courseId/wrong-questions',
        name: 'StudentWrongQuestions',
        component: () => import('@/views/student/StudentWrongQuestions.vue'),
        meta: {
          title: '错题靶向练习',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'wrong-questions'
        }
      },
      {
        path: 'courses/:courseId/discussions',
        name: 'StudentDiscussions',
        component: () => import('@/views/student/StudentDiscussions.vue'),
        meta: {
          title: '课程主题讨论',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'discussions'
        }
      }
    ]
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach(async (to, _from, next) => {
  const auth = useAuthStore()

  if (to.meta.title) {
    document.title = `${to.meta.title} - 在线课程管理系统`
  }

  const requiresAuth = to.meta.requiresAuth !== false

  if (auth.token && !auth.initialized) {
    try {
      await auth.fetchMe()
    } catch {
      if (requiresAuth) {
        return next({ path: '/login', query: { redirect: to.fullPath } })
      }
    }
  }

  if (requiresAuth && !auth.isAuthenticated) {
    return next({ path: '/login', query: { redirect: to.fullPath } })
  }

  if ((to.path === '/login' || to.path === '/register') && auth.isAuthenticated && auth.role) {
    return next(getDefaultHomeByRole(auth.role))
  }

  if (to.meta.roles && to.meta.roles.length > 0 && auth.role) {
    if (!to.meta.roles.includes(auth.role)) {
      return next(getDefaultHomeByRole(auth.role))
    }
  }

  return next()
})

export default router
