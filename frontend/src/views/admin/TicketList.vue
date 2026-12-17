<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getProject } from '@/api/admin'
import { adminListTickets, deleteTicket } from '@/api/tickets'
import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'
import { confirmAction } from '@/utils/confirm'
import {
  filterTickets,
  isFilteringTickets,
  parseTicketFilters,
  ticketFiltersToQuery,
} from '@/utils/ticketFilters'
import type { Project } from '@/api/client'
import type { Ticket } from '@/api/tickets'

const route = useRoute()
const router = useRouter()
const projectId = route.params.projectId as string
const tickets = ref<Ticket[]>([])
const project = ref<Project | null>(null)
const loading = ref(false)
const keyword = ref('')
const severityFilter = ref<Severity | null>(null)
const dateRange = ref<[string, string] | null>(null)

const severities = Object.keys(SEVERITY_ZH) as Severity[]

// 筛选状态与 URL query 双向同步（详情页翻页依赖同一上下文）
const initial = parseTicketFilters(route.query)
keyword.value = initial.keyword
severityFilter.value = initial.severity
dateRange.value =
  initial.dateStart && initial.dateEnd ? [initial.dateStart, initial.dateEnd] : null

const currentFilters = computed(() => ({
  keyword: keyword.value,
  severity: severityFilter.value,
  dateStart: dateRange.value?.[0] ?? null,
  dateEnd: dateRange.value?.[1] ?? null,
}))

watch(currentFilters, (f) => {
  router.replace({ path: route.path, query: ticketFiltersToQuery(f) })
})

const textOf = (t: Ticket) =>
  `${t.seq_label} ${t.title} ${t.target ?? ''} ${t.created_by?.display_name ?? ''}`

const filtered = computed(() => filterTickets(tickets.value, currentFilters.value, textOf))

const emptyText = computed(() =>
  tickets.value.length === 0 ? '项目下还没有工单' : '没有符合筛选条件的工单',
)

const isFiltering = computed(() => isFilteringTickets(currentFilters.value))

async function remove(t: Ticket) {
  const ok = await confirmAction(
    `管理员删除工单 ${t.seq_label}「${t.title}」（提交人：${t.created_by?.display_name ?? '—'}）？编号不会回收。`,
    '删除工单',
  )
  if (!ok) return
  try {
    await deleteTicket(t.id)
    ElMessage.success('已删除')
    await reloadList()
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}

async function reloadList() {
  loading.value = true
  try {
    tickets.value = await adminListTickets(projectId)
  } catch (e) {
    ElMessage.error((e as Error).message || '工单汇总加载失败')
  } finally {
    loading.value = false
  }
}

function viewTicket(id: string) {
  router.push({ path: `/admin/tickets/${id}`, query: ticketFiltersToQuery(currentFilters.value) })
}

onMounted(async () => {
  await reloadList()
  try {
    project.value = await getProject(projectId)
  } catch {
    /* 项目名仅供标题展示，失败不阻塞 */
  }
})
</script>

<template>
  <div class="page">
    <div class="page-nav">
      <el-button link @click="$router.push(`/admin/projects/${projectId}`)">
        ← 返回项目「{{ project?.name ?? '…' }}」
      </el-button>
      <el-button link @click="$router.push('/admin/projects')">← 返回项目列表</el-button>
    </div>
    <h2>项目工单汇总（全部测试人员）</h2>
    <p class="hint">跨人员的重复漏洞请人工比对处理，系统不做自动去重。</p>

    <div class="filters">
      <el-input
        v-model="keyword"
        clearable
        :prefix-icon="Search"
        placeholder="搜索编号 / 标题 / 目标 / 提交人"
        style="width: 260px"
      />
      <el-select
        v-model="severityFilter"
        clearable
        placeholder="风险等级"
        style="width: 130px"
      >
        <el-option v-for="s in severities" :key="s" :value="s" :label="SEVERITY_ZH[s]" />
      </el-select>
      <el-date-picker
        v-model="dateRange"
        type="daterange"
        value-format="YYYY-MM-DD"
        range-separator="至"
        start-placeholder="提交开始日期"
        end-placeholder="结束日期"
        style="width: 260px"
      />
      <span v-if="isFiltering" class="count">筛出 {{ filtered.length }} / {{ tickets.length }} 条</span>
    </div>

    <el-table v-loading="loading" :data="filtered" border>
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
      <el-table-column label="操作" width="120">
        <template #default="{ row }">
          <el-button link type="primary" @click="viewTicket(row.id)">详情</el-button>
          <el-button link type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>{{ emptyText }}</template>
    </el-table>
  </div>
</template>

<style scoped>
.page-nav {
  margin-bottom: 8px;
  display: flex;
  gap: 4px;
}
.hint {
  color: var(--vf-text-2);
  font-size: 13px;
}
.filters {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 12px 0;
  flex-wrap: wrap;
}
.count {
  color: var(--vf-text-2);
  font-size: 12px;
}
</style>
