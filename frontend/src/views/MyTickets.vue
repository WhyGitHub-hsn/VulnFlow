<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { deleteTicket, listMyTickets } from '@/api/tickets'
import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'
import type { Ticket } from '@/api/tickets'

const route = useRoute()
const projectId = route.params.projectId as string
const tickets = ref<Ticket[]>([])

async function reload() {
  tickets.value = await listMyTickets(projectId)
}

onMounted(reload)

async function remove(t: Ticket) {
  await ElMessageBox.confirm(`删除工单 ${t.seq_label}「${t.title}」？编号不会回收。`, '删除工单', {
    type: 'warning',
  })
  await deleteTicket(t.id)
  ElMessage.success('已删除')
  await reload()
}
</script>

<template>
  <div class="page">
    <div class="toolbar">
      <h2>我的工单</h2>
      <el-button type="primary" @click="$router.push(`/projects/${projectId}/new`)">
        提交新漏洞
      </el-button>
    </div>
    <p class="hint">此处仅显示你本人提交的工单；不同测试人员之间相互隔离。</p>

    <el-table :data="tickets" border>
      <el-table-column label="编号" width="80">
        <template #default="{ row }">{{ row.seq_label }}</template>
      </el-table-column>
      <el-table-column prop="title" label="漏洞标题" min-width="220" show-overflow-tooltip />
      <el-table-column label="风险等级" width="100">
        <template #default="{ row }">
          <el-tag :type="SEVERITY_TAG[row.severity as Severity]" size="small">
            {{ SEVERITY_ZH[row.severity as Severity] }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="CVSS" width="80">
        <template #default="{ row }">{{ Number(row.cvss_score).toFixed(1) }}</template>
      </el-table-column>
      <el-table-column prop="target" label="被测目标" min-width="150" show-overflow-tooltip />
      <el-table-column label="提交时间" width="170">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="190">
        <template #default="{ row }">
          <el-button link type="primary" @click="$router.push(`/tickets/${row.id}`)">查看</el-button>
          <el-button
            link
            @click="$router.push(`/projects/${projectId}/tickets/${row.id}/edit`)"
          >
            编辑
          </el-button>
          <el-button link type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>还没有提交过漏洞，点击右上角开始提单</template>
    </el-table>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.hint {
  color: #909399;
  font-size: 13px;
}
</style>
