<template>
  <div class="page-container">
    <div class="surface-card placeholder-card">
      <div class="placeholder-top">
        <el-tag :type="increment === 'V2.0' ? 'primary' : 'success'" effect="dark" round>
          增量 {{ increment }} 规划能力
        </el-tag>
        <el-tag type="info" effect="plain" round>
          当前版本：V1.0 核心平台与课程推荐
        </el-tag>
      </div>

      <h2 class="placeholder-title">{{ featureName }}</h2>
      <p class="placeholder-summary">{{ summary }}</p>

      <div class="capabilities-box">
        <div class="capabilities-heading">核心工程规格与能力清单</div>
        <ul class="capabilities-list">
          <li v-for="(cap, idx) in capabilities" :key="idx">
            <el-icon class="cap-icon"><CircleCheck /></el-icon>
            <span>{{ cap }}</span>
          </li>
        </ul>
      </div>

      <div class="placeholder-actions">
        <el-button type="primary" @click="goToResources">
          <el-icon><FolderOpened /></el-icon>
          前往本课教学资源（V1.0 已上线）
        </el-button>

        <el-button
          v-for="link in relatedLinks"
          :key="link.suffix"
          plain
          @click="goSibling(link.suffix)"
        >
          {{ link.label }}
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const metaInfo = computed(() => route.meta.placeholder)
const increment = computed(() => metaInfo.value?.increment || 'V2.0')
const featureName = computed(() => metaInfo.value?.featureName || (route.meta.title as string) || '功能模块')
const summary = computed(
  () => metaInfo.value?.summary || '该功能模块已纳入系统三轮增量开发路线，路由与菜单架构已就绪。'
)
const capabilities = computed(() => metaInfo.value?.capabilities || [])
const relatedLinks = computed(() => metaInfo.value?.relatedLinks || [])

function goToResources() {
  const cid = route.params.courseId
  const prefix = auth.role === 'teacher' ? '/teacher' : '/student'
  if (cid) {
    router.push(`${prefix}/courses/${cid}/resources`)
  } else {
    router.push(`${prefix}/courses`)
  }
}

function goSibling(suffix: string) {
  const cid = route.params.courseId
  const prefix = auth.role === 'teacher' ? '/teacher' : '/student'
  if (cid) {
    router.push(`${prefix}/courses/${cid}/${suffix}`)
  }
}
</script>

<style scoped>
.placeholder-card {
  max-width: 820px;
  margin: 18px auto 0;
  padding: 32px 36px;
}

.placeholder-top {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}

.placeholder-title {
  margin: 0 0 10px;
  font-size: 22px;
  font-weight: 700;
  color: var(--navy-800);
}

.placeholder-summary {
  margin: 0 0 24px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-secondary);
}

.capabilities-box {
  background: var(--navy-50);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 18px 20px;
  margin-bottom: 24px;
}

.capabilities-heading {
  font-size: 14px;
  font-weight: 600;
  color: var(--navy-800);
  margin-bottom: 12px;
}

.capabilities-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.capabilities-list li {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--text-primary);
}

.cap-icon {
  color: var(--accent-teal);
  margin-top: 3px;
  flex-shrink: 0;
}

.placeholder-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
