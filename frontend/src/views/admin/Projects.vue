<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { archiveProject, createProject, deleteProject, listProjects } from '@/api/admin'
import type { Project } from '@/api/client'
import { confirmAction, promptAction } from '@/utils/confirm'

const router = useRouter()
const projects = ref<Project[]>([])
const dialogVisible = ref(false)
const form = ref({ name: '', remark: '' })
const saving = ref(false)
const loading = ref(false)

async function reload() {
  loading.value = true
  try {
    projects.value = await listProjects()
  } catch (e) {
    ElMessage.error((e as Error).message || '项目列表加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(reload)

async function submit() {
  if (!form.value.name.trim()) {
    ElMessage.warning('项目名称必填')
    return
  }
  saving.value = true
  try {
    const created = await createProject({
      name: form.value.name.trim(),
      remark: form.value.remark || undefined,
    })
    dialogVisible.value = false
    form.value = { name: '', remark: '' }
    ElMessage.success('项目创建成功，正在进入项目页签发 key')
    router.push(`/admin/projects/${created.id}`)
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    saving.value = false
  }
}

const statusText = (s: string) =>
  ({ active: '进行中', archived: '已归档', deleted: '已删除' })[s] ?? s

async function toggleArchive(p: Project) {
  const archive = p.status === 'active'
  const ok = await confirmAction(
    archive ? `归档后所有 key 对「${p.name}」的授权将失效，确认归档？` : `恢复项目「${p.name}」？`,
    '确认操作',
  )
  if (!ok) return
  await archiveProject(p.id, archive)
  ElMessage.success(archive ? '已归档' : '已恢复')
  await reload()
}

async function remove(p: Project) {
  const value = await promptAction(
    `此操作将删除项目及其入口（工单数据保留），请输入项目名称「${p.name}」以确认：`,
    '删除项目（高危操作）',
    { type: 'error', inputPattern: new RegExp(`^${p.name}$`), inputErrorMessage: '项目名称不匹配' },
  )
  if (value === null) return
  try {
    await deleteProject(p.id)
  } catch (e) {
    ElMessage.error((e as Error).message)
    return
  }
  ElMessage.success('已删除')
  await reload()
}
</script>

<template>
  <div class="page">
    <div class="toolbar">
      <h2>项目列表</h2>
      <el-button type="primary" @click="dialogVisible = true">新建项目</el-button>
    </div>

    <el-table v-loading="loading" :data="projects" border>
      <el-table-column prop="name" label="项目名称" min-width="180" />
      <el-table-column prop="remark" label="备注" min-width="160" show-overflow-tooltip />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
            {{ statusText(row.status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="ticket_count" label="工单数" width="90" />
      <el-table-column prop="active_key_count" label="有效 key" width="100" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <div class="row-actions">
            <el-button link type="primary" @click="$router.push(`/admin/projects/${row.id}`)">
              管理
            </el-button>
            <el-button link @click="$router.push(`/admin/projects/${row.id}/tickets`)">
              工单汇总
            </el-button>
            <el-button link type="warning" @click="toggleArchive(row)">
              {{ row.status === 'active' ? '归档' : '恢复' }}
            </el-button>
            <el-button link type="danger" @click="remove(row)">删除</el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="新建项目" width="440px">
      <el-form label-width="80px">
        <el-form-item label="项目名称" required>
          <el-input v-model="form.name" maxlength="200" placeholder="如：某系统渗透测试" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可选" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* 操作栏：四个 link 按钮固定单行，间距用 padding 控制（覆盖默认 sibling margin） */
.row-actions {
  display: flex;
  align-items: center;
  white-space: nowrap;
}

.row-actions .el-button {
  margin-left: 0;
  padding: 0 6px;
}

.row-actions .el-button:first-child {
  padding-left: 0;
}
</style>
