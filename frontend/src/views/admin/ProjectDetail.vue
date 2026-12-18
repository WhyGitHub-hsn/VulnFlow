<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { archiveProject, getProject, listKeys } from '@/api/admin'
import type { KeyItem, Project } from '@/api/client'
import { OP_LEVEL_ZH, normalizeLevel } from '@/utils/permissions'
import { confirmAction } from '@/utils/confirm'

const route = useRoute()
const projectId = route.params.id as string

const project = ref<Project | null>(null)
const grantedKeys = ref<KeyItem[]>([])
const keysLoading = ref(false)

const statusType = (s: string) =>
  ({ active: 'success', revoked: 'danger', expired: 'warning' })[s] ?? 'info'
const statusText = (s: string) =>
  ({ active: '有效', revoked: '已吊销', expired: '已过期' })[s] ?? s

/** 本项目内的操作授权级别文案 */
const levelLabel = (row: KeyItem) =>
  OP_LEVEL_ZH[
    normalizeLevel(row.project_grants?.find((g) => g.project_id === projectId)?.operation_level)
  ]

async function reload() {
  keysLoading.value = true
  try {
    project.value = await getProject(projectId)
    grantedKeys.value = await listKeys({ project_id: projectId })
  } catch (e) {
    ElMessage.error((e as Error).message || '项目信息加载失败')
  } finally {
    keysLoading.value = false
  }
}

onMounted(reload)

async function toggleArchive() {
  const p = project.value!
  const archive = p.status === 'active'
  const ok = await confirmAction(
    archive ? `归档后所有 key 对「${p.name}」的授权将失效，确认归档？` : `恢复项目？`,
    '确认操作',
  )
  if (!ok) return
  await archiveProject(p.id, archive)
  await reload()
}
</script>

<template>
  <div class="page" v-if="project">
    <div class="page-nav">
      <el-button link @click="$router.push('/admin/projects')">← 返回项目列表</el-button>
    </div>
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
        <el-button @click="$router.push(`/projects/${projectId}/templates`)">模板管理</el-button>
        <el-button @click="$router.push(`/admin/projects/${projectId}/tickets`)">工单汇总</el-button>
        <el-button type="warning" @click="toggleArchive">
          {{ project.status === 'active' ? '归档项目' : '恢复项目' }}
        </el-button>
      </el-space>
    </div>

    <!-- 本项目授权的 key（只读）：签发与授权调整统一在「密钥管理」页 -->
    <div class="keys-block">
      <div class="keys-head">
        <h3>本项目授权的 key</h3>
        <el-button link type="primary" @click="$router.push('/admin/keys')">
          前往密钥管理（签发 / 调整授权 / 吊销）→
        </el-button>
      </div>
      <el-table v-loading="keysLoading" :data="grantedKeys" size="small" border>
        <el-table-column prop="display_name" label="测试人员姓名" min-width="130" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="本项目操作授权" width="130">
          <template #default="{ row }">{{ levelLabel(row) }}</template>
        </el-table-column>
        <el-table-column label="授权项目数" width="110">
          <template #default="{ row }">{{ row.project_ids.length }}</template>
        </el-table-column>
        <el-table-column label="到期时间" min-width="170">
          <template #default="{ row }">{{ new Date(row.expires_at).toLocaleString('zh-CN') }}</template>
        </el-table-column>
        <template #empty>还没有 key 被授权到本项目，去「密钥管理」签发</template>
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.page-nav {
  margin-bottom: 8px;
}
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.remark {
  color: var(--vf-text-2);
  font-size: 13px;
  margin-left: 10px;
}
.keys-block {
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 12px;
  padding: 16px 18px;
}
.keys-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.keys-head h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--vf-ink);
}
</style>
