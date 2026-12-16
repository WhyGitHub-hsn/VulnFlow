<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { deleteTicket, listMyTickets } from '@/api/tickets'
import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'
import { useSession } from '@/stores/session'
import { canDelete, canEdit } from '@/utils/permissions'
import { confirmAction } from '@/utils/confirm'
import type { Ticket } from '@/api/tickets'

const route = useRoute()
const session = useSession()
const projectId = route.params.projectId as string
const tickets = ref<Ticket[]>([])
const loading = ref(false)
const keyword = ref('')
const severityFilter = ref<Severity | null>(null)

/** 当前 key 在本项目的操作授权级别，决定可见操作 */
const level = computed(() => session.levelOf(projectId))
const mayEdit = computed(() => canEdit(level.value))
const mayDelete = computed(() => canDelete(level.value))

const severities = Object.keys(SEVERITY_ZH) as Severity[]

const filtered = computed(() =>
  tickets.value.filter((t) => {
    if (severityFilter.value && t.severity !== severityFilter.value) return false
    const kw = keyword.value.trim().toLowerCase()
    if (!kw) return true
    return `${t.title} ${t.target ?? ''}`.toLowerCase().includes(kw)
  }),
)

const emptyText = computed(() =>
  tickets.value.length === 0
    ? '还没有提交过漏洞，点击右上角开始提单'
    : '没有符合筛选条件的工单',
)

const isFiltering = computed(() => !!keyword.value.trim() || !!severityFilter.value)

async function reload() {
  loading.value = true
  try {
    tickets.value = await listMyTickets(projectId)
  } catch (e) {
    ElMessage.error((e as Error).message || '工单列表加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(reload)

async function remove(t: Ticket) {
  const ok = await confirmAction(
    `删除工单 ${t.seq_label}「${t.title}」？编号不会回收。`,
    '删除工单',
  )
  if (!ok) return
  await deleteTicket(t.id)
  ElMessage.success('已删除')
  await reload()
}
</script>

<template>
  <div class="page">
    <div class="toolbar">
      <h2>我的工单</h2>
      <el-space>
        <el-button
          v-if="session.projects.length > 1"
          @click="$router.push('/select')"
        >
          切换项目
        </el-button>
        <el-button
          v-if="mayEdit"
          type="primary"
          @click="$router.push(`/projects/${projectId}/new`)"
        >
          提交新漏洞
        </el-button>
      </el-space>
    </div>
    <p class="hint">
      此处仅显示你本人提交的工单；不同测试人员之间相互隔离。<template v-if="!mayEdit">当前 key 为<b>仅浏览</b>权限。</template><template v-else-if="!mayDelete">当前 key 为<b>仅编辑</b>权限（不可删除工单）。</template>
    </p>

    <div class="filters">
      <el-input
        v-model="keyword"
        clearable
        :prefix-icon="Search"
        placeholder="搜索标题 / 被测目标"
        style="width: 240px"
      />
      <el-select
        v-model="severityFilter"
        clearable
        placeholder="风险等级"
        style="width: 130px"
      >
        <el-option v-for="s in severities" :key="s" :value="s" :label="SEVERITY_ZH[s]" />
      </el-select>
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
      <el-table-column prop="target" label="被测目标" min-width="150" show-overflow-tooltip />
      <el-table-column label="提交时间" width="170">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="190">
        <template #default="{ row }">
          <el-button link type="primary" @click="$router.push(`/tickets/${row.id}`)">查看</el-button>
          <el-button
            v-if="mayEdit"
            link
            @click="$router.push(`/projects/${projectId}/tickets/${row.id}/edit`)"
          >
            编辑
          </el-button>
          <el-button v-if="mayDelete" link type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>{{ emptyText }}</template>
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
  color: var(--vf-text-2);
  font-size: 13px;
}
.filters {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 12px 0;
}
.count {
  color: var(--vf-text-2);
  font-size: 12px;
}
</style>
