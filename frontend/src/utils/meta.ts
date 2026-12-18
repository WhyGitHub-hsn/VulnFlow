/** meta（002 FR-001..005）：码/中文标签/必填校验。

值原样传递——任何环节不得 trim、转大小写或静默截断（SC-003）；判空校验用 trim
仅决定放行与否，不改写值本身。与后端 services/meta.py 口径一一对应。
 */

export interface TicketMeta {
  source: 'independent'
  type: 'pentest' | 'assessment'
  product: string
  version: string
  product_ssg: string
}

export const META_SOURCE_ZH: Record<string, string> = {
  independent: '独立测评',
}

export const META_TYPE_ZH: Record<string, string> = {
  pentest: '渗透测试',
  assessment: '安全评估',
}

export const META_TYPE_OPTIONS = [
  { value: 'pentest', label: '渗透测试' },
  { value: 'assessment', label: '安全评估' },
] as const

/** 与后端列上限一致（超长被输入端拦截 + 服务端 422 双保险） */
export const META_LIMITS = { product: 300, version: 300, product_ssg: 200 } as const

/** 新建表单默认值；type 空串表示未选择 */
export function emptyMeta(): TicketMeta {
  return {
    source: 'independent',
    type: '' as TicketMeta['type'],
    product: '',
    version: '',
    product_ssg: '',
  }
}

/** 必填校验（FR-005）：返回逐字段错误文案，空数组 = 通过 */
export function validateMeta(meta: TicketMeta | null): string[] {
  if (!meta) return ['请填写 meta 信息']
  const errors: string[] = []
  if (!meta.type) errors.push('请选择测评类型')
  if (!meta.product.trim()) errors.push('产品名称不能为空')
  if (!meta.version.trim()) errors.push('发现研发版本不能为空')
  if (!meta.product_ssg.trim()) errors.push('产品SSG不能为空')
  return errors
}
