/** T014（002 US1）：meta 校验与「值不被 trim」契约。

validateMeta 纯函数全分支 + MetaFields 组件 v-model 原样透传（首尾空格必须保留）。
 */

import ElementPlus from 'element-plus'
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import MetaFields from '@/components/MetaFields.vue'
import { emptyMeta, validateMeta, type TicketMeta } from '@/utils/meta'

const VALID: TicketMeta = {
  source: 'independent',
  type: 'pentest',
  product: 'ZXEDM iEMS',
  version: 'ElasticNet_UME_R32_V16.26.32.05',
  product_ssg: '万建民10336477',
}

describe('validateMeta 必填校验（FR-005）', () => {
  it('完整 meta 通过（空数组）', () => {
    expect(validateMeta(VALID)).toEqual([])
  })

  it('null 视为未填写', () => {
    expect(validateMeta(null)).toContain('请填写 meta 信息')
  })

  it('未选测评类型被拦截', () => {
    expect(validateMeta({ ...VALID, type: '' as TicketMeta['type'] })).toContain('请选择测评类型')
  })

  it('全空白输入视为未填写（全角/半角空格、制表符）', () => {
    for (const blank of ['   ', '　', '\t']) {
      const errors = validateMeta({ ...VALID, product: blank })
      expect(errors, JSON.stringify(blank)).toContain('产品名称不能为空')
    }
  })

  it('逐字段错误提示齐备', () => {
    const errors = validateMeta(emptyMeta())
    expect(errors).toContain('请选择测评类型')
    expect(errors).toContain('产品名称不能为空')
    expect(errors).toContain('发现研发版本不能为空')
    expect(errors).toContain('产品SSG不能为空')
  })
})

describe('MetaFields 组件：值原样进出（SC-003）', () => {
  /** 按 placeholder 定位业务输入框（避开 radio 渲染的原生 input） */
  const inputBy = (wrapper: ReturnType<typeof mount>, keyword: string) =>
    wrapper
      .findAll('input')
      .find((i) => (i.attributes('placeholder') ?? '').includes(keyword))!

  const mountFields = (initial: TicketMeta) => {
    let latest: TicketMeta = initial
    const wrapper = mount(MetaFields, {
      global: { plugins: [ElementPlus] },
      props: {
        modelValue: initial,
        'onUpdate:modelValue': (v: TicketMeta) => {
          latest = v
        },
      },
    })
    return { wrapper, latest: () => latest }
  }

  it('输入首尾空格与制表符不被 trim', async () => {
    const { wrapper, latest } = mountFields(emptyMeta())
    await inputBy(wrapper, 'ZXEDM iEMS').setValue('  ZXEDM iEMS  ')
    // 单行输入的换行会被浏览器值消毒剥除（HTML 规范行为，非前端代码），
    // 制表符/空格必须保留；换行场景由后端契约测试覆盖（直连 JSON 可携带）
    await inputBy(wrapper, 'ElasticNet').setValue('\tElasticNet_UME_R32_V16.26.32.05\t')
    await inputBy(wrapper, '万建民').setValue('万建民１０３３６４７７ xYz')
    expect(latest().product).toBe('  ZXEDM iEMS  ')
    expect(latest().version).toBe('\tElasticNet_UME_R32_V16.26.32.05\t')
    expect(latest().product_ssg).toBe('万建民１０３３６４７７ xYz')
  })

  it('暴露的 validate：未填齐报错、填齐通过', async () => {
    const { wrapper } = mountFields(emptyMeta())
    const fields = wrapper.getComponent(MetaFields)
    const validate = () => (fields.vm as unknown as { validate: () => string[] }).validate()

    expect(validate()).toHaveLength(4)

    await inputBy(wrapper, 'ZXEDM iEMS').setValue('ZXEDM iEMS')
    await inputBy(wrapper, 'ElasticNet').setValue('ElasticNet_UME_R32_V16.26.32.05')
    await inputBy(wrapper, '万建民').setValue('万建民10336477')
    // 仅剩测评类型未选
    expect(validate()).toEqual(['请选择测评类型'])
  })

  it('测评来源固定为「独立测评」且禁用（FR-002）', () => {
    const { wrapper } = mountFields(emptyMeta())
    const disabledInput = wrapper.findAll('input').find((i) => i.attributes('disabled') !== undefined)!
    expect((disabledInput.element as HTMLInputElement).value).toBe('独立测评')
  })
})
