/** 工单与上传 API。 */

import type { TicketMeta } from '@/utils/meta'

import { api } from './client'

export interface Ticket {
  id: string
  seq: number
  seq_label: string
  project_id: string
  target: string | null
  title: string
  cvss_vector: string
  cvss_score: number
  severity: 'low' | 'medium' | 'high' | 'critical'
  description: string | null
  location: string | null
  trigger_condition: string | null
  payload: string | null
  steps_html: string | null
  fix_suggestion: string | null
  /** 提交时刻 meta 快照；002 上线前的存量工单为 null */
  meta: TicketMeta | null
  created_at: string
  updated_at: string
  created_by: { key_id: string; display_name: string }
}

export interface TicketPayload {
  target?: string
  title: string
  cvss_vector: string
  description?: string
  location?: string
  trigger_condition?: string
  payload?: string
  steps_html?: string
  fix_suggestion?: string
  meta: TicketMeta
}

export function listMyTickets(projectId: string): Promise<Ticket[]> {
  return api<Ticket[]>(`/api/projects/${projectId}/tickets`)
}

export function createTicket(projectId: string, data: TicketPayload): Promise<Ticket> {
  return api<Ticket>(`/api/projects/${projectId}/tickets`, {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function getTicket(id: string): Promise<Ticket> {
  return api<Ticket>(`/api/tickets/${id}`)
}

export function updateTicket(id: string, data: TicketPayload): Promise<Ticket> {
  return api<Ticket>(`/api/tickets/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
}

export function deleteTicket(id: string): Promise<unknown> {
  return api(`/api/tickets/${id}`, { method: 'DELETE' })
}

export function adminListTickets(projectId: string): Promise<Ticket[]> {
  return api<Ticket[]>(`/api/admin/projects/${projectId}/tickets`)
}

export function uploadImage(
  projectId: string,
  file: File,
): Promise<{ upload_id: string; original_name: string }> {
  const form = new FormData()
  form.append('file', file)
  return api(`/api/projects/${projectId}/uploads`, { method: 'POST', body: form })
}

export const uploadUrl = (uploadId: string) => `/api/uploads/${uploadId}`
