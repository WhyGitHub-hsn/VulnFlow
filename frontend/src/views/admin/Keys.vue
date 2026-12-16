<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { Hide, View } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'

import { adjustGrant, deleteKeyRecord, issueKey, listKeys, listProjects, revealKey, revokeKey } from '@/api/admin'
import type { KeyCreated, KeyItem, Project } from '@/api/client'
import { confirmAction } from '@/utils/confirm'
import { copyText } from '@/utils/clipboard'
import {
  OP_LEVELS,
  OP_LEVEL_ZH,
  normalizeLevel,
  type OperationLevel,
} from '@/utils/permissions'

const keys = ref<KeyItem[]>([])
const projects = ref<Project[]>([])
const statusFilter = ref<string | null>(null)
const projectFilter = ref<string | null>(null)
const loading = ref(false)

/** 眼睛展开完整明文（管理员回查接口解密）；明文按 id 缓存避免重复请求 */
const revealed = ref<Map<string, string>>(new Map())
const revealing = ref<Set<string>>(new Set())

async function toggleReveal(row: KeyItem) {
  const next = new Map(revealed.value)
  if (next.has(row.id)) {
    next.delete(row.id)
    revealed.value = next
    return
  }
  if (revealing.value.has(row.id)) return
  revealing.value = new Set(revealing.value).add(row.id)
  try {
    const { key } = await revealKey(row.id)
    next.set(row.id, key)
    revealed.value = next
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    const s = new Set(revealing.value)
    s.delete(row.id)
    revealing.value = s
  }
}

function keyDisplay(row: KeyItem): string {
  const plain = revealed.value.get(row.id)
  if (plain) return plain
  if (!row.key_masked) return 'vf_********'
  return 'vf_••••••••'
}

/** 是否可回查：脱敏功能上线后签发的 key 都有 key_masked */
const canReveal = (row: KeyItem) => !!row.key_masked

const statusText = (s: string) => ({ active: '有效', revoked: '已吊销', expired: '已过期' })[s] ?? s
const statusType = (s: string) =>
  ({ active: 'success', revoked: 'danger', expired: 'warning' })[s] ?? 'info'

const activeProjects = computed(() => projects.value.filter((p) => p.status === 'active'))
const projectNameMap = computed(() => {
  const m = new Map<string, string>()
  for (const p of projects.value) m.set(p.id, p.name)
  return m
})

function projectNames(key: KeyItem): string[] {
  return key.project_ids.map((id) => projectNameMap.value.get(id) ?? '未知项目')
}

/** 标签名：非默认级别附加操作授权后缀 */
function grantTagLabel(key: KeyItem, projectId: string): string {
  const name = projectNameMap.value.get(projectId) ?? '未知项目'
  const level = key.project_grants?.find((g) => g.project_id === projectId)?.operation_level
  const norm = normalizeLevel(level)
  return norm === 'edit_delete' ? name : `${name} · ${OP_LEVEL_ZH[norm]}`
}

async function reload() {
  loading.value = true
  try {
    keys.value = await listKeys({
      status: statusFilter.value ?? undefined,
      project_id: projectFilter.value ?? undefined,
    })
  } catch (e) {
    ElMessage.error((e as Error).message || 'key 列表加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    projects.value = await listProjects()
  } catch (e) {
    ElMessage.error((e as Error).message || '项目列表加载失败')
  }
  await reload()
})

/* ---------------- 签发 ---------------- */

const issueVisible = ref(false)
const issueForm = ref({
  display_name: '',
  expires_days: 7,
  projectIds: [] as string[],
  level: 'edit_delete' as OperationLevel,
})
const issuing = ref(false)
const created = ref<KeyCreated | null>(null)

async function submitIssue() {
  if (!issueForm.value.display_name.trim()) {
    ElMessage.warning('请填写测试人员姓名')
    return
  }
  if (issueForm.value.projectIds.length === 0) {
    ElMessage.warning('请至少勾选一个授权项目')
    return
  }
  issuing.value = true
  try {
    // 签发接口以路径上的项目为主授权，其余作为附加授权传入
    const [primary, ...extra] = issueForm.value.projectIds
    created.value = await issueKey(primary, {
      display_name: issueForm.value.display_name.trim(),
      expires_days: issueForm.value.expires_days,
      extra_project_ids: extra,
      grants: issueForm.value.projectIds.map((pid) => ({
        project_id: pid,
        operation_level: issueForm.value.level,
      })),
    })
    issueVisible.value = false
    issueForm.value = { display_name: '', expires_days: 7, projectIds: [], level: 'edit_delete' }
    await reload()
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    issuing.value = false
  }
}

