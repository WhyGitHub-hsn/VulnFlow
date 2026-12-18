<script setup lang="ts">
/** meta 五字段复用组件（002 research D-9）：提单/编辑页与模板管理弹窗共用。

值经 v-model 原样进出（不 trim）；校验逻辑在 utils/meta.ts（可单测），
此处只负责展示与触发。
 */
import { META_LIMITS, META_TYPE_OPTIONS, validateMeta, type TicketMeta } from '@/utils/meta'

const meta = defineModel<TicketMeta>({ required: true })

defineExpose({
  /** 返回逐字段错误文案；空数组 = 通过 */
  validate: (): string[] => validateMeta(meta.value),
})
</script>

<template>
  <div class="meta-fields">
    <el-form-item label="测评来源">
      <el-input model-value="独立测评" disabled />
      <p class="hint">当前固定为「独立测评」</p>
    </el-form-item>
    <el-form-item label="测评类型" required>
      <el-radio-group v-model="meta.type">
        <el-radio-button v-for="opt in META_TYPE_OPTIONS" :key="opt.value" :value="opt.value">
          {{ opt.label }}
        </el-radio-button>
      </el-radio-group>
    </el-form-item>
    <el-form-item label="产品名称" required>
      <el-input
        v-model="meta.product"
        :maxlength="META_LIMITS.product"
        show-word-limit
        placeholder="严格按原始格式填写，如：ZXEDM iEMS"
      />
    </el-form-item>
    <el-form-item label="发现研发版本" required>
      <el-input
        v-model="meta.version"
        :maxlength="META_LIMITS.version"
        show-word-limit
        placeholder="严格按原始格式填写，如：ElasticNet_UME_R32_V16.26.32.05"
      />
    </el-form-item>
    <el-form-item label="产品SSG" required>
      <el-input
        v-model="meta.product_ssg"
        :maxlength="META_LIMITS.product_ssg"
        show-word-limit
        placeholder="如：万建民10336477"
      />
    </el-form-item>
  </div>
</template>

<style scoped>
.hint {
  color: var(--vf-text-2, #64748b);
  font-size: 12px;
  width: 100%;
  margin: 4px 0 0;
}
</style>
