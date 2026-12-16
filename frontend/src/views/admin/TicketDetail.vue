<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { getTicket, type Ticket } from '@/api/tickets'
import TicketView from '@/components/TicketView.vue'

const route = useRoute()
const ticketId = route.params.id as string
const ticket = ref<Ticket | null>(null)
const loading = ref(true)

onMounted(async () => {
  try {
    ticket.value = await getTicket(ticketId)
  } catch (e) {
    ElMessage.error((e as Error).message || '工单加载失败')
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="page">
    <div class="page-nav">
      <el-button
        link
        :disabled="!ticket"
        @click="$router.push(`/admin/projects/${ticket?.project_id}/tickets`)"
      >
        ← 返回工单汇总
      </el-button>
    </div>
    <el-skeleton v-if="loading" :rows="8" animated class="skeleton" />
    <TicketView v-else-if="ticket" :ticket="ticket" :show-submitter="true" class="view" />
  </div>
</template>

<style scoped>
.page-nav {
  margin-bottom: 8px;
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
