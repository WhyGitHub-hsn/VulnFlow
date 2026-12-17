<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { adminListTickets, getTicket, type Ticket } from '@/api/tickets'
import { filterTickets, parseTicketFilters } from '@/utils/ticketFilters'
import TicketView from '@/components/TicketView.vue'
import TicketPager from '@/components/TicketPager.vue'

const route = useRoute()
const router = useRouter()
const ticketId = computed(() => route.params.id as string)
const ticket = ref<Ticket | null>(null)
const loading = ref(true)

/** 与工单汇总页同一筛选上下文下的相邻工单 */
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

async function load() {
  loading.value = true
  try {
    ticket.value = await getTicket(ticketId.value)
    const list = await adminListTickets(ticket.value.project_id)
    filteredList.value = filterTickets(
      list,
      filters.value,
      (t) => `${t.seq_label} ${t.title} ${t.target ?? ''} ${t.created_by?.display_name ?? ''}`,
    )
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
  router
    .push({ path: `/admin/tickets/${id}`, query: route.query })
    .then(() => window.scrollTo({ top: 0 }))
}

function backToList() {
  if (!ticket.value) return
  router.push({ path: `/admin/projects/${ticket.value.project_id}/tickets`, query: route.query })
}
</script>

<template>
  <div class="page">
    <div class="page-nav">
      <el-button link :disabled="!ticket" @click="backToList">← 返回工单汇总</el-button>
      <TicketPager
        :index="index"
        :total="filteredList.length"
        :prev-id="prevId"
        :next-id="nextId"
        @go="go"
      />
    </div>
    <el-skeleton v-if="loading" :rows="8" animated class="skeleton" />
    <TicketView v-else-if="ticket" :ticket="ticket" :show-submitter="true" class="view" />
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
.view {
  margin-top: 10px;
}
.skeleton {
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 14px;
  padding: 24px 28px;
  margin-top: 10px;
}
</style>
