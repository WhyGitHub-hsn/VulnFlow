<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import {
  buildVector,
  calculateCvss31,
  parseVector,
  SEVERITY_TAG,
  SEVERITY_ZH,
  type Severity,
} from '@/utils/cvss'

const props = defineProps<{
  /** 完整向量串，未选满时为 '' */
  modelValue: string
  disabled?: boolean
}>()
const emit = defineEmits<{ (e: 'update:modelValue', v: string): void }>()

const options: Record<string, { value: string; label: string }[]> = {
  AV: [
    { value: 'N', label: '网络 N' },
    { value: 'A', label: '邻近 A' },
    { value: 'L', label: '本地 L' },
    { value: 'P', label: '物理 P' },
  ],
  AC: [
    { value: 'L', label: '低 L' },
    { value: 'H', label: '高 H' },
  ],
  PR: [
    { value: 'N', label: '无 N' },
    { value: 'L', label: '低 L' },
    { value: 'H', label: '高 H' },
  ],
  UI: [
    { value: 'N', label: '无 N' },
    { value: 'R', label: '需要 R' },
  ],
  S: [
    { value: 'U', label: '不变 U' },
    { value: 'C', label: '改变 C' },
  ],
  C: [
    { value: 'H', label: '高 H' },
    { value: 'L', label: '低 L' },
    { value: 'N', label: '无 N' },
  ],
  I: [
    { value: 'H', label: '高 H' },
    { value: 'L', label: '低 L' },
    { value: 'N', label: '无 N' },
  ],
  A: [
    { value: 'H', label: '高 H' },
    { value: 'L', label: '低 L' },
    { value: 'N', label: '无 N' },
  ],
}

const metricLabels: Record<string, string> = {
  AV: '攻击途径',
  AC: '攻击复杂度',
  PR: '所需权限',
  UI: '用户交互',
  S: '作用范围',
  C: '机密性',
  I: '完整性',
  A: '可用性',
}

const selections = ref<Record<string, string>>({})

// 编辑模式回填
watch(
  () => props.modelValue,
  (v) => {
    const m = v ? parseVector(v) : null
    if (m) selections.value = { ...m }
  },
  { immediate: true },
)

watch(
  selections,
  (s) => {
    const vector = buildVector(s) ?? ''
    if (vector !== props.modelValue) emit('update:modelValue', vector)
  },
  { deep: true },
)

const result = computed(() => {
  try {
    if (!props.modelValue) return null
    return calculateCvss31(props.modelValue)
  } catch {
    return null
  }
})

const severity: Severity = result.value?.severity ?? 'low'
</script>

<template>
  <div class="cvss-selector" :class="{ disabled: props.disabled }">
    <div class="metrics">
      <div v-for="(opts, key) in options" :key="key" class="metric">
        <span class="metric-label">{{ metricLabels[key] }}</span>
        <el-select
          v-model="selections[key]"
          :disabled="props.disabled"
          placeholder="—"
          size="small"
          style="width: 110px"
        >
          <el-option v-for="o in opts" :key="o.value" :value="o.value" :label="o.label" />
        </el-select>
      </div>
    </div>
    <div class="result">
      <template v-if="result">
        <div class="score">
          <span class="score-num" :data-severity="severity">{{ result.score.toFixed(1) }}</span>
          <span class="score-unit">/ 10.0</span>
        </div>
        <el-tag :type="SEVERITY_TAG[result.severity]" size="large">
          {{ SEVERITY_ZH[result.severity] }}
        </el-tag>
        <span class="hint">分数与等级由 CVSS 3.1 自动计算，不可手动修改</span>
      </template>
      <span v-else class="hint">逐项选择 8 个度量项后自动计算分数与风险等级</span>
    </div>
  </div>
</template>

<style scoped>
.cvss-selector {
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  padding: 12px;
}
.cvss-selector.disabled {
  background: #f5f7fa;
}
.metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
}
.metric {
  display: flex;
  align-items: center;
  gap: 6px;
}
.metric-label {
  font-size: 13px;
  color: #606266;
}
.result {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 12px;
}
.score-num {
  font-size: 28px;
  font-weight: 700;
  font-family: ui-monospace, Consolas, monospace;
}
.score-num[data-severity='critical'] { color: #f56c6c; }
.score-num[data-severity='high'] { color: #e6a23c; }
.score-num[data-severity='medium'] { color: #e6a23c; }
.score-num[data-severity='low'] { color: #909399; }
.score-unit {
  color: #909399;
  font-size: 13px;
}
.hint {
  color: #909399;
  font-size: 12px;
}
</style>
