<template>
  <div class="auth-page">
    <div class="auth-shell">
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
  min-height: 100vh;
  background: linear-gradient(135deg, #f0f4f9 0%, #e4ecf5 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.auth-shell {
  width: 100%;
  max-width: 960px;
  min-height: 540px;
  background: #ffffff;
  border-radius: 16px;
  overflow: hidden;
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  box-shadow: 0 20px 50px rgba(27, 54, 93, 0.14);
}

.auth-hero {
  background: linear-gradient(155deg, #1b365d 0%, #102440 100%);
  color: #ffffff;
  padding: 44px 40px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.hero-badge {
  display: inline-block;
  align-self: flex-start;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  padding: 5px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  color: #bfdbfe;
  margin-bottom: 18px;
}

.hero-title {
  margin: 0 0 14px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.hero-desc {
  margin: 0 0 30px;
  font-size: 14px;
  line-height: 1.75;
  color: rgba(255, 255, 255, 0.8);
}

.hero-features {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-feature-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 13.5px;
  line-height: 1.55;
  color: rgba(255, 255, 255, 0.9);
}

.hero-feature-item .el-icon {
  margin-top: 3px;
  color: #93c5fd;
  font-size: 16px;
  flex-shrink: 0;
}

.auth-card {
  padding: 42px 40px;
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
}

.quick-demo-box {
  margin-top: 24px;
  padding-top: 18px;
  border-top: 1px dashed var(--border-color);
}

.quick-demo-title {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 10px;
  text-align: center;
}

.quick-demo-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.demo-chip {
  border: 1px solid var(--border-color);
  background: var(--navy-50);
  border-radius: 8px;
  padding: 8px 6px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  transition: all 0.15s ease;
}

.demo-chip:hover {
  border-color: var(--navy-800);
  background: var(--navy-100);
}

.demo-chip-role {
  font-size: 12px;
  font-weight: 600;
  color: var(--navy-800);
}

.demo-chip-acc {
  font-size: 11px;
  color: var(--text-secondary);
}

.auth-footer {
  margin-top: 22px;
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
  }
  .hero-features {
    display: none;
  }
  .auth-card {
    padding: 30px 26px;
  }
}
</style>
