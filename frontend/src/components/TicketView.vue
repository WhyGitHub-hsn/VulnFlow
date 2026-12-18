<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed } from 'vue'

import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'
import { copyText } from '@/utils/clipboard'
import { META_SOURCE_ZH, META_TYPE_ZH } from '@/utils/meta'
import { looksLikeHtml } from '@/utils/rich'
import type { Ticket } from '@/api/tickets'

const props = defineProps<{
  ticket: Ticket
  /** 可编辑（测试人员本人且操作授权含编辑） */
  canEdit?: boolean
  /** 可删除（本人 edit_delete 级别或管理员） */
  canRemove?: boolean
  /** 展示提交人（管理员视图） */
  showSubmitter?: boolean
}>()
defineEmits<{
  (e: 'edit'): void
  (e: 'remove'): void
}>()

const stepsHtml = computed(() => props.ticket.steps_html ?? '')

// 描述/位置/触发条件/payload/修复建议：新工单为消毒后的语义化 HTML；历史工单为纯文本（走转义渲染）
const descriptionIsHtml = computed(() => looksLikeHtml(props.ticket.description))
const locationIsHtml = computed(() => looksLikeHtml(props.ticket.location))
const triggerIsHtml = computed(() => looksLikeHtml(props.ticket.trigger_condition))
const payloadIsHtml = computed(() => looksLikeHtml(props.ticket.payload))
const fixIsHtml = computed(() => looksLikeHtml(props.ticket.fix_suggestion))

async function copyVector() {
  const ok = await copyText(props.ticket.cvss_vector)
  if (ok) ElMessage.success('CVSS 向量已复制')
  else ElMessage.error('复制失败，请手动选择复制')
}

async function copyLink() {
  const url = `${location.origin}/tickets/${props.ticket.id}`
  const ok = await copyText(url)
  if (ok) ElMessage.success('工单链接已复制')
  else ElMessage.error('复制失败，请手动选择复制')
}
</script>

<template>
  <div class="ticket-view" v-if="ticket">
    <div class="head">
      <h2>
        <span class="mono seq">{{ ticket.seq_label }}</span>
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
      <el-descriptions-item label="漏洞位置">
        <span v-if="locationIsHtml" class="rich-content rich-inline" v-html="ticket.location" />
        <template v-else>{{ ticket.location || '—' }}</template>
      </el-descriptions-item>
      <el-descriptions-item label="CVSS 向量" :span="2">
        <span class="vector-line">
          <span class="mono">{{ ticket.cvss_vector }}</span>
          <el-button link type="primary" size="small" @click="copyVector">复制</el-button>
          <el-button link size="small" @click="copyLink">复制链接</el-button>
        </span>
      </el-descriptions-item>
      <el-descriptions-item v-if="showSubmitter" label="提交人">
        {{ ticket.created_by?.display_name }}
      </el-descriptions-item>
      <el-descriptions-item label="提交时间">
        {{ new Date(ticket.created_at).toLocaleString('zh-CN') }}
      </el-descriptions-item>
    </el-descriptions>

    <section class="section">
      <h3 class="section-title">meta 信息</h3>
      <el-descriptions v-if="ticket.meta" :column="2" border>
        <el-descriptions-item label="测评来源">
          {{ META_SOURCE_ZH[ticket.meta.source] ?? ticket.meta.source }}
        </el-descriptions-item>
        <el-descriptions-item label="测评类型">
          {{ META_TYPE_ZH[ticket.meta.type] ?? ticket.meta.type }}
        </el-descriptions-item>
        <el-descriptions-item label="产品名称">
          <span class="mono verbatim">{{ ticket.meta.product }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="发现研发版本">
          <span class="mono verbatim">{{ ticket.meta.version }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="产品SSG" :span="2">
          <span class="mono verbatim">{{ ticket.meta.product_ssg }}</span>
        </el-descriptions-item>
      </el-descriptions>
      <p v-else class="empty">未填写（该工单创建于 meta 功能上线前）</p>
    </section>

    <section class="section">
      <h3 class="section-title">漏洞描述</h3>
      <div v-if="descriptionIsHtml" class="rich-content" v-html="ticket.description" />
      <p v-else class="pre-wrap">{{ ticket.description || '—' }}</p>
    </section>

    <section class="section">
      <h3 class="section-title">payload</h3>
      <div v-if="payloadIsHtml" class="rich-content" v-html="ticket.payload" />
      <pre v-else class="payload mono">{{ ticket.payload || '—' }}</pre>
    </section>

    <section class="section">
      <h3 class="section-title">触发条件</h3>
      <div v-if="triggerIsHtml" class="rich-content" v-html="ticket.trigger_condition" />
      <p v-else-if="ticket.trigger_condition" class="pre-wrap">{{ ticket.trigger_condition }}</p>
      <p v-else class="empty">—</p>
    </section>

    <section class="section">
      <h3 class="section-title">复现步骤</h3>
      <div class="steps rich-content" v-html="stepsHtml"></div>
      <p v-if="!stepsHtml" class="empty">—</p>
    </section>

    <section class="section">
      <h3 class="section-title">修复建议</h3>
      <div v-if="fixIsHtml" class="rich-content" v-html="ticket.fix_suggestion" />
      <p v-else-if="ticket.fix_suggestion" class="pre-wrap">{{ ticket.fix_suggestion }}</p>
      <p v-else class="empty">—</p>
    </section>

    <div v-if="canEdit || canRemove" class="actions">
      <el-button v-if="canEdit" type="primary" @click="$emit('edit')">编辑</el-button>
      <el-button v-if="canRemove" type="danger" @click="$emit('remove')">删除</el-button>
    </div>
  </div>
</template>

<style scoped>
.vector-line {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  word-break: break-all;
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.head h2 {
  margin: 0;
  min-width: 0;
}
.seq {
  margin-right: 6px;
}
.badges {
  display: flex;
  gap: 8px;
}

/* 小节：标题带渐变竖条（与页面标题母题一致），字号压过正文形成层级 */
.section {
  margin-top: 24px;
}
.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 10px;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.3px;
  color: var(--vf-ink);
}
.section-title::before {
  content: '';
  flex: none;
  width: 4px;
  height: 15px;
  border-radius: 2px;
  background: linear-gradient(180deg, #6366f1, #4f46e5);
}

.pre-wrap {
  white-space: pre-wrap;
  word-break: break-word;
  margin: 0;
}
/* meta 原样渲染：保留首尾空格与换行，等宽字体便于核对版本号格式 */
.verbatim {
  white-space: pre-wrap;
  word-break: break-all;
}
.payload {
  background: #0f172a;
  color: #e2e8f0;
  font-family: ui-monospace, Consolas, monospace;
  font-size: 12.5px;
  border-radius: 8px;
  padding: 10px 12px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
  margin: 0;
}
.steps :deep(img) {
  max-width: 100%;
  border-radius: 4px;
}
.empty {
  color: #909399;
  margin: 0;
}
.actions {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid var(--vf-line-soft);
}
</style>
