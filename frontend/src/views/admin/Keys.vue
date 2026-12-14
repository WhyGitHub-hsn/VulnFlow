<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { listKeys, listProjects } from '@/api/admin'
import type { KeyItem, Project } from '@/api/client'

const keys = ref<KeyItem[]>([])
const projects = ref<Project[]>([])
const statusFilter = ref<string | null>(null)
const projectFilter = ref<string | null>(null)

const statusText = (s: string) => ({ active: '有效', revoked: '已吊销', expired: '已过期' })[s] ?? s
const statusType = (s: string) =>
  ({ active: 'success', revoked: 'danger', expired: 'warning' })[s] ?? 'info'

async function reload() {
  keys.value = await listKeys({
    status: statusFilter.value ?? undefined,
    project_id: projectFilter.value ?? undefined,
  })
}

onMounted(async () => {
  projects.value = await listProjects()
  await reload()
})
</script>

<template>
  <div class="page">
    <h2>全部 key 汇总</h2>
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
      <el-form-item label="所属项目">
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

    <el-table :data="keys" border>
      <el-table-column prop="display_name" label="测试人员姓名" min-width="140" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="授权项目数" width="110">
        <template #default="{ row }">{{ row.project_ids.length }}</template>
      </el-table-column>
      <el-table-column label="创建时间" min-width="170">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="到期时间" min-width="170">
        <template #default="{ row }">{{ new Date(row.expires_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <template #empty>没有符合条件的 key</template>
    </el-table>
  </div>
</template>
