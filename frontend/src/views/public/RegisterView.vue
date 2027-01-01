<template>
  <div class="register-page">
    <div class="aurora-backdrop" aria-hidden="true">
      <div class="aurora-orb orb-1" />
      <div class="aurora-orb orb-2" />
      <div class="aurora-ribbon ribbon-1" />
    </div>
    <div class="register-card border-beam-dark fx-wake-in">
      <span class="beam-ring" aria-hidden="true" />
      <div class="register-header">
        <div class="register-badge">师生自助注册</div>
        <h1>创建平台账号</h1>
        <p>
          请选择注册身份：学生使用 6 位纯数字学号并关联专业班级，教师使用 8 位纯数字工号；用户名允许重复，登录后以学号/工号作为唯一身份凭证。
        </p>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        size="default"
        status-icon
      >
        <div class="form-grid-2">
          <el-form-item label="注册身份" prop="role">
            <el-select
              v-model="form.role"
              placeholder="请选择注册身份"
              style="width: 100%"
              @change="handleRoleChange"
            >
              <el-option label="学生（6 位数字学号）" value="student" />
              <el-option label="任课教师（8 位数字工号）" value="teacher" />
            </el-select>
          </el-form-item>

          <el-form-item
            :label="form.role === 'student' ? '学号（6 位纯数字，唯一登录凭证）' : '工号（8 位纯数字，唯一登录凭证）'"
            prop="user_code"
          >
            <el-input
              v-model.trim="form.user_code"
              :maxlength="form.role === 'student' ? 6 : 8"
              :placeholder="form.role === 'student' ? '请输入 6 位纯数字学号，如 220109' : '请输入 8 位纯数字工号，如 20260009'"
              clearable
            />
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item label="用户名（可重复，用于界面显示）" prop="username">
            <el-input
              v-model.trim="form.username"
              maxlength="20"
              placeholder="2 至 20 位中英文、数字或下划线"
              clearable
            />
          </el-form-item>

          <el-form-item label="真实姓名" prop="real_name">
            <el-input
              v-model.trim="form.real_name"
              maxlength="20"
              placeholder="请输入真实姓名"
              clearable
            />
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item
            :label="form.role === 'student' ? '所属专业（大类 → 专业类 → 专业）' : '所属专业方向（选填）'"
            prop="major_path"
          >
            <el-cascader
              v-model="form.major_path"
              :options="cascaderOptions"
              :props="{ expandTrigger: 'hover', emitPath: true }"
              filterable
              :clearable="form.role === 'teacher'"
              :loading="dictLoading"
              placeholder="请依次选择学科大类 / 专业类 / 具体专业"
              style="width: 100%"
              @change="handleMajorChange"
            />
          </el-form-item>

          <el-form-item v-if="form.role === 'student'" label="所属班级" prop="class_id">
            <el-select
              v-model="form.class_id"
              :disabled="!selectedMajorId"
              filterable
              :placeholder="selectedMajorId ? '请选择所属行政班级' : '请先在左侧选择专业'"
              style="width: 100%"
            >
              <el-option
                v-for="cls in availableClasses"
                :key="cls.id"
                :label="`${cls.name}（${cls.grade_year}级）`"
                :value="cls.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item v-else label="职称（选填）" prop="title">
            <el-select
              v-model="form.title"
              clearable
              placeholder="请选择职称"
              style="width: 100%"
            >
              <el-option label="教授" value="教授" />
              <el-option label="副教授" value="副教授" />
              <el-option label="讲师" value="讲师" />
              <el-option label="助教" value="助教" />
            </el-select>
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item v-if="form.role === 'teacher'" label="所属院系（选填）" prop="department">
            <el-input
              v-model.trim="form.department"
              maxlength="100"
              placeholder="如 计算机科学与技术学院"
              clearable
            />
          </el-form-item>

          <el-form-item label="电子邮箱（选填）" prop="email">
            <el-input
              v-model.trim="form.email"
              placeholder="example@university.edu.cn"
              clearable
            />
          </el-form-item>

          <el-form-item v-if="form.role === 'student'" label="联系电话（选填）" prop="phone">
            <el-input
              v-model.trim="form.phone"
              maxlength="20"
              placeholder="选填，便于接收教学通知"
              clearable
            />
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item label="登录密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              show-password
              placeholder="至少 6 位，建议含字母与数字"
            />
          </el-form-item>
          <el-form-item label="确认密码" prop="confirm_password">
            <el-input
              v-model="form.confirm_password"
              type="password"
              show-password
              placeholder="请再次输入密码"
            />
          </el-form-item>
        </div>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          @click="handleRegister"
        >
          完成注册
        </el-button>
      </el-form>

      <div class="register-footer">
        <span>已有账号？</span>
        <router-link to="/login">返回统一登录</router-link>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { getMajorsTreeApi } from '@/api/dict'
