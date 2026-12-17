<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { deleteTicket, getTicket, listMyTickets, type Ticket } from '@/api/tickets'
import { useSession } from '@/stores/session'
import { canDelete, canEdit } from '@/utils/permissions'
import { confirmAction } from '@/utils/confirm'
import { filterTickets, parseTicketFilters } from '@/utils/ticketFilters'
import TicketView from '@/components/TicketView.vue'
import TicketPager from '@/components/TicketPager.vue'

const route = useRoute()
const router = useRouter()
const session = useSession()
const ticketId = computed(() => route.params.id as string)
const ticket = ref<Ticket | null>(null)
const loading = ref(true)

/** 与列表页同一筛选上下文下的相邻工单（顺序=列表顺序，编号倒序） */
const filteredList = ref<Ticket[]>([])
const filters = computed(() => parseTicketFilters(route.query))
const index = computed(() => filteredList.value.findIndex((t) => t.id === ticketId.value))
const prevId = computed(() =>
  index.value > 0 ? filteredList.value[index.value - 1].id : null,
)
const nextId = computed(() =>
  index.value >= 0 && index.value < filteredList.value.length - 1
    ? filteredList.value[index.value + 1].id
    : null,
)

/** 管理员可删任意工单；测试人员按本人操作授权级别 */
const canRemoveNow = computed(() => {
  if (!ticket.value) return false
  if (session.principal === 'admin') return true
  return canDelete(session.levelOf(ticket.value.project_id))
})

async function load() {
  loading.value = true
  try {
    ticket.value = await getTicket(ticketId.value)
    if (session.principal === 'key') {
      const list = await listMyTickets(ticket.value.project_id)
      filteredList.value = filterTickets(list, filters.value, (t) => `${t.title} ${t.target ?? ''}`)
    }
  } catch (e) {
    ticket.value = null
    ElMessage.error((e as Error).message || '工单加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(ticketId, load)

/** 翻页：保留筛选参数，切换后回到页首 */
function go(id: string) {
  router.push({ path: `/tickets/${id}`, query: route.query }).then(() => window.scrollTo({ top: 0 }))
}

/** 返回列表时带上筛选，保持上下文 */
function backToList() {
  if (!ticket.value) return
  router.push({ path: `/projects/${ticket.value.project_id}`, query: route.query })
}

async function remove() {
  const t = ticket.value!
  const ok = await confirmAction(
    `删除工单 ${t.seq_label}「${t.title}」？编号不会回收。`,
    '删除工单',
  )
  if (!ok) return
  await deleteTicket(ticketId.value)
  ElMessage.success('已删除')
  router.push({ path: `/projects/${t.project_id}`, query: route.query })
}
</script>

<template>
  <div class="page">
    <div class="page-nav">
      <el-button link :disabled="!ticket" @click="backToList">← 返回我的工单</el-button>
      <TicketPager
        v-if="session.principal === 'key'"
        :index="index"
        :total="filteredList.length"
        :prev-id="prevId"
        :next-id="nextId"
        @go="go"
      />
    </div>
    <el-skeleton v-if="loading" :rows="8" animated class="skeleton" />
    <TicketView
      v-else-if="ticket"
      :ticket="ticket"
      :can-edit="session.principal === 'key' && canEdit(session.levelOf(ticket.project_id))"
      :can-remove="canRemoveNow"
      @edit="router.push(`/projects/${ticket!.project_id}/tickets/${ticketId}/edit`)"
      @remove="remove"
    />
  </div>
</template>

<style scoped>
.page-nav {
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 24px;
}
.skeleton {
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 14px;
  padding: 24px 28px;
}
</style>