async function copy(text: string) {
  const ok = await copyText(text)
  if (ok) ElMessage.success('已复制')
  else ElMessage.error('复制失败，请手动选择复制')
}

function closeCreated() {
  created.value = null
}

/* ---------------- 调整授权 / 吊销 ---------------- */

const grantDialog = ref(false)
const grantKey = ref<KeyItem | null>(null)
/** 每个项目的目标状态：'' 不授权，否则为操作授权级别 */
const grantLevels = ref<Record<string, string>>({})
const savingGrants = ref(false)

function openGrant(k: KeyItem) {
  grantKey.value = k
  const current: Record<string, string> = {}
  for (const pid of k.project_ids) {
    current[pid] = normalizeLevel(
      k.project_grants?.find((g) => g.project_id === pid)?.operation_level,
    )
  }
  grantLevels.value = current
  grantDialog.value = true
}

async function saveGrants() {
  const target = grantKey.value
  if (!target) return
  if (!Object.values(grantLevels.value).some((v) => v)) {
    ElMessage.warning('至少保留一个授权项目')
    return
  }
  savingGrants.value = true
  const oldLevels: Record<string, string> = {}
  for (const pid of target.project_ids) {
    oldLevels[pid] = normalizeLevel(
      target.project_grants?.find((g) => g.project_id === pid)?.operation_level,
    )
  }
  try {
    for (const pid of Object.keys(grantLevels.value)) {
      const nextLevel = grantLevels.value[pid]
      const had = oldLevels[pid]
      if (!nextLevel && had) {
        await adjustGrant(target.id, pid, 'revoke')
      } else if (nextLevel && !had) {
        await adjustGrant(target.id, pid, 'grant', nextLevel)
      } else if (nextLevel && had && nextLevel !== had) {
        await adjustGrant(target.id, pid, 'set_level', nextLevel)
      }
    }
    grantDialog.value = false
    ElMessage.success('授权已更新')
    await reload()
  } catch (e) {
    ElMessage.error((e as Error).message)
    await reload()
  } finally {
    savingGrants.value = false
  }
}

async function revoke(k: KeyItem) {
  const ok = await confirmAction(
    `吊销后「${k.display_name}」的所有项目授权与会话立即失效，确认吊销？`,
    '吊销 key',
  )
  if (!ok) return
  await revokeKey(k.id)
  ElMessage.success('已吊销')
  await reload()
}

