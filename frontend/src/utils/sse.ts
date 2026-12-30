import { getStoredToken } from '@/utils/request'

export interface SseCitationSource {
  resource_id: number
  file_name: string
  page_or_section?: string
  similarity?: number
  title?: string
  chapter_id?: number | null
}

export interface SseDonePayload {
  session_id?: number
  message_id?: number
  usage?: Record<string, unknown>
  structured_data?: unknown
  [key: string]: unknown
}

export interface SseErrorPayload {
  code?: number
  message: string
}

export interface StreamSseOptions {
  url: string
  method?: 'POST' | 'GET'
  body?: unknown
  signal?: AbortSignal
  onDelta?: (content: string, raw: Record<string, unknown>) => void
  onCitations?: (sources: SseCitationSource[], raw: Record<string, unknown>) => void
  onDone?: (payload: SseDonePayload) => void
  onError?: (err: SseErrorPayload) => void
  onEvent?: (eventName: string, data: unknown) => void
}

function normalizeApiUrl(url: string): string {
  if (url.startsWith('http://') || url.startsWith('https://')) return url
  if (url.startsWith('/api/v1')) return url
  return `/api/v1${url.startsWith('/') ? '' : '/'}${url}`
}

function safeJsonParse(raw: string): unknown {
  try {
    return JSON.parse(raw)
  } catch {
    return raw
  }
}

/**
 * Fetch + ReadableStream SSE client with Bearer auth and AbortController support.
 * Parses standard SSE frames: event: delta | citations | done | error
 */
export async function streamSse(options: StreamSseOptions): Promise<void> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    Accept: 'text/event-stream'
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const method = options.method || 'POST'
  let bodyStr: string | undefined
  if (method !== 'GET' && options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    bodyStr = JSON.stringify(options.body)
  }

  let response: Response
  try {
    response = await fetch(normalizeApiUrl(options.url), {
      method,
      headers,
      body: bodyStr,
      signal: options.signal
    })
  } catch (err: unknown) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      return
    }
    const message = err instanceof Error ? err.message : '网络连接异常，请稍后重试'
    options.onError?.({ code: -1, message })
    throw err
  }

  if (!response.ok) {
    let errCode = response.status * 100 + 1
    let errMsg =
      response.status === 401
        ? '身份验证失效，请重新登录'
        : response.status === 403
          ? '无权访问目标资源或课程'
          : response.status === 503
            ? 'AI 服务暂时不可用，请稍后重试'
            : `流式请求失败（HTTP ${response.status}）`

    try {
      const text = await response.text()
      const parsed = safeJsonParse(text)
      if (parsed && typeof parsed === 'object') {
        const obj = parsed as Record<string, unknown>
        if (typeof obj.code === 'number') errCode = obj.code
        if (typeof obj.message === 'string' && obj.message) errMsg = obj.message
        else if (typeof obj.detail === 'string' && obj.detail) errMsg = obj.detail
      }
    } catch {
      // ignore body parse failure
    }

    const errPayload: SseErrorPayload = { code: errCode, message: errMsg }
    options.onError?.(errPayload)
    throw new Error(errMsg)
  }

  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    // Handle unexpected non-SSE JSON envelope error gracefully
    const json = (await response.json().catch(() => null)) as Record<string, unknown> | null
    if (json && typeof json.code === 'number' && json.code !== 0) {
      const errPayload: SseErrorPayload = {
        code: json.code,
        message: typeof json.message === 'string' ? json.message : '请求失败'
      }
      options.onError?.(errPayload)
      throw new Error(errPayload.message)
    }
    options.onDone?.((json?.data as SseDonePayload) || {})
    return
  }

  const reader = response.body?.getReader()
  if (!reader) {
    const errPayload: SseErrorPayload = { code: -1, message: '浏览器不支持流式读取响应' }
    options.onError?.(errPayload)
    throw new Error(errPayload.message)
  }

  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let currentEvent = 'message'
  let dataLines: string[] = []
  let receivedDone = false
  let receivedError = false

  const dispatchFrame = () => {
    if (dataLines.length === 0) {
      currentEvent = 'message'
      return
    }
    const rawData = dataLines.join('\n')
    const eventName = currentEvent || 'message'
    currentEvent = 'message'
    dataLines = []

    if (rawData === '[DONE]') {
      if (!receivedDone) {
        receivedDone = true
        options.onDone?.({})
      }
      return
    }

    const parsed = safeJsonParse(rawData)
    options.onEvent?.(eventName, parsed)

    if (eventName === 'delta') {
      if (parsed && typeof parsed === 'object') {
        const obj = parsed as Record<string, unknown>
        const piece = typeof obj.content === 'string' ? obj.content : ''
        options.onDelta?.(piece, obj)
      } else if (typeof parsed === 'string') {
        options.onDelta?.(parsed, { content: parsed })
      }
    } else if (eventName === 'citations') {
      if (parsed && typeof parsed === 'object') {
        const obj = parsed as Record<string, unknown>
        const sources = Array.isArray(obj.sources) ? (obj.sources as SseCitationSource[]) : []
        options.onCitations?.(sources, obj)
      }
    } else if (eventName === 'done') {
      receivedDone = true
      const payload =
        parsed && typeof parsed === 'object' ? (parsed as SseDonePayload) : ({} as SseDonePayload)
      options.onDone?.(payload)
    } else if (eventName === 'error') {
      receivedError = true
      const obj = parsed && typeof parsed === 'object' ? (parsed as Record<string, unknown>) : null
      const errPayload: SseErrorPayload = {
        code: typeof obj?.code === 'number' ? obj.code : 50301,
        message:
          typeof obj?.message === 'string'
            ? obj.message
            : typeof parsed === 'string'
              ? parsed
              : 'AI 流式生成失败，请稍后重试'
      }
      options.onError?.(errPayload)
    } else if (eventName === 'message') {
      if (parsed && typeof parsed === 'object') {
        const obj = parsed as Record<string, unknown>
        if (typeof obj.content === 'string') {
          options.onDelta?.(obj.content, obj)
        }
      }
    }
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split(/\r?\n/)
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (line === '') {
          dispatchFrame()
          continue
        }
        if (line.startsWith(':')) {
          // SSE comment / heartbeat
          continue
        }
        const colonIdx = line.indexOf(':')
        const field = colonIdx === -1 ? line : line.slice(0, colonIdx)
        let val = colonIdx === -1 ? '' : line.slice(colonIdx + 1)
        if (val.startsWith(' ')) val = val.slice(1)

        if (field === 'event') {
          currentEvent = val.trim() || 'message'
        } else if (field === 'data') {
          dataLines.push(val)
        }
      }
    }

    // Flush remaining decoder bytes and last frame if stream ended without trailing newline
    buffer += decoder.decode()
    if (buffer.trim()) {
      const restLines = buffer.split(/\r?\n/)
      for (const line of restLines) {
        if (line === '') {
          dispatchFrame()
        } else if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim() || 'message'
        } else if (line.startsWith('data:')) {
          let val = line.slice(5)
          if (val.startsWith(' ')) val = val.slice(1)
          dataLines.push(val)
        }
      }
    }
    dispatchFrame()

    if (!receivedDone && !receivedError && !options.signal?.aborted) {
      options.onDone?.({})
    }
  } catch (err: unknown) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      return
    }
    const message = err instanceof Error ? err.message : '流式连接意外中断'
    if (!receivedError) {
      options.onError?.({ code: 50301, message })
    }
    throw err
  } finally {
    try {
      reader.releaseLock()
    } catch {
      // ignore
    }
  }
}
