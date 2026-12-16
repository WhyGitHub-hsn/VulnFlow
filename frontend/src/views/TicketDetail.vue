<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { deleteTicket, getTicket, type Ticket } from '@/api/tickets'
import { useSession } from '@/stores/session'
import { canDelete, canEdit } from '@/utils/permissions'
import { confirmAction } from '@/utils/confirm'
import TicketView from '@/components/TicketView.vue'

const route = useRoute()
const router = useRouter()
const session = useSession()
const ticket = ref<Ticket | null>(null)
const ticketId = route.params.id as string
const loading = ref(true)

/** 管理员可删任意工单；测试人员按本人操作授权级别 */
const canRemoveNow = computed(() => {
  if (!ticket.value) return false
  if (session.principal === 'admin') return true
  return canDelete(session.levelOf(ticket.value.project_id))
})

onMounted(async () => {
  try {
    ticket.value = await getTicket(ticketId)
  } catch (e) {
    ElMessage.error((e as Error).message || '工单加载失败')
  } finally {
    loading.value = false
  }
})

async function remove() {
  const t = ticket.value!
  const ok = await confirmAction(
    `删除工单 ${t.seq_label}「${t.title}」？编号不会回收。`,
    '删除工单',
  )
  if (!ok) return
  await deleteTicket(ticketId)
  ElMessage.success('已删除')
  router.push(`/projects/${t.project_id}`)
}
</script>

<template>
  <div class="page">
    <div class="page-nav">
      <el-button
        link
        :disabled="!ticket"
        @click="ticket && router.push(`/projects/${ticket.project_id}`)"
      >
        ← 返回我的工单
      </el-button>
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
}
.skeleton {
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 14px;
  padding: 24px 28px;
}
</style>
