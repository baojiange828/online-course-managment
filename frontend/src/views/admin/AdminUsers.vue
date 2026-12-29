<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">用户管理</h1>
        <p class="page-subtitle">维护管理员、任课教师与学生账号信息、专业班级归属及启停状态</p>
      </div>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon>
        新增用户
      </el-button>
    </div>

    <!-- Filter Bar -->
    <div class="surface-card filter-card">
      <div class="filter-row">
        <el-select v-model="query.role" placeholder="全部角色" clearable style="width: 140px" @change="handleSearch">
          <el-option label="管理员" value="admin" />
          <el-option label="任课教师" value="teacher" />
          <el-option label="学生" value="student" />
        </el-select>

        <el-input
          v-model.trim="query.major"
          placeholder="按专业筛选（如 计算机）"
          clearable
          style="width: 190px"
          @keyup.enter="handleSearch"
        />

        <el-input
          v-model.trim="query.class_name"
          placeholder="按班级筛选（如 计科2201）"
          clearable
          style="width: 190px"
          @keyup.enter="handleSearch"
        />

        <el-input
          v-model.trim="query.keyword"
          placeholder="搜索用户名 / 姓名 / 学工号"
          clearable
          prefix-icon="Search"
          style="width: 230px"
          @keyup.enter="handleSearch"
        />

        <el-button type="primary" @click="handleSearch">查询</el-button>
        <el-button @click="handleReset">重置</el-button>
      </div>
    </div>

    <!-- User Table -->
    <div class="surface-card">
      <el-table :data="users" v-loading="loading" stripe border style="width: 100%">
        <el-table-column prop="username" label="用户名" width="130" />
        <el-table-column prop="real_name" label="真实姓名" width="115">
          <template #default="{ row }">
            <span style="font-weight: 600">{{ row.real_name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="role" label="角色" width="105">
          <template #default="{ row }">
            <el-tag :type="getRoleTagType(row.role)" size="small" effect="light">
              {{ getRoleLabel(row.role) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="user_code" label="学号 / 工号" width="130" />
        <el-table-column prop="major" label="专业" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.major || '-' }}</template>
        </el-table-column>
        <el-table-column prop="class_name" label="班级" width="120">
          <template #default="{ row }">{{ row.class_name || '-' }}</template>
        </el-table-column>
        <el-table-column prop="email" label="联系方式" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.email || row.phone || '-' }}</template>
        </el-table-column>
        <el-table-column label="启用状态" width="100" align="center">
          <template #default="{ row }">
            <el-switch
              :model-value="row.is_active"
              :disabled="row.id === auth.user?.id"
              :loading="togglingId === row.id"
              @change="(val: string | number | boolean) => handleToggleActive(row, Boolean(val))"
            />
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="150">
          <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEditDialog(row)">编辑</el-button>
            <el-button
              link
              type="danger"
              :disabled="row.id === auth.user?.id"
              @click="handleDelete(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="fetchUsers"
          @size-change="handleSizeChange"
        />
      </div>
    </div>

    <!-- Create / Edit Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEditing ? '编辑用户信息' : '新增用户账号'"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-position="top">
        <div class="dialog-grid-2">
          <el-form-item label="登录用户名" prop="username">
            <el-input v-model.trim="form.username" :disabled="isEditing" placeholder="唯一登录名" />
          </el-form-item>
          <el-form-item label="角色" prop="role">
            <el-select v-model="form.role" style="width: 100%">
              <el-option label="管理员" value="admin" />
              <el-option label="任课教师" value="teacher" />
              <el-option label="学生" value="student" />
            </el-select>
          </el-form-item>
        </div>

        <div class="dialog-grid-2">
          <el-form-item label="真实姓名" prop="real_name">
            <el-input v-model.trim="form.real_name" placeholder="请输入姓名" />
          </el-form-item>
          <el-form-item :label="form.role === 'student' ? '学号' : '工号'" prop="user_code">
            <el-input v-model.trim="form.user_code" placeholder="请输入唯一学号或工号" />
          </el-form-item>
        </div>

        <div class="dialog-grid-2">
          <el-form-item label="专业" prop="major">
            <el-input v-model.trim="form.major" placeholder="学生建议必填，如 计算机科学与技术" />
          </el-form-item>
          <el-form-item label="班级" prop="class_name">
            <el-input v-model.trim="form.class_name" placeholder="学生建议必填，如 计科2201" />
          </el-form-item>
        </div>

        <div class="dialog-grid-2">
          <el-form-item label="电子邮箱" prop="email">
            <el-input v-model.trim="form.email" placeholder="选填" />
          </el-form-item>
          <el-form-item label="联系电话" prop="phone">
            <el-input v-model.trim="form.phone" placeholder="选填" />
          </el-form-item>
        </div>

        <div class="dialog-grid-2">
          <el-form-item :label="isEditing ? '重置密码（留空不修改）' : '初始密码'" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              show-password
              :placeholder="isEditing ? '如需重置请输入新密码' : '至少 6 位字符'"
            />
          </el-form-item>
          <el-form-item label="账号状态">
            <el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" />
          </el-form-item>
        </div>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { createUserApi, deleteUserApi, listUsersApi, updateUserApi } from '@/api/admin'
