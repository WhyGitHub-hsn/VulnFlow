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
import RichEditor from '@/components/RichEditor.vue'
import CvssSelector from '@/components/CvssSelector.vue'
import { useSession } from '@/stores/session'
import { canEdit } from '@/utils/permissions'

const route = useRoute()
const router = useRouter()
const session = useSession()
const projectId = route.params.projectId as string
const ticketId = route.params.id as string | undefined
const isEdit = computed(() => route.name === 'ticket-edit' && !!ticketId)

// 仅浏览权限：不允许进入提单/编辑页
if (session.principal === 'key' && !canEdit(session.levelOf(projectId))) {
  ElMessage.warning('当前 key 对该项目为仅浏览权限，不能提交或编辑工单')
  void router.replace(`/projects/${projectId}`)
}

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
    try {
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
    } catch (e) {
      ElMessage.error((e as Error).message || '工单加载失败')
      router.replace(`/projects/${projectId}`)
      return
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
    // 用 replace 替换表单页：浏览器「返回」直接回到工单列表，不会再回到已提交的表单
    router.replace(`/tickets/${saved.id}`)
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="page" v-if="loaded">
    <div class="page-nav">
      <el-button link @click="router.push(`/projects/${projectId}`)">
        ← 返回我的工单
      </el-button>
    </div>
    <h2>{{ isEdit ? '编辑工单' : '提交漏洞工单' }}</h2>
    <el-form label-width="110px" class="ticket-form">
      <el-form-item label="被测目标">
        <el-input
          v-model="form.target"
          placeholder="URL / IP / 域名，如 http://10.0.0.8/admin"
        />
      </el-form-item>
      <el-form-item label="漏洞标题" required>
        <el-input v-model="form.title" maxlength="300" placeholder="一句话概括漏洞，如：后台登录接口存在弱口令" />
      </el-form-item>
      <el-form-item label="CVSS 3.1" required>
        <CvssSelector v-model="form.cvss_vector" />
      </el-form-item>
      <el-form-item label="漏洞描述">
        <RichEditor
          v-model="form.description"
          :project-id="projectId"
          :min-height="150"
        />
      </el-form-item>
      <el-form-item label="漏洞位置">
        <RichEditor
          v-model="form.location"
          :project-id="projectId"
          :min-height="90"
        />
      </el-form-item>
      <el-form-item label="payload">
        <RichEditor
          v-model="form.payload"
          :project-id="projectId"
          :min-height="150"
        />
      </el-form-item>
      <el-form-item label="复现步骤">
        <RichEditor
          v-model="form.steps_html"
          :project-id="projectId"
          :min-height="220"
        />
        <p class="hint">支持文字与截图混排：可直接 Ctrl+V 粘贴截图；代码块内按 Ctrl+Enter 退出</p>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '提交工单' }}
        </el-button>
        <el-button @click="router.push(`/projects/${projectId}`)">取消</el-button>
      </el-form-item>
    </el-form>
  </div>
</template>

<style scoped>
.page-nav {
  margin-bottom: 8px;
}
.ticket-form :deep(.el-form-item) {
  align-items: flex-start;
}
.ticket-form :deep(.el-form-item__content) {
  flex: 1;
  min-width: 0;
}
.hint {
  color: var(--vf-text-2, #64748b);
  font-size: 12px;
  width: 100%;
  margin: 6px 0 0;
}
</style>
