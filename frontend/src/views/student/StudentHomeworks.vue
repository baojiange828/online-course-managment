<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div>
        <h1 class="page-title">课程作业</h1>
        <p class="page-subtitle">查看本课程全部作业要求与截止倒计时，支持在线文本与白名单文档双模式提交</p>
      </div>
      <el-button plain @click="loadHomeworks">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
    </div>

    <div class="surface-card">
      <div v-if="homeworks.length" class="hw-list">
        <div
          v-for="hw in homeworks"
          :key="hw.id"
          class="hw-card"
          :class="{ 'is-urgent': !hw.my_submission && (hw.is_urgent || hw.is_overdue) }"
        >
          <div class="hw-main">
            <div class="hw-tags">
              <el-tag v-if="hw.chapter_title" size="small" effect="plain">{{ hw.chapter_title }}</el-tag>
              <el-tag v-if="hw.knowledge_point_name" size="small" type="info" effect="light">
                {{ hw.knowledge_point_name }}
              </el-tag>
              <el-tag v-if="hw.my_submission?.status === 'published'" size="small" type="success" effect="dark">
                已发布成绩 · {{ hw.my_submission.final_score }} / {{ hw.max_score }} 分
              </el-tag>
              <el-tag v-else-if="hw.my_submission" size="small" type="primary" effect="light">
                已提交（第 {{ hw.my_submission.submit_count }} 次）· 待评分
              </el-tag>
              <el-tag v-else-if="hw.is_overdue" size="small" type="danger" effect="dark">已逾期未交</el-tag>
              <el-tag v-else-if="hw.is_urgent" size="small" type="danger" effect="light">24h 临期预警</el-tag>
              <el-tag v-else size="small" type="warning" effect="light">待提交</el-tag>
            </div>

            <div class="hw-title">{{ hw.title }}</div>
            <p class="hw-desc">{{ hw.description }}</p>

            <div class="hw-meta">
              <span>满分：{{ hw.max_score }} 分</span>
              <span>截止时间：{{ formatDateTime(hw.deadline_at) }}</span>
              <span
                v-if="!hw.my_submission || hw.my_submission.status !== 'published'"
                class="countdown"
                :class="{ urgent: hw.is_urgent || hw.is_overdue }"
              >
                {{ formatRemainingTime(hw.remaining_seconds, hw.is_overdue) }}
              </span>
            </div>
          </div>

          <div class="hw-actions">
            <el-button
              :type="!hw.my_submission && (hw.is_urgent || hw.is_overdue) ? 'danger' : 'primary'"
              @click="router.push(`/student/courses/${courseId}/homeworks/${hw.id}`)"
            >
              {{ buttonLabel(hw) }}
            </el-button>
          </div>
        </div>
      </div>

      <el-empty v-else description="当前课程暂无已布置作业" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getCourseHomeworksApi } from '@/api/homework'
import type { HomeworkItem } from '@/types'
import { formatDateTime, formatRemainingTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const courseId = computed(() => Number(route.params.courseId))

const loading = ref(false)
const homeworks = ref<HomeworkItem[]>([])
let timer: number | null = null

function buttonLabel(hw: HomeworkItem) {
  if (hw.my_submission?.status === 'published') return '查看成绩与评语'
  if (hw.my_submission) return hw.is_overdue ? '查看已交作业' : '查看 / 重交作业'
  return hw.is_overdue ? '查看作业详情' : '去提交作业'
}

async function loadHomeworks() {
  if (!courseId.value) return
  loading.value = true
  try {
    const res = await getCourseHomeworksApi(courseId.value)
    homeworks.value = res.items || []
  } catch {
    // handled
  } finally {
    loading.value = false
  }
}

watch(courseId, loadHomeworks)

onMounted(() => {
  loadHomeworks()
  timer = window.setInterval(() => {
    homeworks.value.forEach((hw) => {
      if (!hw.is_overdue && hw.remaining_seconds > 0) {
        hw.remaining_seconds = Math.max(0, hw.remaining_seconds - 1)
        if (hw.remaining_seconds === 0) hw.is_overdue = true
        else if (hw.remaining_seconds <= 86400) hw.is_urgent = true
      }
    })
  }, 1000)
})

onBeforeUnmount(() => {
  if (timer !== null) window.clearInterval(timer)
})
</script>

<style scoped>
.hw-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hw-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  padding: 18px 20px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: #ffffff;
}

.hw-card.is-urgent {
  border-color: #fca5a5;
  background: #fff9f9;
  box-shadow: inset 3px 0 0 #dc2626;
}

.hw-main {
  flex: 1;
  min-width: 0;
}

.hw-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.hw-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.hw-desc {
  margin: 0 0 10px;
  font-size: 13.5px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.hw-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.countdown {
  font-weight: 700;
  color: var(--accent-blue);
}

.countdown.urgent {
  color: #dc2626;
}

.hw-actions {
  flex-shrink: 0;
}
</style>
