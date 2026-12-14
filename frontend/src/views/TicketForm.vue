<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  createTicket,
  getTicket,
  updateTicket,
  type TicketPayload,
} from '@/api/tickets'
import StepsEditor from '@/components/StepsEditor.vue'
import CvssSelector from '@/components/CvssSelector.vue'

const route = useRoute()
const router = useRouter()
const projectId = route.params.projectId as string
const ticketId = route.params.id as string | undefined
const isEdit = computed(() => route.name === 'ticket-edit' && !!ticketId)

const form = ref({
  target: '',
  title: '',
  cvss_vector: '',
  description: '',
  location: '',
  payload: '',
  steps_html: '',
})
const submitting = ref(false)
const loaded = ref(false)

onMounted(async () => {
  if (isEdit.value) {
    const t = await getTicket(ticketId!)
    form.value = {
      target: t.target ?? '',
      title: t.title,
      cvss_vector: t.cvss_vector,
      description: t.description ?? '',
      location: t.location ?? '',
      payload: t.payload ?? '',
      steps_html: t.steps_html ?? '',
    }
  }
  loaded.value = true
})

async function submit() {
  if (!form.value.title.trim()) {
    ElMessage.warning('漏洞标题不能为空')
    return
  }
  if (!form.value.cvss_vector) {
    ElMessage.warning('请完成 CVSS 3.1 向量选择（8 个度量项）')
    return
  }
  submitting.value = true
  try {
    const payload: TicketPayload = {
      target: form.value.target,
      title: form.value.title.trim(),
      cvss_vector: form.value.cvss_vector,
      description: form.value.description,
      location: form.value.location,
      payload: form.value.payload,
      steps_html: form.value.steps_html,
    }
    const saved = isEdit.value
      ? await updateTicket(ticketId!, payload)
      : await createTicket(projectId, payload)
    ElMessage.success(isEdit.value ? '修改已保存' : `提交成功：${saved.seq_label}`)
    router.push(`/tickets/${saved.id}`)
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="page" v-if="loaded">
    <h2>{{ isEdit ? '编辑工单' : '提交漏洞工单' }}</h2>
    <el-form label-width="100px" style="max-width: 860px">
      <el-form-item label="被测目标">
        <el-input v-model="form.target" placeholder="URL / IP / 域名，如 http://10.0.0.8/admin" />
      </el-form-item>
      <el-form-item label="漏洞标题" required>
        <el-input v-model="form.title" maxlength="300" placeholder="一句话概括漏洞，如：后台登录接口存在弱口令" />
      </el-form-item>
      <el-form-item label="CVSS 3.1" required>
        <CvssSelector v-model="form.cvss_vector" />
      </el-form-item>
      <el-form-item label="漏洞描述">
        <el-input v-model="form.description" type="textarea" :rows="4" placeholder="漏洞成因与危害说明" />
      </el-form-item>
      <el-form-item label="漏洞位置">
        <el-input v-model="form.location" placeholder="具体到 URL / 接口 / 参数" />
      </el-form-item>
      <el-form-item label="payload">
        <el-input
          v-model="form.payload"
          type="textarea"
          :rows="4"
          class="mono"
          placeholder="原始 payload（按原文保存与展示）"
        />
      </el-form-item>
      <el-form-item label="复现步骤">
        <StepsEditor v-model="form.steps_html" :project-id="projectId" />
        <p class="hint">支持文字与截图混排：可直接 Ctrl+V 粘贴截图，或点击编辑器中「插图」上传（png/jpg/webp/gif，单张 ≤5MB）</p>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '提交工单' }}
        </el-button>
        <el-button @click="router.back()">取消</el-button>
      </el-form-item>
    </el-form>
  </div>
</template>

<style scoped>
.mono :deep(textarea) {
  font-family: ui-monospace, Consolas, monospace;
}
.hint {
  color: #909399;
  font-size: 12px;
  width: 100%;
}
</style>
