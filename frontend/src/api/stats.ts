/** 汇总看板 API（GET /api/admin/stats）。 */

import { api } from './client'
import type { Severity } from '@/utils/cvss'

export interface StatsOverview {
  projects_total: number
  projects_active: number
  tickets_total: number
  tickets_in_range: number
  today_count: number
  active_keys: number
  testers_total: number
  avg_score: number | null
  max_score: number | null
  critical_high_count: number
}

export interface SeverityCounts {
  low: number
  medium: number
  high: number
  critical: number
  total: number
}

export interface TrendPoint {
  date: string
  count: number
  low: number
  medium: number
  high: number
  critical: number
}

export interface TopTarget {
  target: string
  count: number
  max_score: number
}

export interface ProjectStats {
  id: string
  name: string
  status: string
  ticket_count: number
  low: number
  medium: number
  high: number
  critical: number
  today_count: number
  last_ticket_at: string | null
}

export interface RecentTicket {
  id: string
  seq_label: string
  title: string
  severity: Severity
  cvss_score: number
  project_name: string
  submitter: string
  created_at: string
}

export interface DashboardStats {
  scope: 'global' | 'project' | 'mine'
  project_id: string | null
  project_name: string | null
  days: number
  overview: StatsOverview
  severity: SeverityCounts
  trend: TrendPoint[]
  top_targets: TopTarget[]
  projects: ProjectStats[]
  recent_tickets: RecentTicket[]
}

function statsUrl(path: string, params: { project_id?: string; days?: number }): string {
  const q = new URLSearchParams()
  if (params.project_id) q.set('project_id', params.project_id)
  q.set('days', String(params.days ?? 0))
  return `${path}?${q}`
}

/** 管理员：全局或指定项目 */
export function getAdminStats(params: {
  project_id?: string
  days?: number
}): Promise<DashboardStats> {
  return api<DashboardStats>(statsUrl('/api/admin/stats', params))
}

/** 测试人员：严格本人数据（服务端按 key 过滤） */
export function getMyStats(params: {
  project_id?: string
  days?: number
}): Promise<DashboardStats> {
  return api<DashboardStats>(statsUrl('/api/stats', params))
}
