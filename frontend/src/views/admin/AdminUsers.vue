<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">用户管理</h1>
        <p class="page-subtitle">维护管理员、任课教师与学生账号信息、专业班级关联及启停状态</p>
      </div>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon>
        新增用户
      </el-button>
    </div>

    <!-- Filter Bar -->
    <div class="surface-card filter-card">
      <div class="filter-row">
        <el-select v-model="query.role" placeholder="全部角色" clearable style="width: 130px" @change="handleSearch">
          <el-option label="管理员" value="admin" />
          <el-option label="任课教师" value="teacher" />
          <el-option label="学生" value="student" />
        </el-select>

        <el-cascader
          v-model="filterMajorPath"
          :options="cascaderOptions"
          :props="{ expandTrigger: 'hover', emitPath: true }"
          filterable
          clearable
          placeholder="按专业筛选（大类/专业）"
          style="width: 240px"
          @change="handleFilterMajorChange"
        />

        <el-select
          v-model="query.class_id"
          filterable
          clearable
          placeholder="按班级筛选"
          style="width: 165px"
          @change="handleSearch"
        >
          <el-option
            v-for="cls in filterClasses"
            :key="cls.id"
            :label="cls.name"
            :value="cls.id"
          />
        </el-select>

        <el-input
          v-model.trim="query.keyword"
          placeholder="搜索学工号 / 用户名 / 姓名"
          clearable
          prefix-icon="Search"
          style="width: 220px"
          @keyup.enter="handleSearch"
        />

        <el-button type="primary" @click="handleSearch">查询</el-button>
        <el-button @click="handleReset">重置</el-button>
      </div>
    </div>

    <!-- User Table -->
    <div class="surface-card">
      <el-alert
        v-if="loadError"
        :title="loadError"
        type="error"
        show-icon
        :closable="false"
        style="margin-bottom: 14px"
      >
        <template #default>
          <el-button link type="primary" @click="fetchUsers">重新加载</el-button>
        </template>
      </el-alert>

      <el-table :data="users" v-loading="loading" stripe border style="width: 100%">
        <el-table-column prop="user_code" label="学号 / 工号" width="120" />
        <el-table-column prop="username" label="用户名" width="120" show-overflow-tooltip />
        <el-table-column prop="real_name" label="真实姓名" width="110">
          <template #default="{ row }">
            <span style="font-weight: 600">{{ row.real_name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="role" label="角色" width="95">
          <template #default="{ row }">
            <el-tag :type="getRoleTagType(row.role)" size="small" effect="light">
              {{ getRoleLabel(row.role) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="major" label="专业" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.major || '-' }}</template>
        </el-table-column>
        <el-table-column label="班级 / 职称" width="125" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.role === 'student' ? row.class_name || '-' : row.title || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="email" label="联系方式" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.email || row.phone || '-' }}</template>
        </el-table-column>
        <el-table-column label="启用状态" width="95" align="center">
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
        <el-table-column label="操作" width="130" fixed="right">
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
      width="620px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-position="top" status-icon>
        <div class="dialog-grid-2">
          <el-form-item label="角色" prop="role">
            <el-select
              v-model="form.role"
              :disabled="isEditing"
              style="width: 100%"
              @change="handleFormRoleChange"
            >
              <el-option label="管理员（8 位工号）" value="admin" />
              <el-option label="任课教师（8 位工号）" value="teacher" />
              <el-option label="学生（6 位学号）" value="student" />
            </el-select>
          </el-form-item>

          <el-form-item
            :label="form.role === 'student' ? '学号（6 位纯数字）' : '工号（8 位纯数字）'"
            prop="user_code"
          >
            <el-input
              v-model.trim="form.user_code"
              :maxlength="form.role === 'student' ? 6 : 8"
              :placeholder="form.role === 'student' ? '如 220109' : '如 20260009'"
            />
          </el-form-item>
        </div>

        <div class="dialog-grid-2">
          <el-form-item label="用户名（允许重复）" prop="username">
            <el-input
              v-model.trim="form.username"
              maxlength="20"
              placeholder="2 至 20 位中英文、数字或下划线"
            />
          </el-form-item>
          <el-form-item label="真实姓名" prop="real_name">
            <el-input v-model.trim="form.real_name" placeholder="请输入真实姓名" />
          </el-form-item>
        </div>

        <div v-if="form.role !== 'admin'" class="dialog-grid-2">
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
              placeholder="依次选择大类 / 专业类 / 专业"
              style="width: 100%"
              @change="handleFormMajorChange"
            />
          </el-form-item>

          <el-form-item v-if="form.role === 'student'" label="所属班级" prop="class_id">
            <el-select
              v-model="form.class_id"
              :disabled="!formMajorId"
              filterable
              :placeholder="formMajorId ? '请选择班级' : '请先选择专业'"
              style="width: 100%"
            >
              <el-option
                v-for="cls in formAvailableClasses"
                :key="cls.id"
                :label="`${cls.name}（${cls.grade_year}级）`"
                :value="cls.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item v-else label="职称（选填）" prop="title">
            <el-select v-model="form.title" clearable placeholder="请选择职称" style="width: 100%">
              <el-option label="教授" value="教授" />
              <el-option label="副教授" value="副教授" />
              <el-option label="讲师" value="讲师" />
              <el-option label="助教" value="助教" />
            </el-select>
          </el-form-item>
        </div>

        <div v-if="form.role === 'teacher'" class="dialog-grid-2">
          <el-form-item label="所属院系（选填）" prop="department">
            <el-input v-model.trim="form.department" placeholder="如 计算机科学与技术学院" />
          </el-form-item>
          <el-form-item label="联系电话" prop="phone">
            <el-input v-model.trim="form.phone" placeholder="选填" />
          </el-form-item>
        </div>

        <div class="dialog-grid-2">
          <el-form-item label="电子邮箱" prop="email">
            <el-input v-model.trim="form.email" placeholder="选填" />
          </el-form-item>
          <el-form-item v-if="form.role !== 'teacher'" label="联系电话" prop="phone">
            <el-input v-model.trim="form.phone" placeholder="选填" />
          </el-form-item>
          <el-form-item v-else label="账号状态">
            <el-switch v-model="form.is_active" active-text="启用" inactive-text="停用" />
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
          <el-form-item v-if="form.role !== 'teacher'" label="账号状态">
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
import { getMajorsTreeApi } from '@/api/dict'
import { useAuthStore } from '@/stores/auth'
import type { ClassBrief, ClassDetailItem, MajorWithClasses, UserInfo, UserRole } from '@/types'
import { formatDateTime, getRoleLabel, getRoleTagType } from '@/utils/format'