import { useAuthStore } from '@/stores/auth'
import type { ClassBrief, MajorWithClasses } from '@/types'

const router = useRouter()
const auth = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const dictLoading = ref(false)

interface CascaderNode {
  value: string | number
  label: string
  children?: CascaderNode[]
}

const cascaderOptions = ref<CascaderNode[]>([])
const majorsMap = ref<Map<number, MajorWithClasses>>(new Map())

const form = reactive({
  role: 'student' as 'student' | 'teacher',
  user_code: '',
  username: '',
  real_name: '',
  major_path: [] as Array<string | number>,
  class_id: undefined as number | undefined,
  title: '',
  department: '',
  email: '',
  phone: '',
  password: '',
  confirm_password: ''
})

const selectedMajorId = computed<number | undefined>(() => {
  if (!Array.isArray(form.major_path) || form.major_path.length === 0) return undefined
  const last = form.major_path[form.major_path.length - 1]
  return typeof last === 'number' ? last : undefined
})

const availableClasses = computed<ClassBrief[]>(() => {
  if (!selectedMajorId.value) return []
  return majorsMap.value.get(selectedMajorId.value)?.classes || []
})

const USERNAME_RE = /^[\u4e00-\u9fa5A-Za-z0-9_]{2,20}$/

const rules = computed<FormRules>(() => ({
  role: [{ required: true, message: '请选择注册身份', trigger: 'change' }],
  user_code: [
    {
      required: true,
      message: form.role === 'student' ? '请输入 6 位纯数字学号' : '请输入 8 位纯数字工号',
      trigger: ['blur', 'change']
    },
    {
      validator: (_rule, value, callback) => {
        const v = String(value || '').trim()
        if (form.role === 'student') {
          if (!/^\d{6}$/.test(v)) {
            callback(new Error('学号必须为 6 位纯数字（不含字母，例如 220109）'))
            return
          }
        } else if (!/^\d{8}$/.test(v)) {
          callback(new Error('工号必须为 8 位纯数字（不含字母，例如 20260009）'))
          return
        }
        callback()
      },
      trigger: ['blur', 'change']
    }
  ],
  username: [
    { required: true, message: '请输入用户名', trigger: ['blur', 'change'] },
    {
      validator: (_rule, value, callback) => {
        const v = String(value || '').trim()
        if (!USERNAME_RE.test(v)) {
          callback(new Error('用户名仅支持中英文、数字和下划线，长度需为 2 至 20 个字符'))
        } else {
          callback()
        }
      },
      trigger: ['blur', 'change']
    }
  ],
  real_name: [{ required: true, message: '请输入真实姓名', trigger: 'blur' }],
  major_path:
    form.role === 'student'
      ? [
          {
            required: true,
            validator: (_rule, _value, callback) => {
              if (!selectedMajorId.value) {
                callback(new Error('请按学科大类 → 专业类 → 具体专业完成选择'))
              } else {
                callback()
              }
            },
            trigger: 'change'
          }
        ]
      : [],
  class_id:
    form.role === 'student'
      ? [{ required: true, message: '请选择所属行政班级', trigger: 'change' }]
      : [],
  email: [{ type: 'email', message: '请输入有效的电子邮箱格式', trigger: 'blur' }],
  password: [
    { required: true, message: '请设置登录密码', trigger: 'blur' },
    { min: 6, message: '密码长度至少 6 位', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== form.password) {
          callback(new Error('两次输入的密码不一致'))
        } else {
          callback()
        }
      },
      trigger: ['blur', 'change']
    }
  ]
}))

