<template>
  <div class="register-page">
    <div class="register-card">
      <div class="register-header">
        <div class="register-badge">学生自助注册</div>
        <h1>创建学生账号</h1>
        <p>请准确填写学号、专业与班级信息，用于课程推荐与教务分班授权</p>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        size="default"
      >
        <div class="form-grid-2">
          <el-form-item label="登录用户名" prop="username">
            <el-input v-model.trim="form.username" placeholder="英文/数字组合，如 stu202601" />
          </el-form-item>
          <el-form-item label="学号" prop="user_code">
            <el-input v-model.trim="form.user_code" placeholder="如 2022010101" />
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item label="真实姓名" prop="real_name">
            <el-input v-model.trim="form.real_name" placeholder="请输入真实姓名" />
          </el-form-item>
          <el-form-item label="专业" prop="major">
            <el-select
              v-model="form.major"
              filterable
              allow-create
              default-first-option
              placeholder="选择或输入专业名称"
              style="width: 100%"
            >
              <el-option v-for="m in presetMajors" :key="m" :label="m" :value="m" />
            </el-select>
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item label="班级" prop="class_name">
            <el-input v-model.trim="form.class_name" placeholder="如 计科2201" />
          </el-form-item>
          <el-form-item label="电子邮箱（选填）" prop="email">
            <el-input v-model.trim="form.email" placeholder="example@university.edu.cn" />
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
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)

const presetMajors = [
  '计算机科学与技术',
  '软件工程',
  '数据科学与大数据技术',
  '人工智能',
  '网络工程',
  '信息安全'
]

const form = reactive({
  username: '',
  user_code: '',
  real_name: '',
  major: '',
  class_name: '',
  email: '',
  password: '',
  confirm_password: ''
})

const rules: FormRules = {
  username: [
    { required: true, message: '请输入登录用户名', trigger: 'blur' },
    { min: 3, max: 32, message: '用户名长度应为 3-32 个字符', trigger: 'blur' }
  ],
  user_code: [{ required: true, message: '请输入学号', trigger: 'blur' }],
  real_name: [{ required: true, message: '请输入真实姓名', trigger: 'blur' }],
  major: [{ required: true, message: '请选择或输入所属专业', trigger: 'change' }],
  class_name: [{ required: true, message: '请输入所属班级', trigger: 'blur' }],
  email: [{ type: 'email', message: '请输入有效的邮箱格式', trigger: 'blur' }],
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
      trigger: 'blur'
    }
  ]
}

async function handleRegister() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await auth.register({
      username: form.username,
      user_code: form.user_code,
      real_name: form.real_name,
      major: form.major,
      class_name: form.class_name,
      email: form.email || undefined,
      password: form.password
    })
    ElMessage.success('注册成功！请使用新账号登录')
    router.push('/login')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.register-page {
  min-height: 100vh;
  background: linear-gradient(135deg, #f0f4f9 0%, #e4ecf5 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px 18px;
}

.register-card {
  width: 100%;
  max-width: 660px;
  background: #ffffff;
  border-radius: 16px;
  padding: 36px 40px;
  box-shadow: 0 20px 50px rgba(27, 54, 93, 0.12);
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
