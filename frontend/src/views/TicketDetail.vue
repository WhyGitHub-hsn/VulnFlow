<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { deleteTicket, getTicket, type Ticket } from '@/api/tickets'
import { useSession } from '@/stores/session'
import TicketView from '@/components/TicketView.vue'

const route = useRoute()
const router = useRouter()
const session = useSession()
const ticket = ref<Ticket | null>(null)
const ticketId = route.params.id as string

onMounted(async () => {
  ticket.value = await getTicket(ticketId)
})

async function remove() {
  await ElMessageBox.confirm(
    `删除工单 ${ticket.value!.seq_label}「${ticket.value!.title}」？编号不会回收。`,
    '删除工单',
    { type: 'warning' },
  )
  await deleteTicket(ticketId)
  ElMessage.success('已删除')
  const projectId = ticket.value!.project_id
  router.push(`/projects/${projectId}`)
}
</script>

<template>
  <div class="page">
    <TicketView
      v-if="ticket"
      :ticket="ticket"
      :editable="session.principal === 'key'"
      @edit="router.push(`/projects/${ticket!.project_id}/tickets/${ticketId}/edit`)"
      @remove="remove"
    />
  </div>
</template>