/** 删除记录（软删）：仅已吊销/已过期的死条目可删 */
async function removeRecord(k: KeyItem) {
  const ok = await confirmAction(
    `删除「${k.display_name}」的 key 记录（${statusText(k.status)}）？仅从列表移除，其历史工单的提交人显示不受影响。`,
    '删除 key 记录',
  )
  if (!ok) return
  try {
    await deleteKeyRecord(k.id)
    ElMessage.success('记录已删除')
    await reload()
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}
</script>

<template>
  <div class="page">
    <div class="toolbar">
      <h2>密钥管理</h2>
      <el-button type="primary" @click="issueVisible = true">签发新 key</el-button>
    </div>
    <p class="hint">key 是测试人员的免密登录凭证：签发时选定授权项目，明文与登录链接仅展示一次；吊销立即全项目失效。</p>

    <div class="filters">
      <el-form inline>
        <el-form-item label="状态">
          <el-select
            v-model="statusFilter"
            clearable
            placeholder="全部"
            style="width: 120px"
            @change="reload"
          >
            <el-option label="有效" value="active" />
            <el-option label="已吊销" value="revoked" />
            <el-option label="已过期" value="expired" />
          </el-select>
        </el-form-item>
        <el-form-item label="授权项目">
          <el-select
            v-model="projectFilter"
            clearable
            filterable
            placeholder="全部"
            style="width: 220px"
            @change="reload"
          >
            <el-option v-for="p in projects" :key="p.id" :value="p.id" :label="p.name" />
          </el-select>
        </el-form-item>
      </el-form>
    </div>

    <el-table v-loading="loading" :data="keys" border>
      <el-table-column prop="display_name" label="测试人员姓名" min-width="110" />
      <el-table-column label="key" min-width="240">
        <template #default="{ row }">
          <span class="key-cell">
            <span class="mono key-text">{{ keyDisplay(row) }}</span>
            <el-tooltip
              :content="
                row.key_masked
                  ? '点击回查完整 key（管理员权限，服务端解密）'
                  : '该 key 签发于回查功能上线前，明文无法还原'
              "
              placement="top"
            >
              <span>
                <el-button
                  link
                  size="small"
                  :disabled="!canReveal(row)"
                  :loading="revealing.has(row.id)"
                  :aria-label="revealed.has(row.id) ? '收起 key' : '查看完整 key'"
                  @click="toggleReveal(row)"
                >
                  <el-icon v-if="!revealing.has(row.id)">
                    <Hide v-if="revealed.has(row.id)" /><View v-else />
                  </el-icon>
                </el-button>
              </span>
            </el-tooltip>
            <el-button
              v-if="revealed.has(row.id)"
              link
              size="small"
              type="primary"
              @click="copy(revealed.get(row.id)!)"
            >
              复制
            </el-button>
          </span>
        </template>
      </el-table-column>
      <el-table-column label="授权项目" min-width="240">
        <template #default="{ row }">
          <el-space wrap size="small">
            <el-tag
              v-for="pid in row.project_ids.slice(0, 3)"
              :key="pid"
              size="small"
              effect="plain"
            >
              {{ grantTagLabel(row, pid) }}
            </el-tag>
            <el-tooltip
              v-if="row.project_ids.length > 3"
              :content="row.project_ids.slice(3).map((pid: string) => grantTagLabel(row, pid)).join('、')"
              placement="top"
            >
              <el-tag size="small" type="info">+{{ row.project_ids.length - 3 }}</el-tag>
            </el-tooltip>
          </el-space>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" min-width="170">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="到期时间" min-width="170">
        <template #default="{ row }">{{ new Date(row.expires_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="230" fixed="right">
        <template #default="{ row }">
          <el-button
            link
            type="primary"
            :disabled="row.status !== 'active'"
            @click="openGrant(row)"
          >
            调整授权
          </el-button>
          <el-button link type="danger" :disabled="row.status === 'revoked'" @click="revoke(row)">
            吊销
          </el-button>
          <el-button
            v-if="row.status === 'revoked' || row.status === 'expired'"
            link
            type="danger"
            @click="removeRecord(row)"
          >
            删除记录
          </el-button>
        </template>
      </el-table-column>
      <template #empty>还没有签发过 key，点击右上角「签发新 key」</template>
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
        <el-form-item label="授权项目" required>
          <el-checkbox-group v-model="issueForm.projectIds">
            <div v-for="p in activeProjects" :key="p.id">
              <el-checkbox :value="p.id" :label="p.name" />
            </div>
          </el-checkbox-group>
          <p v-if="activeProjects.length === 0" class="hint">暂无进行中的项目，请先创建项目再签发</p>
        </el-form-item>
        <el-form-item label="操作授权">
          <el-radio-group v-model="issueForm.level">
            <el-radio-button v-for="lv in OP_LEVELS" :key="lv" :value="lv">
              {{ OP_LEVEL_ZH[lv] }}
            </el-radio-button>
          </el-radio-group>
          <p class="hint">
            对所有勾选项目生效；编辑和删除=可提单/编辑/删除本人工单，仅编辑=不可删除，仅浏览=只读。签发后可在列表「调整授权」按项目单独修改。
          </p>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="issueVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="issuing"
          :disabled="activeProjects.length === 0"
          @click="submitIssue"
        >
          签发
        </el-button>
      </template>
    </el-dialog>

    <!-- 一次性展示明文 -->
    <el-dialog
      :model-value="!!created"
      title="key 签发成功"
      width="560px"
      :close-on-click-modal="false"
      @close="closeCreated"
    >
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

    <!-- 调整授权：项目授权 + 操作授权两级 -->
    <el-dialog v-model="grantDialog" title="调整授权" width="540px">
      <p class="hint">
        为「{{ grantKey?.display_name }}」设置各项目的项目授权与操作授权（至少保留一个授权项目）：
      </p>
      <div class="grant-rows">
        <div v-for="p in activeProjects" :key="p.id" class="grant-row">
          <span class="grant-name" :title="p.name">{{ p.name }}</span>
          <el-select
            v-model="grantLevels[p.id]"
            placeholder="不授权"
            style="width: 200px"
            clearable
          >
            <el-option
              v-for="lv in OP_LEVELS"
              :key="lv"
              :value="lv"
              :label="OP_LEVEL_ZH[lv]"
            />
          </el-select>
        </div>
      </div>
      <template #footer>
        <el-button @click="grantDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingGrants" @click="saveGrants">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.key-cell {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.key-text {
  font-size: 12px;
  color: var(--vf-text);
  letter-spacing: 0.3px;
}
.hint {
  color: var(--vf-text-2);
  font-size: 13px;
}
.grant-rows {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 320px;
  overflow-y: auto;
  padding-right: 4px;
}
.grant-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.grant-name {
  font-size: 13px;
  color: var(--vf-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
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
</style>
