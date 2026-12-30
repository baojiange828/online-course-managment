<template>
  <div class="page-container" v-loading="loading">
    <!-- Sub-Navigation Tabs -->
    <div class="subnav-tabs">
      <router-link :to="`/student/courses/${courseId}/quizzes`" class="subnav-item">
        在线测验列表
      </router-link>
      <router-link :to="`/student/courses/${courseId}/grades`" class="subnav-item">
        个人课程成绩概况
      </router-link>
      <router-link :to="`/student/courses/${courseId}/quiz-wrong-questions`" class="subnav-item is-active">
        本课错题记录
      </router-link>
    </div>

    <div class="page-header">
      <div>
        <h1 class="page-title">本课错题记录与解析</h1>
        <p class="page-subtitle">独立归集本课程测验自动沉淀的错题，支持按知识点、题型与题目难度精准筛选复习</p>
      </div>
      <div style="display: flex; gap: 10px">
        <el-button
          type="primary"
          plain
          @click="router.push(`/student/courses/${courseId}/wrong-questions`)"
        >
          <el-icon><Aim /></el-icon>
          错题靶向练习与 AI 解析
        </el-button>
        <el-button plain @click="loadData">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <!-- Top Multi-dimensional Filter Bar -->
    <div class="surface-card filter-card">
      <div class="filter-row">
        <el-select
          v-model="filters.knowledge_point_id"
          placeholder="按知识点筛选"
          clearable
          style="width: 220px"
        >
          <el-option
            v-for="kp in kpOptions"
            :key="kp.id"
            :label="kp.name"
            :value="kp.id"
          />
        </el-select>

        <el-select
          v-model="filters.question_type"
          placeholder="按题型筛选"
          clearable
          style="width: 150px"
        >
          <el-option label="单选题" value="single_choice" />
          <el-option label="多选题" value="multi_choice" />
          <el-option label="判断题" value="true_false" />
          <el-option label="简答题" value="short_answer" />
        </el-select>

        <el-select
          v-model="filters.difficulty"
          placeholder="按题目难度筛选"
          clearable
          style="width: 150px"
        >
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>

        <el-button plain @click="resetFilters">重置筛选</el-button>

        <div class="filter-summary">
          匹配 <strong>{{ filteredWrongQuestions.length }}</strong> / {{ allWrongQuestions.length }} 道错题
        </div>
      </div>
    </div>

    <!-- Wrong Questions List -->
    <section class="surface-card">
      <div v-if="filteredWrongQuestions.length" class="wq-list">
        <div v-for="(wq, idx) in filteredWrongQuestions" :key="wq.id" class="wq-card">
          <div class="wq-top">
            <span class="wq-index">#{{ idx + 1 }}</span>
            <el-tag size="small" type="danger" effect="dark">错 {{ wq.wrong_count }} 次</el-tag>
            <el-tag size="small" type="primary" effect="light">{{ typeLabel(wq.question_type) }}</el-tag>
            <el-tag size="small" :type="diffTag(wq.difficulty)" effect="plain">
              难度：{{ diffLabel(wq.difficulty) }}
            </el-tag>
            <el-tag size="small" effect="plain">{{ wq.chapter_title }}</el-tag>
            <el-tag size="small" type="warning" effect="light">知识点：{{ wq.knowledge_point_name }}</el-tag>
          </div>

          <div class="wq-stem">{{ wq.stem }}</div>

          <div v-if="wq.options_json?.length && wq.question_type !== 'true_false'" class="wq-options">
            <div v-for="opt in wq.options_json" :key="opt.key" class="wq-opt-item">
              <strong>{{ opt.key }}.</strong> {{ opt.text }}
            </div>
          </div>

          <div class="wq-ans-box">
            <div class="ans-wrong">
              <strong>最近错答：</strong>{{ formatAnswer(wq.last_wrong_answer_json, wq.question_type) }}
            </div>
            <div class="ans-right">
              <strong>标准答案：</strong>{{ formatAnswer(wq.answer_json, wq.question_type) }}
            </div>
            <div v-if="wq.analysis" class="wq-analysis">
              <strong>题目解析：</strong>{{ wq.analysis }}
            </div>
          </div>
        </div>
      </div>

      <el-empty
        v-else
        :description="allWrongQuestions.length ? '当前筛选条件下暂无匹配错题，可点击「重置筛选」查看全部' : '太棒了！本课程暂无错题记录'"
        :image-size="88"
      />
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listCourseChaptersApi } from '@/api/course'
import { getMyCourseGradesApi } from '@/api/quiz'
import type {
  ChapterNode,
  DifficultyLevel,
  QuestionType,
  StudentCourseGradesData
} from '@/types'

