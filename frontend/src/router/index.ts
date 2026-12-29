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
    placeholder?: {
      increment: 'V2.0' | 'V3.0'
      featureName: string
      summary: string
      capabilities: string[]
      relatedLinks?: Array<{ label: string; suffix: string }>
    }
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
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '智能备课工作台',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'lesson-prep',
          placeholder: {
            increment: 'V3.0',
            featureName: 'AI 智能备课工作台',
            summary: '基于 DeepSeek 大模型流式生成课程教学大纲、周次教学进度与知识点树，支持审阅微调并一键导入落库。',
            capabilities: [
              '输入课程主题、教学目标、总学时与授课周数，SSE 流式生成可读 Markdown 大纲预览',
              '结束帧自动附带严格校验的结构化章节与知识点 JSON 载荷',
              '支持可视化审阅微调后选择“追加”或“覆盖”一键事务导入至当前课程'
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/homeworks',
        name: 'TeacherHomeworks',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '作业与智能评阅',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'homeworks',
          placeholder: {
            increment: 'V2.0',
            featureName: '课程作业布置与智能评阅',
            summary: '支持布置关联章节与知识点的课程作业、按班级打包导出学生附件 ZIP，并接入 V3.0 智能作业预评与教师复核发布闭环。',
            capabilities: [
              '布置作业并配置截止时间、参考答案、评分标准、满分及附件提交开关',
              '按班级一键流式打包下载学生提交的 DOCX / PDF / TXT / MD 作业压缩包',
              'V3.0 支持 PII 脱敏批量 AI 预评草稿生成与“AI 预评 → 教师复核 → 发布成绩”强制状态流转'
            ],
            relatedLinks: [{ label: '查看智能评阅复核工作台（示例）', suffix: 'homeworks/1/grading' }]
          }
        }
      },
      {
        path: 'courses/:courseId/homeworks/:homeworkId/grading',
        name: 'TeacherHomeworkGrading',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '作业智能评阅复核工作台',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'homeworks',
          placeholder: {
            increment: 'V3.0',
            featureName: '作业智能评阅复核工作台',
            summary: '左右双栏呈现学生提交清单、PII 脱敏摘要、DeepSeek 建议得分与分项扣分点，由教师复核微调后确认发布。',
            capabilities: [
              '按班级与批改状态筛选提交记录，支持批量触发 AI 预评与异常降级人工批改',
              '超 8000 字符作业自动执行头尾保留截断并显式标注提示',
              '教师修改得分与评语并确认发布后，经触发器自动同步成绩至学生端'
            ],
            relatedLinks: [{ label: '返回作业列表', suffix: 'homeworks' }]
          }
        }
      },
      {
        path: 'courses/:courseId/questions',
        name: 'TeacherQuestions',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '测验题库管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'quizzes',
          placeholder: {
            increment: 'V2.0',
            featureName: '课程知识点题库管理',
            summary: '按章节、知识点、题型与难度维护单选题、多选题、判断题与简答题，支撑在线组卷与学生错题靶向练习。',
            capabilities: [
              '支持四类题型结构化编辑（选项与标准答案 JSON 存储）与解析维护',
              '按课程章节、知识点与难度多维筛选检索题目',
              '直接供给在线测验组卷引擎与学生薄弱知识点巩固刷题模块'
            ],
            relatedLinks: [
              { label: '前往组卷与测验管理', suffix: 'quizzes' },
              { label: '查看课程成绩统计看板', suffix: 'grades' }
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/quizzes',
        name: 'TeacherQuizzes',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '题库与测验管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'quizzes',
          placeholder: {
            increment: 'V2.0',
            featureName: '组卷、在线测验与成绩统计',
            summary: '支持手动选题或按知识点/难度规则组卷发布限时测验、客观题自动判分与主观题人工评阅，并提供班级成绩可视化分析。',
            capabilities: [
              '配置测验开放时间窗口、答题限时与最大作答次数（默认 1 次）',
              '客观题即时自动判分并沉淀错题，简答题提供教师评阅抽屉并自动汇总总分',
              '联动题库管理与 ECharts 课程成绩统计看板（支持 CSV/XLSX 导出）'
            ],
            relatedLinks: [
              { label: '进入题库管理', suffix: 'questions' },
              { label: '查看课程成绩统计看板', suffix: 'grades' }
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/grades',
        name: 'TeacherCourseGrades',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '课程成绩统计看板',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'quizzes',
          placeholder: {
            increment: 'V2.0',
            featureName: '课程成绩统计与导出看板',
            summary: '按班级维度汇总作业（40%）与测验（60%）加权综合成绩，提供分数段分布、及格率、知识点得分率图表及表格导出。',
            capabilities: [
              '基于存储过程自动计算综合成绩，单项缺失时自动折算 100% 权重',
              'ECharts 分数段柱状图、及格率/优秀率指标卡与知识点掌握度分析',
              '一键导出按班级筛选的 CSV / XLSX 成绩报表'
            ],
            relatedLinks: [
              { label: '返回题库与测验', suffix: 'quizzes' },
              { label: '进入题库管理', suffix: 'questions' }
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/discussions',
        name: 'TeacherDiscussions',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '课程讨论管理',
          requiresAuth: true,
          roles: ['teacher'],
          inCourseContext: true,
          activeMenuKey: 'discussions',
          placeholder: {
            increment: 'V2.0',
            featureName: '课程主题讨论区管理',
            summary: '支持任课教师与已注册学生按课程开展主题交流与楼中楼嵌套回复，并提供教师置顶、编辑与删除管理能力。',
            capabilities: [
              '发布关联章节的讨论主题，支持多层级嵌套回帖互动',
              '数据库触发器自动维护主题回复计数与最后活跃时间',
              '教师专属管理权限：置顶精华帖、编辑修正或删除违规主题'
            ]
          }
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
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '课程作业',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'homeworks',
          placeholder: {
            increment: 'V2.0',
            featureName: '课程作业与双模式提交',
            summary: '查看本课程所有已布置作业与截止倒计时，支持在线文本/代码作答及 DOCX/PDF/TXT/MD 附件双模式提交与截止前重交覆盖。',
            capabilities: [
              '醒目展示作业截止时间、剩余倒计时及 24 小时临期预警状态',
              '支持在线富文本/代码编辑与白名单附件上传，截止时间前可重交覆盖',
              '教师复核发布后即时查看最终成绩、分项评分与评语反馈'
            ],
            relatedLinks: [{ label: '查看作业提交详情（示例）', suffix: 'homeworks/1' }]
          }
        }
      },
      {
        path: 'courses/:courseId/homeworks/:homeworkId',
        name: 'StudentHomeworkDetail',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '作业详情与提交',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'homeworks',
          placeholder: {
            increment: 'V2.0',
            featureName: '作业双模式提交与成绩查看',
            summary: '提供单次作业的题目要求、截止倒计时、在线作答与附件上传区，以及已发布成绩和教师评语展示。',
            capabilities: [
              '在线文本/代码作答 + 白名单文档附件上传（≤ 20MB）',
              '截止前支持重交并累计提交次数，逾期自动锁定提交按钮',
              '展示批改流转状态（已提交 / 评阅中 / 已发布）与教师最终评语'
            ],
            relatedLinks: [{ label: '返回课程作业列表', suffix: 'homeworks' }]
          }
        }
      },
      {
        path: 'courses/:courseId/quizzes',
        name: 'StudentQuizzes',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '在线测验与成绩',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes',
          placeholder: {
            increment: 'V2.0',
            featureName: '在线测验、答题卡与个人成绩',
            summary: '参加课程限时在线测验，提交后即时获取客观题判分与错题解析，并可查看本课作业/测验综合成绩概况。',
            capabilities: [
              '限时倒计时答题卡与最大作答次数校验',
              '交卷即刻自动判分客观题并将错题自动沉淀至错题本',
              '联动个人课程成绩概况页，直观查看作业、测验与综合得分'
            ],
            relatedLinks: [
              { label: '查看个人课程成绩概况', suffix: 'grades' },
              { label: '体验在线答题页（示例）', suffix: 'quizzes/1/attempt' }
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/quizzes/:quizId/attempt',
        name: 'StudentQuizAttempt',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '在线测验答题',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes',
          placeholder: {
            increment: 'V2.0',
            featureName: '限时在线测验答题卡',
            summary: '支持单选、多选、判断与简答四类题型在线作答、答题进度导航、限时倒计时与交卷自动判分。',
            capabilities: [
              '右侧实时答题卡标记已答/未答题号，支持快速跳转',
              '倒计时结束自动交卷，客观题即时展示得分与标准解析',
              '答错题目自动关联对应知识点同步至错题靶向练习模块'
            ],
            relatedLinks: [{ label: '返回测验列表', suffix: 'quizzes' }]
          }
        }
      },
      {
        path: 'courses/:courseId/grades',
        name: 'StudentCourseGrades',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '个人课程成绩概况',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'quizzes',
          placeholder: {
            increment: 'V2.0',
            featureName: '个人课程成绩概况',
            summary: '汇总本课程已发布作业均分、已判分测验成绩与加权综合成绩，清晰展示各知识点掌握度。',
            capabilities: [
              '展示作业（40%）与测验（60%）分项成绩及自动折算后的综合成绩',
              '按时间轴呈现历次作业评语与测验得分明细',
              '联动本课薄弱知识点，一键跳转至错题靶向练习'
            ],
            relatedLinks: [{ label: '返回在线测验列表', suffix: 'quizzes' }]
          }
        }
      },
      {
        path: 'courses/:courseId/ai-tutor',
        name: 'StudentAiTutor',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: 'AI导学与笔记',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'ai-tutor',
          placeholder: {
            increment: 'V3.0',
            featureName: '课程专属 AI 导学与结构化笔记',
            summary: '基于当前课程隔离的 ChromaDB 向量知识库与 DeepSeek 大模型，提供带资料出处的流式问答、课件重点总结与一键笔记归档。',
            capabilities: [
              '强制按当前 course_id 检索 Top-5 高相关切片，SSE 流式回答并附带课件页码/章节出处',
              '一键总结指定课件或章节的核心知识框架与重难点',
              '将问答与总结一键整理为结构化 Markdown 学习笔记，支持二次编辑、章节归档与 A4 打印导出'
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/wrong-questions',
        name: 'StudentWrongQuestions',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '错题靶向练习',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'wrong-questions',
          placeholder: {
            increment: 'V3.0',
            featureName: '错题诊断、章节补习与靶向刷题',
            summary: '打通“作业低分 + 测验错题”双源薄弱知识点诊断，精准推荐回看章节资源、同知识点巩固练习题与 AI 流式错因解析。',
            capabilities: [
              '汇总本课高频薄弱知识点排行，精准定位需回看的课程章节与教学资源',
              '基于薄弱知识点从课程题库抽取巩固题在线自测并更新掌握状态',
              '提供 DeepSeek 流式错因剖析与举一反三解题思路引导'
            ]
          }
        }
      },
      {
        path: 'courses/:courseId/discussions',
        name: 'StudentDiscussions',
        component: () => import('@/views/common/FeaturePlaceholder.vue'),
        meta: {
          title: '课程主题讨论',
          requiresAuth: true,
          roles: ['student'],
          inCourseContext: true,
          activeMenuKey: 'discussions',
          placeholder: {
            increment: 'V2.0',
            featureName: '课程主题讨论互动区',
            summary: '与任课教师及同班同学围绕课程章节与重难点发帖交流、参与楼中楼嵌套回复与精华讨论学习。',
            capabilities: [
              '按章节或置顶精华浏览课程历史讨论主题与活跃度',
              '发布学习疑问与心得，支持多级楼层嵌套回复互动',
              '教师回复与置顶主题高亮标识，便于快速定位权威解答'
            ]
          }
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
