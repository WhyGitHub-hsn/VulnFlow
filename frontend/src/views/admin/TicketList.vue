<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { adminListTickets } from '@/api/tickets'
import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'
import type { Ticket } from '@/api/tickets'

const route = useRoute()
const projectId = route.params.projectId as string
const tickets = ref<Ticket[]>([])

onMounted(async () => {
  tickets.value = await adminListTickets(projectId)
})
</script>

<template>
  <div class="page">
    <h2>项目工单汇总（全部测试人员）</h2>
    <p class="hint">跨人员的重复漏洞请人工比对处理，系统不做自动去重。</p>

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
      <el-table-column label="提交人" width="110">
        <template #default="{ row }">{{ row.created_by?.display_name }}</template>
      </el-table-column>
      <el-table-column prop="target" label="被测目标" min-width="140" show-overflow-tooltip />
      <el-table-column label="提交时间" width="170">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="80">
        <template #default="{ row }">
          <el-button
            link
            type="primary"
            @click="$router.push(`/admin/tickets/${row.id}`)"
          >
            详情
          </el-button>
        </template>
      </el-table-column>
      <template #empty>项目下还没有工单</template>
    </el-table>
  </div>
</template>

<style scoped>
.hint {
  color: #909399;
  font-size: 13px;
}
</style>
