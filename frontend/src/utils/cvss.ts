/**
 * CVSS 3.1 计算（前端实时展示；后端提交时权威重算，research D-06）。
 *
 * 与 FIRST 官方 Roundup 伪代码一致（规范附录 A），官方向量集双端共用：
 * backend/tests/unit/cvss_vectors.py 与 frontend/tests/fixtures/cvss-vectors.ts
 */

export type Severity = 'low' | 'medium' | 'high' | 'critical'

export const SEVERITY_ZH: Record<Severity, string> = {
  low: '低',
  medium: '中',
  high: '高',
  critical: '严重',
}

export const SEVERITY_TAG: Record<Severity, 'info' | 'warning' | 'danger' | 'error'> = {
  low: 'info',
  medium: 'warning',
  high: 'danger',
  critical: 'error',
}

// 权重与系数严格按 FIRST《CVSS v3.1 Specification Document》§7.4 表 16
// （注意 v3.1 与 v3.0 的差异：AV:L=0.55；PR:H 在 Scope Changed 时为 0.5）
const W_AV: Record<string, number> = { N: 0.85, A: 0.62, L: 0.55, P: 0.2 }
const W_AC: Record<string, number> = { L: 0.77, H: 0.44 }
const W_PR: Record<string, Record<string, number>> = {
  U: { N: 0.85, L: 0.62, H: 0.27 },
  C: { N: 0.85, L: 0.68, H: 0.5 },
}
const W_UI: Record<string, number> = { N: 0.85, R: 0.62 }
const W_CIA: Record<string, number> = { H: 0.56, L: 0.22, N: 0 }

const METRIC_ORDER = ['AV', 'AC', 'PR', 'UI', 'S', 'C', 'I', 'A'] as const
const VALID: Record<string, string[]> = {
  AV: ['N', 'A', 'L', 'P'],
  AC: ['L', 'H'],
  PR: ['N', 'L', 'H'],
  UI: ['N', 'R'],
  S: ['U', 'C'],
  C: ['H', 'L', 'N'],
  I: ['H', 'L', 'N'],
  A: ['H', 'L', 'N'],
}

export interface CvssResult {
  score: number
  severity: Severity
  metrics: Record<string, string>
}

/** 官方 roundup（规范附录 A 伪代码）。 */
export function roundup(input: number): number {
  const intInput = Math.round(input * 100000)
  if (intInput % 10000 === 0) {
    return intInput / 100000
  }
  return (Math.floor(intInput / 10000) + 1) / 10
}

export function parseVector(vector: string): Record<string, string> | null {
  if (typeof vector !== 'string' || !vector.startsWith('CVSS:3.1/')) return null
  const metrics: Record<string, string> = {}
  const parts = vector.split('/').slice(1)
  if (parts.length !== METRIC_ORDER.length) return null
  for (const part of parts) {
    const idx = part.indexOf(':')
    if (idx <= 0) return null
    const key = part.slice(0, idx)
    const value = part.slice(idx + 1)
    if (!(key in VALID) || !VALID[key].includes(value) || key in metrics) return null
    metrics[key] = value
  }
  if (METRIC_ORDER.some((k) => !(k in metrics))) return null
  return metrics
}

export function buildVector(metrics: Record<string, string>): string | null {
  if (METRIC_ORDER.some((k) => !metrics[k])) return null
  return 'CVSS:3.1/' + METRIC_ORDER.map((k) => `${k}:${metrics[k]}`).join('/')
}

export function calculateCvss31(vector: string): CvssResult {
  const metrics = parseVector(vector)
  if (!metrics) throw new Error('CVSS 向量无效：需要 CVSS:3.1 前缀与完整的 8 个度量项')

  const scopeChanged = metrics.S === 'C'
  const iss =
    1 - (1 - W_CIA[metrics.C]) * (1 - W_CIA[metrics.I]) * (1 - W_CIA[metrics.A])
  let impact: number
  if (!scopeChanged) {
    impact = 6.42 * iss
  } else {
    impact = 7.52 * (iss - 0.029) - 3.25 * Math.pow(iss - 0.02, 15)
  }
  const exploitability =
    8.22 * W_AV[metrics.AV] * W_AC[metrics.AC] * W_PR[scopeChanged ? 'C' : 'U'][metrics.PR] * W_UI[metrics.UI]

  // 规范 §8.2：Scope Changed 时 Base Score 需乘 1.08
  const raw = impact <= 0 ? 0 : Math.min((scopeChanged ? 1.08 : 1) * (impact + exploitability), 10)
  const score = impact <= 0 ? 0 : roundup(raw)
  const severity: Severity =
    score >= 9 ? 'critical' : score >= 7 ? 'high' : score >= 4 ? 'medium' : 'low'
  return { score: Math.round(score * 10) / 10, severity, metrics }
}
