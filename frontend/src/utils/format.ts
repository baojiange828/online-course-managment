import type { DifficultyLevel, EnrollmentStatus, UserRole, VectorStatus } from '@/types'

export function formatDateTime(value?: string | null): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`
}

export function formatFileSize(bytes?: number | null): string {
  if (!bytes || bytes <= 0) return '-'
  const units = ['B', 'KB', 'MB', 'GB']
  let size = bytes
  let idx = 0
  while (size >= 1024 && idx < units.length - 1) {
    size /= 1024
    idx += 1
  }
  return `${size.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`
}

export function formatDuration(seconds?: number | null): string {
  if (!seconds || seconds <= 0) return '00:00'
  const total = Math.floor(seconds)
  const hrs = Math.floor(total / 3600)
  const mins = Math.floor((total % 3600) / 60)
  const secs = total % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`
}

export function formatRemainingTime(seconds: number, isOverdue: boolean): string {
  if (isOverdue || seconds <= 0) return '已截止'
  const days = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  const mins = Math.floor((seconds % 3600) / 60)
  if (days > 0) return `剩余 ${days} 天 ${hours} 小时`
  if (hours > 0) return `剩余 ${hours} 小时 ${mins} 分钟`
  return `剩余 ${Math.max(1, mins)} 分钟`
}

export function getRoleLabel(role?: UserRole | string): string {
  const map: Record<string, string> = {
    admin: '管理员',
    teacher: '任课教师',
    student: '学生'
  }
  return map[role || ''] || role || '-'
}

export function getRoleTagType(role?: UserRole | string): 'danger' | 'warning' | 'primary' | 'info' {
  if (role === 'admin') return 'danger'
  if (role === 'teacher') return 'warning'
  if (role === 'student') return 'primary'
  return 'info'
}

export function getEnrollmentStatusMeta(status?: EnrollmentStatus | string | null): {
  label: string
  type: 'success' | 'warning' | 'danger' | 'info'
} {
  if (status === 'enrolled') return { label: '已注册', type: 'success' }
  if (status === 'pending') return { label: '待审核', type: 'warning' }
  if (status === 'rejected') return { label: '已驳回', type: 'danger' }
  return { label: '未选课', type: 'info' }
}

export function getResourceTypeLabel(type?: string): string {
  const map: Record<string, string> = {
    syllabus: '教学大纲',
    handout: '文档讲义',
    slide: '教学课件',
    video: '教学录像',
    audio: '教学录音',
    other: '其他资料'
  }
  return map[type || ''] || type || '教学资料'
}

export function getVectorStatusMeta(status?: VectorStatus | string): {
  label: string
  type: 'success' | 'warning' | 'danger' | 'info'
} {
  if (status === 'indexed') return { label: '已向量化', type: 'success' }
  if (status === 'pending') return { label: '待索引', type: 'warning' }
  if (status === 'failed') return { label: '解析失败', type: 'danger' }
  return { label: '无需索引', type: 'info' }
}

export function getDifficultyMeta(diff?: DifficultyLevel | string): {
  label: string
  type: 'success' | 'warning' | 'danger' | 'info'
} {
  if (diff === 'easy') return { label: '基础', type: 'success' }
  if (diff === 'hard') return { label: '进阶', type: 'danger' }
  return { label: '中等', type: 'warning' }
}

export function isPdfResource(fileName?: string, mimeType?: string | null): boolean {
  const ext = (fileName || '').toLowerCase()
  const mime = (mimeType || '').toLowerCase()
  return ext.endsWith('.pdf') || mime.includes('pdf')
}

export function isVideoResource(type?: string, fileName?: string, mimeType?: string | null): boolean {
  const ext = (fileName || '').toLowerCase()
  const mime = (mimeType || '').toLowerCase()
  return (
    type === 'video' ||
    mime.startsWith('video/') ||
    ['.mp4', '.webm', '.mov', '.mkv', '.ogg'].some((e) => ext.endsWith(e))
  )
}

export function isAudioResource(type?: string, fileName?: string, mimeType?: string | null): boolean {
  const ext = (fileName || '').toLowerCase()
  const mime = (mimeType || '').toLowerCase()
  return (
    type === 'audio' ||
    mime.startsWith('audio/') ||
    ['.mp3', '.wav', '.m4a', '.aac', '.flac'].some((e) => ext.endsWith(e))
  )
}
