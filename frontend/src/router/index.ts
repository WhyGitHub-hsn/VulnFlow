import { createRouter, createWebHistory } from 'vue-router'

import { useSession } from '@/stores/session'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/Home.vue') },
    { path: '/login', name: 'login', component: () => import('@/views/Login.vue') },
    { path: '/select', name: 'select', component: () => import('@/views/ProjectSelect.vue') },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: () => import('@/views/admin/Dashboard.vue'),
    },
    {
      path: '/admin/dashboard',
      redirect: '/dashboard',
    },
    {
      path: '/admin/projects',
      name: 'admin-projects',
      component: () => import('@/views/admin/Projects.vue'),
    },
    {
      path: '/admin/projects/:id',
      name: 'admin-project-detail',
      component: () => import('@/views/admin/ProjectDetail.vue'),
    },
    {
      path: '/admin/keys',
      name: 'admin-keys',
      component: () => import('@/views/admin/Keys.vue'),
    },
    {
      path: '/admin/projects/:projectId/tickets',
      name: 'admin-tickets',
      component: () => import('@/views/admin/TicketList.vue'),
    },
    {
      path: '/admin/tickets/:id',
      name: 'admin-ticket-detail',
      component: () => import('@/views/admin/TicketDetail.vue'),
    },
    {
      path: '/projects/:projectId',
      name: 'my-tickets',
      component: () => import('@/views/MyTickets.vue'),
    },
    {
      path: '/projects/:projectId/templates',
      name: 'templates',
      component: () => import('@/views/Templates.vue'),
    },
    {
      path: '/projects/:projectId/new',
      name: 'ticket-new',
      component: () => import('@/views/TicketForm.vue'),
    },
    {
      path: '/projects/:projectId/tickets/:id/edit',
      name: 'ticket-edit',
      component: () => import('@/views/TicketForm.vue'),
    },
    {
      path: '/tickets/:id',
      name: 'ticket-detail',
      component: () => import('@/views/TicketDetail.vue'),
    },
  ],
})

router.beforeEach(async (to) => {
  const session = useSession()
  if (!session.loaded) {
    await session.fetchMe()
  }
  if (to.name === 'login') {
    if (session.principal === 'admin') return { name: 'admin-projects' }
    if (session.principal === 'key') return session.homeRoute()
    return true
  }
  if (!session.principal) {
    return { name: 'login' }
  }
  if (to.path.startsWith('/admin') && session.principal !== 'admin') {
    return session.homeRoute()
  }
  if (to.name === 'select' && session.principal !== 'key') {
    return session.homeRoute()
  }
  return true
})

export default router
