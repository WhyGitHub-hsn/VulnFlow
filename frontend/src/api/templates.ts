/** 模板 API（002 contracts §2）。套用=前端取值填充，无独立端点。 */

import type { TicketMeta } from '@/utils/meta'

import { api } from './client'

export interface TemplateItem {
  id: string
  name: string
  scope: 'project' | 'personal'
  /** 仅 scope=personal 有意义 */
  shared: boolean
  meta: TicketMeta
  created_by: { type: 'admin' | 'key'; id: string; display_name: string }
  is_mine: boolean
  can_edit: boolean
  can_delete: boolean
  created_at: string
  updated_at: string
}

export interface TemplatePayload {
  name: string
  shared?: boolean
  meta: TicketMeta
}

export function listTemplates(projectId: string): Promise<TemplateItem[]> {
  return api<TemplateItem[]>(`/api/projects/${projectId}/templates`)
}

export function createTemplate(
  projectId: string,
  data: TemplatePayload,
): Promise<TemplateItem> {
  return api<TemplateItem>(`/api/projects/${projectId}/templates`, {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function updateTemplate(
  id: string,
  data: Partial<TemplatePayload>,
): Promise<TemplateItem> {
  return api<TemplateItem>(`/api/templates/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export function deleteTemplate(id: string): Promise<unknown> {
  return api(`/api/templates/${id}`, { method: 'DELETE' })
}
