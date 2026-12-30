import { request } from '@/utils/request'
import type { ChangePasswordPayload, LoginPayload, LoginResponse, RegisterPayload, UserInfo } from '@/types'

export function loginApi(payload: LoginPayload) {
  return request<LoginResponse>({
    url: '/auth/login',
    method: 'POST',
    data: payload
  })
}

export function registerApi(payload: RegisterPayload) {
  return request<UserInfo>({
    url: '/auth/register',
    method: 'POST',
    data: payload
  })
}

export function getMeApi() {
  return request<UserInfo>({
    url: '/auth/me',
    method: 'GET'
  })
}

export function changePasswordApi(payload: ChangePasswordPayload) {
  return request<null>({
    url: '/auth/password',
    method: 'PUT',
    data: payload
  })
}

export function logoutApi() {
  return request<{ logged_out: boolean }>({
    url: '/auth/logout',
    method: 'POST'
  })
}

export function heartbeatApi() {
  return request<{ alive: boolean }>({
    url: '/auth/heartbeat',
    method: 'POST'
  })
}
