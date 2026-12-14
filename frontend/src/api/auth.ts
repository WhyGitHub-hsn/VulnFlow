/** 认证 API。 */

import { api, type ProjectBrief } from './client'

export interface KeyLoginResult {
  principal: 'key'
  display_name: string
  projects: ProjectBrief[]
  redirect_project_id?: string | null
}

export async function adminLogin(username: string, password: string): Promise<void> {
  await api('/api/auth/admin/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export async function keyLogin(key: string): Promise<KeyLoginResult> {
  return api<KeyLoginResult>('/api/auth/key/login', {
    method: 'POST',
    body: JSON.stringify({ key }),
  })
}

export async function logout(): Promise<void> {
  await api('/api/auth/logout', { method: 'POST' })
}
