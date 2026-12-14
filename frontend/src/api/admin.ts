/** 管理端 API 封装。 */

import { api, type KeyCreated, type KeyItem, type Project } from './client'

export function listProjects(): Promise<Project[]> {
  return api<Project[]>('/api/admin/projects')
}

export function createProject(data: { name: string; remark?: string }): Promise<Project> {
  return api<Project>('/api/admin/projects', { method: 'POST', body: JSON.stringify(data) })
}

export function getProject(id: string): Promise<Project> {
  return api<Project>(`/api/admin/projects/${id}`)
}

export function archiveProject(id: string, archive: boolean): Promise<Project> {
  return api<Project>(`/api/admin/projects/${id}/archive`, {
    method: 'POST',
    body: JSON.stringify({ archive }),
  })
}

export function deleteProject(id: string): Promise<unknown> {
  return api(`/api/admin/projects/${id}`, {
    method: 'DELETE',
    headers: { 'X-Confirm': 'DELETE' },
  })
}

export function projectKeys(projectId: string): Promise<KeyItem[]> {
  return api<KeyItem[]>(`/api/admin/projects/${projectId}/keys`)
}

export function issueKey(
  projectId: string,
  data: { display_name: string; expires_days?: number; extra_project_ids?: string[] },
): Promise<KeyCreated> {
  return api<KeyCreated>(`/api/admin/projects/${projectId}/keys`, {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function listKeys(params?: { status?: string; project_id?: string }): Promise<KeyItem[]> {
  const q = new URLSearchParams()
  if (params?.status) q.set('status', params.status)
  if (params?.project_id) q.set('project_id', params.project_id)
  const qs = q.toString()
  return api<KeyItem[]>(`/api/admin/keys${qs ? `?${qs}` : ''}`)
}

export function revokeKey(keyId: string): Promise<KeyItem> {
  return api<KeyItem>(`/api/admin/keys/${keyId}/revoke`, { method: 'POST' })
}

export function adjustGrant(
  keyId: string,
  projectId: string,
  action: 'grant' | 'revoke',
): Promise<{ granted_project_ids: string[] }> {
  return api(`/api/admin/keys/${keyId}/grants`, {
    method: 'POST',
    body: JSON.stringify({ project_id: projectId, action }),
  })
}
