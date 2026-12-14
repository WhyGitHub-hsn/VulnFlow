/** 统一 API 封装：401 全局跳登录；错误统一抛中文 detail。 */

export async function api<T = unknown>(path: string, options: RequestInit = {}): Promise<T> {
  const isForm = options.body instanceof FormData
  const resp = await fetch(path, {
    ...options,
    headers: {
      ...(isForm ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers ?? {}),
    },
  })

  if (resp.status === 401) {
    if (!location.pathname.startsWith('/login')) {
      window.location.href = '/login'
    }
    throw new Error('未登录或会话已失效')
  }

  const body = resp.status === 204 ? null : await resp.json().catch(() => null)
  if (!resp.ok) {
    const detail =
      body && typeof body.detail === 'string'
        ? body.detail
        : `请求失败（HTTP ${resp.status}）`
    throw new Error(detail)
  }
  return body as T
}

export interface ProjectBrief {
  id: string
  name: string
}

export interface Project extends ProjectBrief {
  remark: string | null
  status: string
  created_at: string
  ticket_count?: number
  active_key_count?: number
}

export interface KeyItem {
  id: string
  display_name: string
  status: 'active' | 'revoked' | 'expired'
  expires_at: string
  created_at: string
  project_ids: string[]
}

export interface KeyCreated {
  key_id: string
  display_name: string
  created_at: string
  expires_at: string
  granted_project_ids: string[]
  plaintext_key: string
  login_url: string
}