const auth = useAuthStore()

const loading = ref(false)
const loadError = ref('')
const users = ref<UserInfo[]>([])
const total = ref(0)
const togglingId = ref<number | null>(null)

interface CascaderNode {
  value: string | number
  label: string
  children?: CascaderNode[]
}
const cascaderOptions = ref<CascaderNode[]>([])
const majorsMap = ref<Map<number, MajorWithClasses>>(new Map())
const allClasses = ref<ClassDetailItem[]>([])

const filterMajorPath = ref<Array<string | number>>([])
const filterMajorId = computed<number | null>(() => {
  if (!Array.isArray(filterMajorPath.value) || filterMajorPath.value.length === 0) return null
  const last = filterMajorPath.value[filterMajorPath.value.length - 1]
  return typeof last === 'number' ? last : null
})

const filterClasses = computed(() => {
  if (!filterMajorId.value) return allClasses.value
  return allClasses.value.filter((c) => c.major_id === filterMajorId.value)
})

const query = reactive<{
  role: UserRole | ''
  major_id: number | null
  class_id: number | null
  keyword: string
  page: number
  page_size: number
}>({
  role: '',
  major_id: null,
  class_id: null,
  keyword: '',
  page: 1,
  page_size: 20
})

async function loadDict() {
  try {
    const res = await getMajorsTreeApi()
    const map = new Map<number, MajorWithClasses>()
    ;(res.majors || []).forEach((m) => map.set(m.id, m))
    majorsMap.value = map
    allClasses.value = res.classes || []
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
    // Error handled by interceptor
  }
}

function getMajorPathById(majorId?: number | null): Array<string | number> {
  if (!majorId) return []
  const m = majorsMap.value.get(majorId)
  if (!m) return []
  return [m.discipline, m.major_category, m.id]
}

