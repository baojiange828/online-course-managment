<template>
  <div class="auth-page">
    <!-- Flowing Liquid Glass Aurora Light Ribbons Backdrop -->
    <div class="aurora-backdrop" aria-hidden="true">
      <div class="aurora-orb orb-1" />
      <div class="aurora-orb orb-2" />
      <div class="aurora-ribbon ribbon-1" />
      <div class="aurora-ribbon ribbon-2" />
    </div>

    <div
      class="auth-shell border-beam-dark fx-wake-in"
      v-spotlight="{ maxTilt: 1.8, dark: true, lift: 0 }"
    >
      <span class="beam-ring" aria-hidden="true" />
      <section class="auth-hero">
        <div class="hero-badge">智慧教学与在线学习平台</div>
        <h1 class="hero-title">在线课程管理系统</h1>
        <p class="hero-desc">
          一体化在线课程学习与教学管理平台，支持课程资源学习、作业测验、互动讨论与 AI 智能辅助。
        </p>

        <div class="hero-features">
          <div class="hero-feature-item">
            <el-icon><DataBoard /></el-icon>
            <span>课程资源在线学习，随时同步阅读与播放进度</span>
          </div>
          <div class="hero-feature-item">
            <el-icon><VideoPlay /></el-icon>
            <span>作业提交、在线测验与错题巩固一站式完成</span>
          </div>
          <div class="hero-feature-item">
            <el-icon><Compass /></el-icon>
            <span>个性课程推荐与 AI 导学助手，高效辅助学习</span>
          </div>
        </div>
      </section>

      <section class="auth-card">
        <div class="auth-card-header">
          <h2>统一身份登录</h2>
          <p>请使用 6 位纯数字学号（学生）或 8 位纯数字工号（教师/管理员）登录</p>
        </div>

        <el-alert
          v-if="loginError"
          :title="loginError"
          type="error"
          effect="dark"
          show-icon
          class="login-error-alert"
          @close="loginError = ''"
        />

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          size="large"
          @submit.prevent="handleLogin"
        >
          <el-form-item label="学号 / 工号" prop="user_code">
            <el-input
              v-model.trim="form.user_code"
              maxlength="8"
              placeholder="学生输入 6 位学号，教师/管理员输入 8 位工号"
              prefix-icon="User"
              clearable
            />
          </el-form-item>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              show-password
              placeholder="请输入密码"
              prefix-icon="Lock"
              @keyup.enter="handleLogin"
            />
          </el-form-item>

          <el-button
            type="primary"
            class="submit-btn"
            :loading="loading"
            @click="handleLogin"
          >
            立即登录
          </el-button>
        </el-form>

        <div class="auth-footer">
          <span>还没有账号？</span>
          <router-link to="/register">立即注册（学生 / 教师）</router-link>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { getDefaultHomeByRole, useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const loginError = ref('')

const form = reactive({
  user_code: '',
  password: ''
})

const rules: FormRules = {
  user_code: [
    { required: true, message: '请输入学号或工号', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        const v = String(value || '').trim()
        if (!/^\d{6}$|^\d{8}$/.test(v)) {
          callback(new Error('请输入 6 位纯数字学号（学生）或 8 位纯数字工号（教师/管理员）'))
        } else {
          callback()
        }
      },
      trigger: ['blur', 'change']
    }
  ],
  password: [{ required: true, message: '请输入登录密码', trigger: 'blur' }]
}

async function handleLogin() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loginError.value = ''
  loading.value = true
  try {
    const res = await auth.login({
      user_code: form.user_code,
      password: form.password
    })
    ElMessage.success(`欢迎回来，${res.user.real_name}`)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const defaultHome = getDefaultHomeByRole(res.user.role)
    if (redirect && redirect.startsWith(`/${res.user.role}`)) {
      router.replace(redirect)
    } else {
      router.replace(defaultHome)
    }
  } catch (err: unknown) {
    if (err instanceof Error && err.message) {
      loginError.value = err.message
    } else {
      loginError.value = '登录失败，请检查账号密码或登录状态'
    }
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100vh;
  background: radial-gradient(circle at 20% 20%, #142652 0%, #0a1329 48%, #060b18 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  overflow: hidden;
}

.aurora-backdrop {
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
  z-index: 0;
}

.aurora-orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(72px);
  opacity: 0.55;
}

.orb-1 {
  width: 520px;
  height: 520px;
  top: -140px;
  left: -80px;
  background: radial-gradient(circle, rgba(99, 102, 241, 0.52) 0%, transparent 70%);
}

