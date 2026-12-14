<script setup lang="ts">
import { useSession } from '@/stores/session'
import { useRouter } from 'vue-router'

const session = useSession()
const router = useRouter()

async function handleLogout() {
  await session.logout()
  router.push('/login')
}
</script>

<template>
  <el-container class="app-shell">
    <el-header v-if="session.loaded && session.principal" class="app-header">
      <div class="brand">VulnFlow · 漏洞提单平台</div>
      <div class="whoami">
        <el-tag :type="session.principal === 'admin' ? 'danger' : 'success'" size="small">
          {{ session.principal === 'admin' ? '管理员' : '测试人员' }}
        </el-tag>
        <span class="name">{{ session.displayName }}</span>
        <el-button link type="primary" @click="handleLogout">退出登录</el-button>
      </div>
    </el-header>
    <el-main>
      <router-view v-if="session.loaded" />
      <div v-else class="loading">加载中…</div>
    </el-main>
  </el-container>
</template>

<style>
body { margin: 0; background: #f5f7fa; }
.app-header {
  display: flex; justify-content: space-between; align-items: center;
  background: #1d2b3a; color: #fff; border-radius: 0 0 8px 8px;
}
.app-header .brand { font-weight: 600; }
.app-header .whoami { display: flex; align-items: center; gap: 10px; }
.app-header .name { font-size: 13px; opacity: .9; }
.app-header .el-button { color: #9ecbff; }
.loading { text-align: center; padding: 80px 0; color: #909399; }
.page { max-width: 1080px; margin: 0 auto; }
.mono { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
</style>
