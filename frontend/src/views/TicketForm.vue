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
import { createTemplate, listTemplates, type TemplateItem } from '@/api/templates'
import RichEditor from '@/components/RichEditor.vue'
import CvssSelector from '@/components/CvssSelector.vue'
import MetaFields from '@/components/MetaFields.vue'
import { useSession } from '@/stores/session'
import { emptyMeta, validateMeta, type TicketMeta } from '@/utils/meta'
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
  trigger_condition: '',
  payload: '',
  steps_html: '',
  fix_suggestion: '',
})
const submitting = ref(false)
const loaded = ref(false)
// meta 五字段（002）：编辑存量单时为 null → 以空表单补填
const meta = ref<TicketMeta>(emptyMeta())
const legacyNoMeta = ref(false)
const metaFieldsRef = ref<InstanceType<typeof MetaFields> | null>(null)

// ---- 模板（US2）：套用 = 前端取值填充；另存 = POST；编辑模式隐藏 ----
const templates = ref<TemplateItem[]>([])
const savingTemplate = ref(false)
const saveDialogVisible = ref(false)
const saveTemplateName = ref('')

async function loadTemplates() {
  try {
    templates.value = await listTemplates(projectId)
  } catch {
    templates.value = [] // 模板加载失败不阻塞提单
  }
}

function applyTemplate(id: string) {
  const t = templates.value.find((x) => x.id === id)
  if (!t) return
  meta.value = { ...t.meta } // 覆盖五字段，仍可继续修改
  ElMessage.success(`已套用模板「${t.name}」`)
}

async function saveAsTemplate() {
  const errors = metaFieldsRef.value?.validate() ?? validateMeta(meta.value)
  if (errors.length > 0) {
    ElMessage.warning('当前 meta 未填写完整，无法另存为模板')
    return
  }
  if (!saveTemplateName.value.trim()) {
    ElMessage.warning('请输入模板名称')
    return
  }
  savingTemplate.value = true
  try {
    await createTemplate(projectId, {
      name: saveTemplateName.value.trim(),
      meta: { ...meta.value },
    })
    ElMessage.success('模板已保存')
    saveDialogVisible.value = false
    saveTemplateName.value = ''
    await loadTemplates()
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    savingTemplate.value = false
  }
}

function templateLabel(t: TemplateItem): string {
  if (t.is_mine) return t.name
  const src =
    t.scope === 'project'
      ? '项目'
      : `共享·${t.created_by.display_name}`
  return `${t.name}（${src}）`
}

onMounted(async () => {
  if (!isEdit.value) {
    void loadTemplates()
  }
  if (isEdit.value) {
    try {
      const t = await getTicket(ticketId!)
      form.value = {
        target: t.target ?? '',
        title: t.title,
        cvss_vector: t.cvss_vector,
        description: t.description ?? '',
        location: t.location ?? '',
        trigger_condition: t.trigger_condition ?? '',
        payload: t.payload ?? '',
        steps_html: t.steps_html ?? '',
        fix_suggestion: t.fix_suggestion ?? '',
      }
      legacyNoMeta.value = t.meta == null
      meta.value = t.meta ? { ...t.meta } : emptyMeta()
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
  const metaErrors = metaFieldsRef.value?.validate() ?? validateMeta(meta.value)
  if (metaErrors.length > 0) {
    ElMessage.warning(metaErrors[0])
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
      trigger_condition: form.value.trigger_condition,
      payload: form.value.payload,
      steps_html: form.value.steps_html,
      fix_suggestion: form.value.fix_suggestion,
      meta: { ...meta.value }, // 原样提交：不 trim、不转大小写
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
      <div class="meta-block">
        <div class="meta-block-head">
          <h3 class="meta-block-title">meta 信息</h3>
          <span v-if="isEdit && legacyNoMeta" class="legacy-hint">
            该工单创建于 meta 功能上线前（未填写），保存后将补填
          </span>
          <div v-if="!isEdit" class="meta-actions">
            <el-select
              :model-value="''"
              placeholder="套用模板…"
              class="tpl-select"
              @change="applyTemplate"
            >
              <el-option
                v-for="t in templates"
                :key="t.id"
                :value="t.id"
                :label="templateLabel(t)"
              />
            </el-select>
            <el-button link type="primary" @click="saveDialogVisible = true">
              另存为模板
            </el-button>
          </div>
        </div>
        <MetaFields ref="metaFieldsRef" v-model="meta" />
      </div>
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
      <el-form-item label="触发条件">
        <RichEditor
          v-model="form.trigger_condition"
          :project-id="projectId"
          :min-height="90"
        />
        <p class="hint">触发漏洞的前提条件，如：需登录后台 / 特定配置开启</p>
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
      <el-form-item label="修复建议">
        <RichEditor
          v-model="form.fix_suggestion"
          :project-id="projectId"
          :min-height="120"
        />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '提交工单' }}
        </el-button>
        <el-button @click="router.push(`/projects/${projectId}`)">取消</el-button>
      </el-form-item>
    </el-form>

    <el-dialog v-model="saveDialogVisible" title="另存为模板" width="480px">
      <el-form label-width="90px">
        <el-form-item label="模板名称" required>
          <el-input
            v-model="saveTemplateName"
            maxlength="100"
            placeholder="如：ZXEDM iEMS 标准模板"
          />
        </el-form-item>
        <el-form-item label="模板内容">
          <div class="tpl-preview">
            <p>测评类型：{{ meta.type === 'assessment' ? '安全评估' : meta.type === 'pentest' ? '渗透测试' : '—' }}</p>
            <p>产品名称：{{ meta.product || '—' }}</p>
            <p>发现研发版本：{{ meta.version || '—' }}</p>
            <p>产品SSG：{{ meta.product_ssg || '—' }}</p>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="saveDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingTemplate" @click="saveAsTemplate">
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page-nav {
  margin-bottom: 8px;
}
.meta-block {
  padding: 12px 16px 0;
  margin-bottom: 18px;
  border: 1px solid var(--vf-line-soft, #e2e8f0);
  border-radius: 8px;
  background: var(--vf-bg-soft, #f8fafc);
}
.meta-block-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.meta-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
}
.tpl-select {
  width: 200px;
}
.tpl-preview {
  color: var(--vf-text-2, #475569);
  font-size: 13px;
  line-height: 1.7;
  margin: 0;
}
.tpl-preview p {
  margin: 0;
  word-break: break-all;
}
.meta-block-title {
  margin: 0 0 10px;
  font-size: 15px;
  font-weight: 600;
  color: var(--vf-ink, #0f172a);
}
.legacy-hint {
  color: #b45309;
  font-size: 12px;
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