import { useAuthStore } from '@/stores/auth'
import type { UserInfo, UserRole } from '@/types'
import { formatDateTime, getRoleLabel, getRoleTagType } from '@/utils/format'

const auth = useAuthStore()

const loading = ref(false)
const users = ref<UserInfo[]>([])
const total = ref(0)
const togglingId = ref<number | null>(null)

const query = reactive<{
  role: UserRole | ''
  major: string
  class_name: string
  keyword: string
  page: number
  page_size: number
}>({
  role: '',
  major: '',
  class_name: '',
  keyword: '',
  page: 1,
  page_size: 20
})

async function fetchUsers() {
  loading.value = true
  try {
    const res = await listUsersApi(query)
    users.value = res.items || []
    total.value = res.total || 0
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  query.page = 1
  fetchUsers()
}

function handleReset() {
  query.role = ''
  query.major = ''
  query.class_name = ''
  query.keyword = ''
  query.page = 1
  fetchUsers()
}

function handleSizeChange() {
  query.page = 1
  fetchUsers()
}

// Create / Edit Dialog
const dialogVisible = ref(false)
const isEditing = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()

const form = reactive({
  username: '',
  role: 'student' as UserRole,
  real_name: '',
  user_code: '',
  major: '',
  class_name: '',
  email: '',
  phone: '',
  password: '',
  is_active: true
})

const formRules = computed<FormRules>(() => ({
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
  real_name: [{ required: true, message: '请输入真实姓名', trigger: 'blur' }],
  user_code: [{ required: true, message: '请输入学号或工号', trigger: 'blur' }],
  major:
    form.role === 'student'
      ? [{ required: true, message: '学生账号必须填写专业', trigger: 'blur' }]
      : [],
  class_name:
    form.role === 'student'
      ? [{ required: true, message: '学生账号必须填写班级', trigger: 'blur' }]
      : [],
  password: isEditing.value
    ? [
        {
          validator: (_rule, val, cb) => {
            if (val && String(val).length < 6) {
              cb(new Error('新密码至少 6 位'))
            } else {
              cb()
            }
          },
          trigger: 'blur'
        }
      ]
    : [
        { required: true, message: '请输入初始密码', trigger: 'blur' },
        { min: 6, message: '密码至少 6 位', trigger: 'blur' }
      ]
}))

function openCreateDialog() {
  isEditing.value = false
  editingId.value = null
  Object.assign(form, {
    username: '',
    role: 'student',
    real_name: '',
    user_code: '',
    major: '',
    class_name: '',
    email: '',
    phone: '',
    password: '',
    is_active: true
  })
  dialogVisible.value = true
  setTimeout(() => formRef.value?.clearValidate(), 0)
}

function openEditDialog(row: UserInfo) {
  isEditing.value = true
  editingId.value = row.id
  Object.assign(form, {
    username: row.username,
    role: row.role,
    real_name: row.real_name,
    user_code: row.user_code,
    major: row.major || '',
    class_name: row.class_name || '',
    email: row.email || '',
    phone: row.phone || '',
    password: '',
    is_active: row.is_active
  })
  dialogVisible.value = true
  setTimeout(() => formRef.value?.clearValidate(), 0)
}

async function submitForm() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    if (isEditing.value && editingId.value) {
      await updateUserApi(editingId.value, {
        real_name: form.real_name,
        role: form.role,
        user_code: form.user_code,
        major: form.major || null,
        class_name: form.class_name || null,
        email: form.email || null,
        phone: form.phone || null,
        is_active: form.is_active,
        ...(form.password ? { password: form.password } : {})
      })
      ElMessage.success('用户信息更新成功')
    } else {
      await createUserApi({
        username: form.username,
        password: form.password,
        real_name: form.real_name,
        role: form.role,
        user_code: form.user_code,
        major: form.major || null,
        class_name: form.class_name || null,
        email: form.email || null,
        phone: form.phone || null,
        is_active: form.is_active
      })
      ElMessage.success('新用户创建成功')
    }
    dialogVisible.value = false
    fetchUsers()
  } finally {
    submitting.value = false
  }
}

async function handleToggleActive(row: UserInfo, nextState: boolean) {
  togglingId.value = row.id
  try {
    await updateUserApi(row.id, { is_active: nextState })
    row.is_active = nextState
    ElMessage.success(`已${nextState ? '启用' : '停用'}账号 ${row.real_name}`)
  } finally {
    togglingId.value = null
  }
}

async function handleDelete(row: UserInfo) {
  try {
    await ElMessageBox.confirm(
      `确定删除用户「${row.real_name} (${row.username})」吗？该操作不可恢复。`,
      '删除确认',
      {
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    await deleteUserApi(row.id)
    ElMessage.success('用户已删除')
    fetchUsers()
  } catch {
    // cancelled or error handled
  }
}

onMounted(fetchUsers)
</script>

<style scoped>
.filter-card {
  padding: 16px 20px;
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.pagination-bar {
  margin-top: 18px;
  display: flex;
  justify-content: flex-end;
}

.dialog-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 16px;
}

@media (max-width: 640px) {
  .dialog-grid-2 {
    grid-template-columns: 1fr;
  }
}
</style>
