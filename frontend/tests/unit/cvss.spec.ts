/** T030 前端侧：CvssSelector 计算必须与 FIRST 官方向量一致（与 pytest 共用向量集）。 */

import { describe, expect, it } from 'vitest'

import { calculateCvss31, parseVector, roundup } from '@/utils/cvss'
import { ILLEGAL_VECTORS, OFFICIAL_VECTORS } from '../fixtures/cvss-vectors'

describe('CVSS 3.1 官方向量', () => {
  it('全部官方向量的分数必须精确匹配', () => {
    for (const [vector, expected] of OFFICIAL_VECTORS) {
      const result = calculateCvss31(vector)
      expect(result.score, vector).toBeCloseTo(expected, 5)
    }
  })

  it('等级映射（FR-022，向量与分数均取自官方 Examples 文档）', () => {
    // 9.8 Shellshock → 严重
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H').severity).toBe('critical')
    // 9.0 CVE-2019-7551 存储型 XSS → 严重
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:H/I:H/A:H').severity).toBe('critical')
    // 7.5 CVE-2016-2118 Badlock → 高
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:H/I:H/A:H').severity).toBe('high')
    // 6.8 CVE-2008-1447 Kaminsky → 中（贴近 7.0 边界）
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:H/A:N').severity).toBe('medium')
    // 6.1 CVE-2017-5942 反射型 XSS → 中
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N').severity).toBe('medium')
    // 4.2 CVE-2019-0884（Edge）→ 中（贴近 4.0 边界）
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N').severity).toBe('medium')
    // 3.1 POODLE → 低
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N').severity).toBe('low')
  })

  it('零影响向量得 0.0', () => {
    expect(calculateCvss31('CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N').score).toBe(0)
  })

  it('非法向量全部拒绝', () => {
    for (const v of ILLEGAL_VECTORS) {
      expect(parseVector(v), v).toBeNull()
      expect(() => calculateCvss31(v), v).toThrow()
    }
  })

  it('roundup 符合附录 A（1 位小数向上取整）', () => {
    expect(roundup(4.0)).toBe(4.0)
    expect(roundup(4.02)).toBe(4.1)
    expect(roundup(9.76)).toBe(9.8)
  })
})