const route = useRoute()
const router = useRouter()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const grades = ref<StudentCourseGradesData | null>(null)
const courseKps = ref<Array<{ id: number; name: string }>>([])

const filters = reactive({
  knowledge_point_id: undefined as number | undefined,
  question_type: '' as QuestionType | '',
  difficulty: '' as DifficultyLevel | ''
})

const allWrongQuestions = computed(() => grades.value?.wrong_questions || [])

const kpOptions = computed(() => {
  const map = new Map<number, string>()
  courseKps.value.forEach((k) => map.set(k.id, k.name))
  allWrongQuestions.value.forEach((w) => map.set(w.knowledge_point_id, w.knowledge_point_name))
  return Array.from(map.entries()).map(([id, name]) => ({ id, name }))
})

const filteredWrongQuestions = computed(() =>
  allWrongQuestions.value.filter((wq) => {
    if (filters.knowledge_point_id && wq.knowledge_point_id !== filters.knowledge_point_id) {
      return false
    }
    if (filters.question_type && wq.question_type !== filters.question_type) {
      return false
    }
    if (filters.difficulty && wq.difficulty !== filters.difficulty) {
      return false
    }
    return true
  })
)

function typeLabel(t: QuestionType) {
  return { single_choice: '单选题', multi_choice: '多选题', true_false: '判断题', short_answer: '简答题' }[t] || t
}

function diffLabel(d: DifficultyLevel) {
  return { easy: '简单', medium: '中等', hard: '困难' }[d] || d
}

function diffTag(d: DifficultyLevel): 'success' | 'warning' | 'danger' {
  if (d === 'easy') return 'success'
  if (d === 'hard') return 'danger'
  return 'warning'
}

function formatAnswer(val: unknown, t: QuestionType) {
  if (val === null || val === undefined || val === '') return '（未作答）'
  if (t === 'true_false') return val === true || val === 'true' ? '正确' : '错误'
  if (Array.isArray(val)) return val.join('、')
  return String(val)
}

function resetFilters() {
  filters.knowledge_point_id = undefined
  filters.question_type = ''
  filters.difficulty = ''
}

async function loadData() {
  if (!courseId.value) return
  loading.value = true
  try {
    const [gRes, chRes] = await Promise.all([
      getMyCourseGradesApi(courseId.value),
      listCourseChaptersApi(courseId.value).catch(() => [] as ChapterNode[])
    ])
    grades.value = gRes
    const kps: Array<{ id: number; name: string }> = []
    const walk = (nodes: ChapterNode[]) => {
      for (const n of nodes) {
        ;(n.knowledge_points || []).forEach((kp) => kps.push({ id: kp.id, name: kp.name }))
        if (n.children?.length) walk(n.children)
      }
    }
    walk(chRes || [])
    courseKps.value = kps
  } finally {
    loading.value = false
  }
}

watch(courseId, loadData)
onMounted(loadData)
</script>

<style scoped>
.subnav-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 18px;
  padding: 6px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  width: fit-content;
}

.subnav-item {
  padding: 7px 16px;
  border-radius: 7px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-secondary);
}

.subnav-item:hover {
  color: var(--navy-800);
  background: var(--navy-50);
}

.subnav-item.is-active {
  background: var(--navy-800);
  color: #ffffff;
}

.filter-card {
  margin-bottom: 16px;
  padding: 14px 18px;
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.filter-summary {
  margin-left: auto;
  font-size: 13px;
  color: var(--text-secondary);
}

.filter-summary strong {
  color: var(--navy-800);
}

.wq-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.wq-card {
  padding: 16px 18px;
  border: 1px solid #fecaca;
  border-left: 4px solid #dc2626;
  border-radius: 8px;
  background: #fffafa;
}

.wq-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}

.wq-index {
  font-size: 12.5px;
  font-weight: 800;
  color: var(--navy-800);
  margin-right: 2px;
}

.wq-stem {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.6;
  margin-bottom: 10px;
}

.wq-options {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 6px 14px;
  padding: 10px 12px;
  background: #ffffff;
  border: 1px solid var(--border-light);
  border-radius: 6px;
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.wq-ans-box {
  padding: 10px 14px;
  background: #ffffff;
  border-radius: 6px;
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 13.5px;
}

.ans-wrong {
  color: #b91c1c;
}

.ans-right {
  color: #15803d;
}

.wq-analysis {
  color: var(--navy-800);
  line-height: 1.6;
}
</style>
