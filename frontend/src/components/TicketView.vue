<script setup lang="ts">
import { computed } from 'vue'

import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'
import type { Ticket } from '@/api/tickets'

const props = defineProps<{
  ticket: Ticket
  /** 测试人员本人工单时展示编辑/删除 */
  editable?: boolean
  /** 展示提交人（管理员视图） */
  showSubmitter?: boolean
}>()
defineEmits<{
  (e: 'edit'): void
  (e: 'remove'): void
}>()

const stepsHtml = computed(() => props.ticket.steps_html ?? '')
</script>

<template>
  <div class="ticket-view" v-if="ticket">
    <div class="head">
      <h2>
        <span class="mono">{{ ticket.seq_label }}</span>
        {{ ticket.title }}
      </h2>
      <div class="badges">
        <el-tag :type="SEVERITY_TAG[ticket.severity as Severity]">
          {{ SEVERITY_ZH[ticket.severity as Severity] }}
        </el-tag>
        <el-tag type="info" effect="plain">CVSS {{ Number(ticket.cvss_score).toFixed(1) }}</el-tag>
      </div>
    </div>

    <el-descriptions :column="2" border>
      <el-descriptions-item label="被测目标">{{ ticket.target || '—' }}</el-descriptions-item>
      <el-descriptions-item label="漏洞位置">{{ ticket.location || '—' }}</el-descriptions-item>
      <el-descriptions-item label="CVSS 向量" :span="2">
        <span class="mono">{{ ticket.cvss_vector }}</span>
      </el-descriptions-item>
      <el-descriptions-item v-if="showSubmitter" label="提交人">
        {{ ticket.created_by?.display_name }}
      </el-descriptions-item>
      <el-descriptions-item label="提交时间">
        {{ new Date(ticket.created_at).toLocaleString('zh-CN') }}
      </el-descriptions-item>
    </el-descriptions>

    <el-divider content-position="left">漏洞描述</el-divider>
    <p class="pre-wrap">{{ ticket.description || '—' }}</p>

    <el-divider content-position="left">payload</el-divider>
    <pre class="payload mono">{{ ticket.payload || '—' }}</pre>

    <el-divider content-position="left">复现步骤</el-divider>
    <div class="steps" v-html="stepsHtml"></div>
    <p v-if="!stepsHtml" class="empty">—</p>

    <div v-if="editable" class="actions">
      <el-button type="primary" @click="$emit('edit')">编辑</el-button>
      <el-button type="danger" @click="$emit('remove')">删除</el-button>
    </div>
  </div>
</template>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
}
.head h2 {
  margin: 0;
}
.badges {
  display: flex;
  gap: 8px;
}
.pre-wrap {
  white-space: pre-wrap;
}
.payload {
  background: #f4f4f5;
  border-radius: 6px;
  padding: 12px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
}
.steps :deep(img) {
  max-width: 100%;
  border-radius: 4px;
}
.steps :deep(pre) {
  background: #f4f4f5;
  padding: 8px;
  border-radius: 4px;
}
.empty {
  color: #909399;
}
.actions {
  margin-top: 18px;
}
</style>