async function fetchUsers() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await listUsersApi({
      role: query.role,
      major_id: query.major_id,
      class_id: query.class_id,
      keyword: query.keyword,
      page: query.page,
      page_size: query.page_size
    })
    users.value = res.items || []
    total.value = res.total || 0
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '加载用户列表失败，请重试'
  } finally {
    loading.value = false
  }
}

function handleFilterMajorChange() {
  query.major_id = filterMajorId.value
  query.class_id = null
  handleSearch()
}

function handleSearch() {
  query.page = 1
  fetchUsers()
}

function handleReset() {
  query.role = ''
  query.major_id = null
  query.class_id = null
  query.keyword = ''
  filterMajorPath.value = []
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
  user_code: '',
  username: '',
  role: 'student' as UserRole,
  real_name: '',
  major_path: [] as Array<string | number>,
  class_id: undefined as number | undefined,
  title: '',
  department: '',
  email: '',
  phone: '',
  password: '',
  is_active: true
})

const formMajorId = computed<number | undefined>(() => {
  if (!Array.isArray(form.major_path) || form.major_path.length === 0) return undefined
  const last = form.major_path[form.major_path.length - 1]
  return typeof last === 'number' ? last : undefined
})

const formAvailableClasses = computed<ClassBrief[]>(() => {
  if (!formMajorId.value) return []
  return majorsMap.value.get(formMajorId.value)?.classes || []
})

const USERNAME_RE = /^[\u4e00-\u9fa5A-Za-z0-9_]{2,20}$/

const formRules = computed<FormRules>(() => ({
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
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
            callback(new Error('学生学号必须为 6 位纯数字（不含字母）'))
            return
          }
        } else if (!/^\d{8}$/.test(v)) {
          callback(new Error('教师/管理员工号必须为 8 位纯数字（不含字母）'))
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
        if (!USERNAME_RE.test(String(value || '').trim())) {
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
            validator: (_rule, _val, cb) => {
              if (!formMajorId.value) cb(new Error('请选择学生所属专业'))
              else cb()
            },
            trigger: 'change'
          }
        ]
      : [],
  class_id:
    form.role === 'student'
      ? [{ required: true, message: '请选择学生所属班级', trigger: 'change' }]
      : [],
  email: [{ type: 'email', message: '请输入有效的电子邮箱格式', trigger: 'blur' }],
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

function handleFormRoleChange() {
  form.class_id = undefined
  if (form.role === 'admin') {
    form.major_path = []
    form.title = ''
    form.department = ''
  }
  formRef.value?.clearValidate(['user_code', 'major_path', 'class_id'])
}

function handleFormMajorChange() {
  form.class_id = undefined
  formRef.value?.clearValidate(['major_path', 'class_id'])
}

function openCreateDialog() {
  isEditing.value = false
  editingId.value = null
  Object.assign(form, {
    user_code: '',
    username: '',
    role: 'student',
    real_name: '',
    major_path: [],
    class_id: undefined,
    title: '',
    department: '',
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
    user_code: row.user_code,
    username: row.username,
    role: row.role,
    real_name: row.real_name,
    major_path: getMajorPathById(row.major_id),
    class_id: row.class_id ?? undefined,
    title: row.title || '',
    department: row.department || '',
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
        username: form.username,
        real_name: form.real_name,
        role: form.role,
        user_code: form.user_code,
        major_id: form.role === 'admin' ? null : formMajorId.value ?? null,
        class_id: form.role === 'student' ? form.class_id ?? null : null,
        title: form.role === 'teacher' ? form.title || null : null,
        department: form.role === 'teacher' ? form.department || null : null,
        email: form.email || null,
        phone: form.phone || null,
        is_active: form.is_active,
        ...(form.password ? { password: form.password } : {})
      })
      ElMessage.success('用户信息更新成功')
    } else {
      await createUserApi({
        user_code: form.user_code,
        username: form.username,
        password: form.password,
        real_name: form.real_name,
        role: form.role,
        major_id: form.role === 'admin' ? null : formMajorId.value ?? null,
        class_id: form.role === 'student' ? form.class_id ?? null : null,
        title: form.role === 'teacher' ? form.title || null : null,
        department: form.role === 'teacher' ? form.department || null : null,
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
      `确定删除用户「${row.real_name} (${row.user_code})」吗？该操作不可恢复。`,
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

onMounted(async () => {
  await loadDict()
  await fetchUsers()
})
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
