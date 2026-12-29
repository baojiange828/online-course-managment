import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { changePasswordApi, getMeApi, loginApi, registerApi } from '@/api/auth'
import type { ChangePasswordPayload, LoginPayload, RegisterPayload, UserInfo, UserRole } from '@/types'
import {
  getStoredToken,
  getStoredUserRaw,
  setStoredToken,
  setStoredUserRaw
} from '@/utils/request'

function parseStoredUser(): UserInfo | null {
  try {
    const raw = getStoredUserRaw()
    return raw ? (JSON.parse(raw) as UserInfo) : null
  } catch {
    return null
  }
}

export function getDefaultHomeByRole(role?: UserRole): string {
  if (role === 'admin') return '/admin/overview'
  if (role === 'teacher') return '/teacher/overview'
  if (role === 'student') return '/student/overview'
  return '/login'
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(getStoredToken())
  const user = ref<UserInfo | null>(parseStoredUser())
  const initialized = ref(false)

  const isAuthenticated = computed(() => Boolean(token.value))
  const role = computed<UserRole | undefined>(() => user.value?.role)

  function persistUser(u: UserInfo | null) {
    user.value = u
    setStoredUserRaw(u ? JSON.stringify(u) : null)
  }

  function persistToken(t: string | null) {
    token.value = t
    setStoredToken(t)
  }

  async function login(payload: LoginPayload) {
    const res = await loginApi(payload)
    persistToken(res.access_token)
    persistUser(res.user)
    initialized.value = true
    return res
  }

  async function register(payload: RegisterPayload) {
    return registerApi(payload)
  }

  async function fetchMe() {
    if (!token.value) {
      persistUser(null)
      initialized.value = true
      return null
    }
    try {
      const me = await getMeApi()
      persistUser(me)
      initialized.value = true
      return me
    } catch (err) {
      persistToken(null)
      persistUser(null)
      initialized.value = true
      throw err
    }
  }

  async function changePassword(payload: ChangePasswordPayload) {
    await changePasswordApi(payload)
  }

  function logout() {
    persistToken(null)
    persistUser(null)
    initialized.value = false
  }

  return {
    token,
    user,
    role,
    initialized,
    isAuthenticated,
    login,
    register,
    fetchMe,
    changePassword,
    logout
  }
})
