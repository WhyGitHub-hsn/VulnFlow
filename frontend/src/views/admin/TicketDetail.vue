<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { getTicket, type Ticket } from '@/api/tickets'
import TicketView from '@/components/TicketView.vue'

const route = useRoute()
const ticketId = route.params.id as string
const ticket = ref<Ticket | null>(null)

onMounted(async () => {
  ticket.value = await getTicket(ticketId)
})
</script>

<template>
  <div class="page">
    <el-button link @click="$router.push(`/admin/projects/${ticket?.project_id}/tickets`)">
      ← 返回工单汇总
    </el-button>
    <TicketView v-if="ticket" :ticket="ticket" :show-submitter="true" class="view" />
  </div>
</template>

<style scoped>
.view {
  margin-top: 10px;
}
</style>
