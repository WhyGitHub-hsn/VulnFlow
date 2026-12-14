<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import {
  adjustGrant,
  archiveProject,
  getProject,
  issueKey,
  listProjects,
  projectKeys,
  revokeKey,
} from '@/api/admin'
import type { KeyCreated, KeyItem, Project } from '@/api/client'

const route = useRoute()
const projectId = route.params.id as string

const project = ref<Project | null>(null)
const keys = ref<KeyItem[]>([])
const allProjects = ref<Project[]>([])

const issueVisible = ref(false)
const issueForm = ref({ display_name: '', expires_days: 7, extraIds: [] as string[] })
const issuing = ref(false)
const created = ref<KeyCreated | null>(null)

const grantDialog = ref(false)
const grantKey = ref<KeyItem | null>(null)
const grantTargets = ref<string[]>([])

const statusText = (s: string) =>
  ({ active: '有效', revoked: '已吊销', expired: '已过期' })[s] ?? s
const statusType = (s: string) =>
  ({ active: 'success', revoked: 'danger', expired: 'warning' })[s] ?? 'info'

const otherProjects = computed(() =>
  allProjects.value.filter((p) => p.id !== projectId && p.status === 'active'),
)

async function reload() {
  project.value = await getProject(projectId)
  keys.value = await projectKeys(projectId)
}

onMounted(async () => {
  allProjects.value = await listProjects()
  await reload()
})

async function submitIssue() {
  if (!issueForm.value.display_name.trim()) {
    ElMessage.warning('请填写测试人员姓名')
    return
  }
  issuing.value = true
  try {
    created.value = await issueKey(projectId, {
      display_name: issueForm.value.display_name.trim(),
      expires_days: issueForm.value.expires_days,
      extra_project_ids: issueForm.value.extraIds,
    })
    issueVisible.value = false
    issueForm.value = { display_name: '', expires_days: 7, extraIds: [] }
    await reload()
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    issuing.value = false
  }
}

async function copy(text: string) {
  await navigator.clipboard.writeText(text)
  ElMessage.success('已复制')
}

function closeCreated() {
  created.value = null
}

function openGrant(k: KeyItem) {
  grantKey.value = k
  grantTargets.value = [...k.project_ids]
  grantDialog.value = true
}

