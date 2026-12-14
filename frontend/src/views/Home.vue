<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'

import { useSession } from '@/stores/session'

const session = useSession()
const router = useRouter()

onMounted(async () => {
  if (!session.loaded) await session.fetchMe()
  router.push(session.homeRoute())
})
</script>

<template>
  <div class="loading">正在进入…</div>
</template>