.orb-2 {
  width: 560px;
  height: 560px;
  bottom: -180px;
  right: -100px;
  background: radial-gradient(circle, rgba(56, 189, 248, 0.42) 0%, transparent 70%);
}

/* Diagonal specular light ribbons crossing behind the Liquid Glass shell */
.aurora-ribbon {
  position: absolute;
  left: -20%;
  width: 150%;
  border-radius: 999px;
  animation: auroraDrift 14s ease-in-out infinite;
}

.ribbon-1 {
  top: 34%;
  height: 120px;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(129, 140, 248, 0.22) 22%,
    rgba(186, 230, 253, 0.62) 52%,
    rgba(99, 102, 241, 0.35) 78%,
    transparent 100%
  );
  box-shadow:
    0 0 36px rgba(147, 197, 253, 0.45),
    inset 0 2px 6px rgba(255, 255, 255, 0.72);
  filter: blur(1.5px);
}

.ribbon-2 {
  top: 58%;
  height: 70px;
  animation-delay: -5s;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(56, 189, 248, 0.18) 25%,
    rgba(224, 231, 255, 0.52) 55%,
    rgba(139, 92, 246, 0.3) 82%,
    transparent 100%
  );
  box-shadow:
    0 0 28px rgba(129, 140, 248, 0.4),
    inset 0 1px 4px rgba(255, 255, 255, 0.68);
  filter: blur(1px);
}

.auth-shell {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 960px;
  min-height: 540px;
  border-radius: 22px;
  overflow: hidden;
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  background: rgba(12, 22, 46, 0.42);
  backdrop-filter: blur(26px) saturate(180%);
  -webkit-backdrop-filter: blur(26px) saturate(180%);
  border: 1px solid rgba(255, 255, 255, 0.22);
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.42),
    inset 0 -1px 1px rgba(147, 197, 253, 0.14),
    0 28px 70px rgba(2, 6, 20, 0.58);
}

.auth-hero {
  position: relative;
  background: linear-gradient(
    165deg,
    rgba(10, 20, 44, 0.62) 0%,
    rgba(17, 34, 70, 0.34) 52%,
    rgba(12, 24, 52, 0.52) 100%
  );
  color: #ffffff;
  padding: 46px 40px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  border-right: 1px solid rgba(255, 255, 255, 0.14);
}

.hero-badge {
  display: inline-block;
  align-self: flex-start;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  padding: 5px 13px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.26);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35);
  color: #e0f2fe;
  margin-bottom: 18px;
}

.hero-title {
  margin: 0 0 14px;
  font-size: 31px;
  font-weight: 700;
  letter-spacing: 0.02em;
  text-shadow: 0 2px 14px rgba(4, 10, 28, 0.35);
}

.hero-desc {
  margin: 0 0 28px;
  font-size: 14px;
  line-height: 1.75;
  color: rgba(226, 232, 240, 0.88);
}

.hero-features {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.hero-feature-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.2);
  font-size: 13.5px;
  line-height: 1.5;
  color: rgba(248, 250, 252, 0.94);
  transition: background 0.2s ease, transform 0.2s ease;
}

.hero-feature-item:hover {
  background: rgba(255, 255, 255, 0.14);
  transform: translateX(3px);
}

.hero-feature-item .el-icon {
  color: #7dd3fc;
  font-size: 17px;
  flex-shrink: 0;
}

.auth-card {
  position: relative;
  z-index: 1;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(22px) saturate(160%);
  -webkit-backdrop-filter: blur(22px) saturate(160%);
  padding: 44px 40px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.auth-card-header h2 {
  margin: 0 0 6px;
  font-size: 22px;
  font-weight: 700;
  color: var(--navy-800);
}

.auth-card-header p {
  margin: 0 0 18px;
  font-size: 13px;
  color: var(--text-muted);
}

.login-error-alert {
  margin-bottom: 16px;
  border-radius: 8px;
}

.submit-btn {
  width: 100%;
  margin-top: 6px;
  height: 44px;
  font-size: 15px;
  font-weight: 600;
  border-radius: 10px;
  box-shadow: 0 8px 20px rgba(27, 54, 93, 0.26);
}

.auth-footer {
  margin-top: 24px;
  text-align: center;
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.auth-footer a {
  color: var(--navy-800);
  font-weight: 600;
}

@media (max-width: 820px) {
  .auth-shell {
    grid-template-columns: 1fr;
    max-width: 460px;
  }
  .auth-hero {
    padding: 28px 26px;
    border-right: none;
    border-bottom: 1px solid rgba(255, 255, 255, 0.14);
  }
  .hero-features {
    display: none;
  }
  .auth-card {
    padding: 30px 26px;
  }
}
</style>