async function saveGrants() {
  if (!grantKey.value) return
  const target = grantKey.value
  const current = target.project_ids
  const next = grantTargets.value
  try {
    for (const pid of current) {
      if (!next.includes(pid)) await adjustGrant(target.id, pid, 'revoke')
    }
    for (const pid of next) {
      if (!current.includes(pid)) await adjustGrant(target.id, pid, 'grant')
    }
    grantDialog.value = false
    ElMessage.success('授权已更新')
    await reload()
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}

async function revoke(k: KeyItem) {
  await ElMessageBox.confirm(
    `吊销后「${k.display_name}」的所有项目授权与会话立即失效，确认吊销？`,
    '吊销 key',
    { type: 'warning' },
  )
  await revokeKey(k.id)
  ElMessage.success('已吊销')
  await reload()
}

async function toggleArchive() {
  const p = project.value!
  const archive = p.status === 'active'
  await ElMessageBox.confirm(
    archive ? `归档后所有 key 对「${p.name}」的授权将失效，确认归档？` : `恢复项目？`,
    '确认操作',
    { type: 'warning' },
  )
  await archiveProject(p.id, archive)
  await reload()
}
</script>

<template>
  <div class="page" v-if="project">
    <div class="toolbar">
      <div>
        <h2 style="display: inline">{{ project.name }}</h2>
        <el-tag
          :type="project.status === 'active' ? 'success' : 'info'"
          size="small"
          style="margin-left: 8px"
        >
          {{ project.status === 'active' ? '进行中' : project.status === 'archived' ? '已归档' : '已删除' }}
        </el-tag>
        <span class="remark">{{ project.remark }}</span>
      </div>
      <el-space>
        <el-button @click="$router.push(`/admin/projects/${projectId}/tickets`)">工单汇总</el-button>
        <el-button type="warning" @click="toggleArchive">
          {{ project.status === 'active' ? '归档项目' : '恢复项目' }}
        </el-button>
        <el-button type="primary" :disabled="project.status !== 'active'" @click="issueVisible = true">
          签发临时 key
        </el-button>
      </el-space>
    </div>

    <el-table :data="keys" border>
      <el-table-column prop="display_name" label="测试人员姓名" min-width="140" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="到期时间" min-width="170">
        <template #default="{ row }">{{ new Date(row.expires_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="授权项目数" width="110">
        <template #default="{ row }">{{ row.project_ids.length }}</template>
      </el-table-column>
      <el-table-column label="操作" width="200">
        <template #default="{ row }">
          <el-button link type="primary" :disabled="row.status !== 'active'" @click="openGrant(row)">
            调整授权
          </el-button>
          <el-button link type="danger" :disabled="row.status === 'revoked'" @click="revoke(row)">
            吊销
          </el-button>
        </template>
      </el-table-column>
      <template #empty>还没有签发过 key，点击右上角「签发临时 key」</template>
    </el-table>

    <!-- 签发表单 -->
    <el-dialog v-model="issueVisible" title="签发临时 key" width="520px">
      <el-form label-width="120px">
        <el-form-item label="测试人员姓名" required>
          <el-input v-model="issueForm.display_name" maxlength="100" placeholder="如：张三" />
        </el-form-item>
        <el-form-item label="有效期（天）">
          <el-input-number v-model="issueForm.expires_days" :min="1" :max="365" />
        </el-form-item>
        <el-form-item label="同时授权其他项目">
          <el-checkbox-group v-model="issueForm.extraIds">
            <el-checkbox v-for="p in otherProjects" :key="p.id" :value="p.id" :label="p.name" />
          </el-checkbox-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="issueVisible = false">取消</el-button>
        <el-button type="primary" :loading="issuing" @click="submitIssue">签发</el-button>
      </template>
    </el-dialog>

    <!-- 一次性展示明文 -->
    <el-dialog :model-value="!!created" title="key 签发成功" width="560px" :close-on-click-modal="false" @close="closeCreated">
      <template v-if="created">
        <el-alert
          type="warning"
          :closable="false"
          title="key 明文与登录链接仅本次展示，关闭后无法找回；请立即复制发给测试人员"
        />
        <el-descriptions :column="1" border style="margin-top: 12px">
          <el-descriptions-item label="测试人员">{{ created.display_name }}</el-descriptions-item>
          <el-descriptions-item label="有效期至">
            {{ new Date(created.expires_at).toLocaleString('zh-CN') }}
          </el-descriptions-item>
          <el-descriptions-item label="登录链接">
            <div class="one-line">
              <span class="mono url">{{ created.login_url }}</span>
              <el-button size="small" type="primary" @click="copy(created.login_url)">复制</el-button>
            </div>
          </el-descriptions-item>
          <el-descriptions-item label="key 明文">
            <div class="one-line">
              <span class="mono url">{{ created.plaintext_key }}</span>
              <el-button size="small" @click="copy(created.plaintext_key)">复制</el-button>
            </div>
          </el-descriptions-item>
        </el-descriptions>
      </template>
      <template #footer>
        <el-button type="primary" @click="closeCreated">我已保存，关闭</el-button>
      </template>
    </el-dialog>

    <!-- 授权调整 -->
    <el-dialog v-model="grantDialog" title="调整授权项目" width="480px">
      <p class="hint">勾选该 key 可提单的项目（至少保留一个）：</p>
      <el-checkbox-group v-model="grantTargets">
        <div v-for="p in allProjects.filter((x) => x.status === 'active')" :key="p.id">
          <el-checkbox :value="p.id" :label="p.name" />
        </div>
      </el-checkbox-group>
      <template #footer>
        <el-button @click="grantDialog = false">取消</el-button>
        <el-button type="primary" :disabled="grantTargets.length === 0" @click="saveGrants">
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.remark {
  color: #909399;
  font-size: 13px;
  margin-left: 10px;
}
.one-line {
  display: flex;
  align-items: center;
  gap: 8px;
  justify-content: space-between;
}
.url {
  word-break: break-all;
  font-size: 12px;
}
.hint {
  color: #909399;
  font-size: 13px;
}
</style>
