import axios, { type AxiosError, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import type { ApiEnvelope } from '@/types'

const TOKEN_KEY = 'ocms_access_token'
const USER_KEY = 'ocms_user_info'

export function getStoredToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null) {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token)
  } else {
    sessionStorage.removeItem(TOKEN_KEY)
  }
}

export function getStoredUserRaw(): string | null {
  return sessionStorage.getItem(USER_KEY)
}

export function setStoredUserRaw(raw: string | null) {
  if (raw) {
    sessionStorage.setItem(USER_KEY, raw)
  } else {
    sessionStorage.removeItem(USER_KEY)
  }
}

export class ApiBusinessError extends Error {
  code: number
  httpStatus?: number
  constructor(code: number, message: string, httpStatus?: number) {
    super(message)
    this.name = 'ApiBusinessError'
    this.code = code
    this.httpStatus = httpStatus
  }
}

const axiosInstance = axios.create({
  baseURL: '/api/v1',
  timeout: 30000
})

axiosInstance.interceptors.request.use((config) => {
  const token = getStoredToken()
  if (token) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let isRedirecting401 = false

function handleAuthExpired(msg?: string) {
  setStoredToken(null)
  setStoredUserRaw(null)
  if (!isRedirecting401 && window.location.pathname !== '/login') {
    isRedirecting401 = true
    ElMessage.warning(msg || '登录已过期，请重新登录')
    window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname)}`
    setTimeout(() => {
      isRedirecting401 = false
    }, 1500)
  }
}

axiosInstance.interceptors.response.use(
  (response) => {
    const payload = response.data as ApiEnvelope<unknown>
    if (payload && typeof payload === 'object' && 'code' in payload) {
      if (payload.code === 0) {
        return payload.data as never
      }
      if (payload.code === 40101) {
        handleAuthExpired(payload.message)
      } else {
        ElMessage.error(payload.message || `请求失败（错误码 ${payload.code}）`)
      }
      return Promise.reject(new ApiBusinessError(payload.code, payload.message, response.status))
    }
    return payload as never
  },
  (error: AxiosError<ApiEnvelope<null>>) => {
    const status = error.response?.status
    const body = error.response?.data
    const code = body?.code ?? (status ? status * 100 + 1 : -1)
    const message =
      body?.message ||
      (status === 401
        ? '身份验证失效，请重新登录'
        : status === 403
          ? '无权访问目标资源或课程'
          : status === 404
            ? '请求的资源不存在'
            : status === 409
              ? '操作与当前状态冲突'
              : status === 503
                ? '服务暂时不可用，请稍后重试'
                : '网络连接异常，请检查后端服务是否启动')

    if (status === 401 || code === 40101) {
      if (!error.config?.url?.includes('/auth/login')) {
        handleAuthExpired(message)
      } else {
        ElMessage.error(message)
      }
    } else {
      ElMessage.error(message)
    }

    return Promise.reject(new ApiBusinessError(code, message, status))
  }
)

export function request<T>(config: AxiosRequestConfig): Promise<T> {
  return axiosInstance.request(config) as unknown as Promise<T>
}

export default axiosInstance
