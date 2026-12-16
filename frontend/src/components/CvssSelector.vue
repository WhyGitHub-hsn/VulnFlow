<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, ref, watch } from 'vue'

import {
  buildVector,
  calculateCvss31,
  parseVector,
  SEVERITY_TAG,
  SEVERITY_ZH,
  type Severity,
} from '@/utils/cvss'
import { copyText } from '@/utils/clipboard'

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
const vectorInput = ref('')
const vectorError = ref('')

const hasSelection = computed(() => Object.keys(selections.value).length > 0)

// 编辑模式回填；输入框始终镜像当前向量串
watch(
  () => props.modelValue,
  (v) => {
    const m = v ? parseVector(v) : null
    if (m) selections.value = { ...m }
    if (v !== vectorInput.value) vectorInput.value = v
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

const severity = computed<Severity>(() => result.value?.severity ?? 'low')

/** 输入/粘贴标准向量串 → 校验并同步到上方选项（回车、失焦或点「同步」触发） */
function applyVectorInput() {
  const raw = vectorInput.value.trim()
  vectorError.value = ''
  if (!raw || raw === props.modelValue) return
  const m = parseVector(raw)
  if (!m) {
    vectorError.value =
      '向量格式无效：需以 CVSS:3.1/ 开头，且 AV/AC/PR/UI/S/C/I/A 8 个度量项完整'
    return
  }
  const vector = buildVector(m)!
  if (vector !== props.modelValue) emit('update:modelValue', vector)
}

function resetSelections() {
  selections.value = {}
  vectorError.value = ''
}

async function copyVector() {
  if (!props.modelValue) return
  const ok = await copyText(props.modelValue)
  if (ok) ElMessage.success('向量已复制')
  else ElMessage.error('复制失败，请手动选择复制')
}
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

    <div class="vector-row">
      <el-input
        v-model="vectorInput"
        class="mono"
        size="small"
        clearable
        :disabled="props.disabled"
        placeholder="粘贴或直接输入标准向量，如 CVSS:3.1/AV:N/AC:H/PR:L/UI:R/S:U/C:N/I:L/A:L，回车同步"
        @keyup.enter="applyVectorInput"
        @blur="applyVectorInput"
        @clear="vectorError = ''"
      >
        <template #append>
          <el-button :disabled="props.disabled" @click="applyVectorInput">同步</el-button>
        </template>
      </el-input>
      <p v-if="vectorError" class="vector-error">{{ vectorError }}</p>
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
        <div class="vector-box">
          <span class="vector mono">{{ modelValue }}</span>
          <el-button link type="primary" size="small" @click="copyVector">复制</el-button>
        </div>
        <el-button v-if="hasSelection" link size="small" @click="resetSelections">清空重选</el-button>
      </template>
      <template v-else>
        <span class="hint">逐项选择 8 个度量项，或直接粘贴标准向量串后回车，自动计算分数与风险等级</span>
        <el-button v-if="hasSelection" link size="small" @click="resetSelections">清空重选</el-button>
      </template>
    </div>
    <p v-if="result" class="hint score-hint">分数与等级由 CVSS 3.1 自动计算，不可手动修改</p>
  </div>
</template>

<style scoped>
.cvss-selector {
  border: 1px solid var(--vf-line-soft);
  border-radius: 10px;
  padding: 12px;
  width: 100%;
  background: #fff;
}
.cvss-selector.disabled {
  background: var(--el-fill-color-light);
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
  color: var(--vf-text);
}
.vector-row {
  margin-top: 10px;
}
.vector-row .mono :deep(input) {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 12px;
}
.vector-error {
  color: var(--el-color-error);
  font-size: 12px;
  margin: 6px 0 0;
}
.result {
  margin-top: 12px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}
.score {
  display: flex;
  align-items: baseline;
  gap: 4px;
}
.score-num {
  font-size: 28px;
  font-weight: 700;
  font-family: ui-monospace, Consolas, monospace;
}
.score-num[data-severity='critical'] { color: var(--el-color-error); }
.score-num[data-severity='high'] { color: var(--el-color-danger); }
.score-num[data-severity='medium'] { color: var(--el-color-warning); }
.score-num[data-severity='low'] { color: var(--el-color-info); }
.score-unit {
  color: var(--vf-text-2);
  font-size: 13px;
}
.vector-box {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  padding: 4px 8px;
  max-width: 100%;
}
.vector {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 12px;
  color: var(--vf-text);
  word-break: break-all;
}
.score-hint {
  margin: 8px 0 0;
}
.hint {
  color: var(--vf-text-2);
  font-size: 12px;
}
</style>
