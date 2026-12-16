<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useSession } from '@/stores/session'

const session = useSession()
const route = useRoute()
const router = useRouter()

/** 测试人员「我的工单」入口：优先当前所在项目，其次登录默认项目，最后第一个授权项目 */
const myTicketsPath = computed(() => {
  if (session.principal !== 'key' || session.projects.length === 0) return null
  const pid =
    (route.params.projectId as string) ||
    session.redirectProjectId ||
    session.projects[0].id
  return `/projects/${pid}`
})

const showProjectSwitch = computed(
  () => session.principal === 'key' && session.projects.length > 1,
)

/** 顶栏导航：平铺链接，窄屏也不折叠进溢出菜单 */
const navItems = computed(() => {
  const items: { path: string; label: string }[] = []
  if (session.principal === 'key') {
    if (myTicketsPath.value) items.push({ path: myTicketsPath.value, label: '我的工单' })
    items.push({ path: '/dashboard', label: '汇总看板' })
    if (showProjectSwitch.value) items.push({ path: '/select', label: '切换项目' })
  } else if (session.principal === 'admin') {
    items.push(
      { path: '/dashboard', label: '汇总看板' },
      { path: '/admin/projects', label: '项目列表' },
      { path: '/admin/keys', label: '密钥管理' },
    )
  }
  return items
})

function goHome() {
  router.push(session.homeRoute())
}

async function handleLogout() {
  await session.logout()
  router.push('/login')
}
</script>

<template>
  <el-container class="app-shell">
    <el-header v-if="session.loaded && session.principal" class="app-header">
      <div class="header-left">
        <div class="brand" title="回到首页" @click="goHome">
          <span class="logo">V</span>
          <span class="brand-text">VulnFlow · 漏洞提单平台</span>
        </div>
        <nav class="nav">
          <RouterLink
            v-for="item in navItems"
            :key="item.path"
            :to="item.path"
            class="nav-link"
            :class="{ active: route.path.startsWith(item.path) }"
          >
            {{ item.label }}
          </RouterLink>
        </nav>
      </div>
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
.app-header {
  display: flex; justify-content: space-between; align-items: center;
  background: linear-gradient(120deg, #0f172a 0%, #1e293b 100%);
  color: #fff; border-radius: 0 0 10px 10px;
  box-shadow: 0 2px 12px rgba(15, 23, 42, 0.18);
  gap: 16px;
}
.header-left { display: flex; align-items: center; min-width: 0; }
.app-header .brand {
  display: inline-flex; align-items: center; gap: 10px;
  font-weight: 600; cursor: pointer; white-space: nowrap;
}
.app-header .brand .logo {
  display: inline-flex; align-items: center; justify-content: center;
  width: 26px; height: 26px; border-radius: 8px;
  background: linear-gradient(135deg, #6366f1, #4f46e5);
  color: #fff; font-size: 14px; font-weight: 700;
  box-shadow: 0 2px 8px rgba(79, 70, 229, 0.45);
  user-select: none;
}
.app-header .brand:hover .brand-text { color: #c7d2fe; }
.app-header .brand-text { transition: color 0.15s; }
@media (max-width: 720px) {
  .app-header .brand-text { display: none; }
}
.app-header .nav {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: 24px;
  flex-wrap: nowrap;
}
.app-header .nav-link {
  color: rgba(255, 255, 255, 0.75);
  text-decoration: none;
  font-size: 14px;
  line-height: 1;
  padding: 8px 12px;
  border-radius: 6px;
  border-bottom: 2px solid transparent;
  white-space: nowrap;
  transition: color 0.15s, background 0.15s;
}
.app-header .nav-link:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.08);
}
.app-header .nav-link.active {
  color: #fff;
  border-bottom-color: #409eff;
  background: rgba(255, 255, 255, 0.06);
}
.app-header .whoami { display: flex; align-items: center; gap: 10px; }
.app-header .name { font-size: 13px; opacity: .9; }
.app-header .el-button { color: #9ecbff; }
.loading { text-align: center; padding: 80px 0; color: #909399; }
.page { max-width: 1080px; margin: 0 auto; }
.mono { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
</style>
