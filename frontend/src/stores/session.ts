import { defineStore } from 'pinia'

import { api, type ProjectBrief } from '@/api/client'
import { adminLogin as apiAdminLogin, keyLogin, logout as apiLogout } from '@/api/auth'
import { normalizeLevel, type OperationLevel } from '@/utils/permissions'

export const useSession = defineStore('session', {
  state: () => ({
    principal: null as null | 'admin' | 'key',
    displayName: '',
    projects: [] as ProjectBrief[],
    redirectProjectId: null as string | null,
    loaded: false,
  }),
  actions: {
    homeRoute(): { name: string; params?: Record<string, string> } {
      if (this.principal === 'admin') return { name: 'admin-projects' }
      if (this.principal === 'key') {
        if (this.redirectProjectId) {
          return { name: 'my-tickets', params: { projectId: this.redirectProjectId } }
        }
        return { name: 'select' }
      }
      return { name: 'login' }
    },
    /** 当前 key 在指定项目内的操作授权级别（edit_delete / edit / view） */
    levelOf(projectId: string | undefined | null): OperationLevel {
      if (this.principal !== 'key' || !projectId) return 'edit_delete'
      const p = this.projects.find((x) => x.id === projectId)
      return normalizeLevel(p?.operation_level)
    },
    reset() {
      this.principal = null
      this.displayName = ''
      this.projects = []
      this.redirectProjectId = null
    },
    async fetchMe(): Promise<void> {
      try {
        const me = await api<{
          principal: 'admin' | 'key'
          display_name: string
          projects: ProjectBrief[]
          redirect_project_id?: string | null
        }>('/api/auth/me')
        this.principal = me.principal
        this.displayName = me.display_name
        this.projects = me.projects ?? []
        this.redirectProjectId = me.redirect_project_id ?? null
      } catch {
        this.reset()
      } finally {
        this.loaded = true
      }
    },
    async adminLogin(username: string, password: string): Promise<void> {
      await apiAdminLogin(username, password)
      await this.fetchMe()
    },
    async keyLogin(key: string): Promise<{ redirect: string | null }> {
      const result = await keyLogin(key)
      this.principal = 'key'
      this.displayName = result.display_name
      this.projects = result.projects ?? []
      this.redirectProjectId = result.redirect_project_id ?? null
      this.loaded = true
      return { redirect: result.redirect_project_id ?? null }
    },
    async logout(): Promise<void> {
      try {
        await apiLogout()
      } finally {
        this.reset()
      }
    },
  },
})
