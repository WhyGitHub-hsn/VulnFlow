/**
 * 工单列表筛选：关键字 / 风险等级 / 提交日期区间。
 *
 * 筛选状态通过 URL query（kw / sev / start / end）在列表页与详情页间传递，
 * 详情页据此重建同一筛选上下文，为「上一条 / 下一条」翻页提供边界。
 */
import type { LocationQuery } from 'vue-router'

import type { Ticket } from '@/api/tickets'
import type { Severity } from '@/utils/cvss'

export interface TicketFilters {
  keyword: string
  severity: Severity | null
  /** YYYY-MM-DD（含端点，本地时区） */
  dateStart: string | null
  dateEnd: string | null
}

export const emptyFilters = (): TicketFilters => ({
  keyword: '',
  severity: null,
  dateStart: null,
  dateEnd: null,
})

const SEVERITIES = new Set<string>(['low', 'medium', 'high', 'critical'])
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

export function parseTicketFilters(query: LocationQuery): TicketFilters {
  const str = (v: unknown): string | null => (typeof v === 'string' && DATE_RE.test(v) ? v : null)
  return {
    keyword: typeof query.kw === 'string' ? query.kw : '',
    severity:
      typeof query.sev === 'string' && SEVERITIES.has(query.sev) ? (query.sev as Severity) : null,
    dateStart: str(query.start),
    dateEnd: str(query.end),
  }
}

export function ticketFiltersToQuery(f: TicketFilters): Record<string, string> {
  const q: Record<string, string> = {}
  const kw = f.keyword.trim()
  if (kw) q.kw = kw
  if (f.severity) q.sev = f.severity
  if (f.dateStart) q.start = f.dateStart
  if (f.dateEnd) q.end = f.dateEnd
  return q
}

export const isFilteringTickets = (f: TicketFilters): boolean =>
  !!f.keyword.trim() || !!f.severity || !!f.dateStart || !!f.dateEnd

/** created_at 的本地日期 YYYY-MM-DD（与日期选择器的 value-format 对齐） */
function localDate(iso: string): string {
  const d = new Date(iso)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function filterTickets(
  tickets: Ticket[],
  f: TicketFilters,
  textOf: (t: Ticket) => string,
): Ticket[] {
  const kw = f.keyword.trim().toLowerCase()
  return tickets.filter((t) => {
    if (f.severity && t.severity !== f.severity) return false
    if (kw && !textOf(t).toLowerCase().includes(kw)) return false
    if (f.dateStart || f.dateEnd) {
      const day = localDate(t.created_at)
      if (f.dateStart && day < f.dateStart) return false
      if (f.dateEnd && day > f.dateEnd) return false
    }
    return true
  })
}