async function loadMajorsTree() {
  dictLoading.value = true
  try {
    const res = await getMajorsTreeApi()
    const map = new Map<number, MajorWithClasses>()
    ;(res.majors || []).forEach((m) => map.set(m.id, m))
    majorsMap.value = map

    cascaderOptions.value = (res.tree || []).map((disc) => ({
      value: disc.value,
      label: disc.label,
      children: (disc.children || []).map((cat) => ({
        value: cat.value,
        label: cat.label,
        children: (cat.children || []).map((maj) => ({
          value: maj.id,
          label: maj.name
        }))
      }))
    }))
  } catch {
    // Error handled by request interceptor
  } finally {
    dictLoading.value = false
  }
}

function handleRoleChange() {
  form.class_id = undefined
  if (form.role === 'student') {
    form.title = ''
    form.department = ''
  }
  formRef.value?.clearValidate(['user_code', 'major_path', 'class_id'])
}

function handleMajorChange() {
  form.class_id = undefined
  formRef.value?.clearValidate(['major_path', 'class_id'])
}

async function handleRegister() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await auth.register({
      role: form.role,
      user_code: form.user_code,
      username: form.username,
      real_name: form.real_name,
      major_id: selectedMajorId.value,
      class_id: form.role === 'student' ? form.class_id : undefined,
      title: form.role === 'teacher' && form.title ? form.title : undefined,
      department: form.role === 'teacher' && form.department ? form.department : undefined,
      email: form.email || undefined,
      phone: form.phone || undefined,
      password: form.password
    })
    ElMessage.success(
      `注册成功！请使用${form.role === 'student' ? '学号' : '工号'} ${form.user_code} 登录`
    )
    router.push('/login')
  } finally {
    loading.value = false
  }
}

onMounted(loadMajorsTree)
</script>

<style scoped>
.register-page {
  position: relative;
  min-height: 100vh;
  background: radial-gradient(circle at 20% 20%, #142652 0%, #0a1329 48%, #060b18 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px 18px;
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
  filter: blur(76px);
  opacity: 0.5;
}

.orb-1 {
  width: 500px;
  height: 500px;
  top: -140px;
  left: -80px;
  background: radial-gradient(circle, rgba(99, 102, 241, 0.5) 0%, transparent 70%);
}

.orb-2 {
  width: 520px;
  height: 520px;
  bottom: -160px;
  right: -90px;
  background: radial-gradient(circle, rgba(56, 189, 248, 0.4) 0%, transparent 70%);
}

.aurora-ribbon {
  position: absolute;
  left: -20%;
  top: 42%;
  width: 150%;
  height: 110px;
  border-radius: 999px;
  animation: auroraDrift 15s ease-in-out infinite;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(129, 140, 248, 0.22) 22%,
    rgba(186, 230, 253, 0.55) 52%,
    rgba(99, 102, 241, 0.3) 80%,
    transparent 100%
  );
  box-shadow: 0 0 34px rgba(147, 197, 253, 0.42);
  filter: blur(1.5px);
}

.register-card {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 720px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(24px) saturate(165%);
  -webkit-backdrop-filter: blur(24px) saturate(165%);
  border: 1px solid rgba(255, 255, 255, 0.32);
  border-radius: 20px;
  padding: 36px 40px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.72),
    0 26px 64px rgba(2, 6, 20, 0.5);
}

.register-header {
  margin-bottom: 24px;
}

.register-badge {
  display: inline-block;
  font-size: 12px;
  font-weight: 600;
  color: var(--navy-800);
  background: var(--navy-100);
  padding: 4px 12px;
  border-radius: 999px;
  margin-bottom: 10px;
}

.register-header h1 {
  margin: 0 0 6px;
  font-size: 24px;
  font-weight: 700;
  color: var(--navy-800);
}

.register-header p {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-muted);
}

.form-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 18px;
}

.submit-btn {
  width: 100%;
  margin-top: 8px;
  font-weight: 600;
}

.register-footer {
  margin-top: 20px;
  text-align: center;
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  justify-content: center;
  gap: 6px;
}

.register-footer a {
  color: var(--navy-800);
  font-weight: 600;
}

@media (max-width: 640px) {
  .register-card {
    padding: 26px 20px;
  }
  .form-grid-2 {
    grid-template-columns: 1fr;
  }
}
</style>
