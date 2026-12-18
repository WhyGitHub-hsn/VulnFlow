<script setup lang="ts">
/** 项目模板管理页（002 research D-9）：管理员与测试人员双角色复用。

能力按 is_mine/角色动态显隐，服务端仍权威校验；管理员视角首版（US3）+
测试人员视角（US4）共用本页。
 */
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  createTemplate,
  deleteTemplate,
  listTemplates,
  updateTemplate,
  type TemplateItem,
} from '@/api/templates'
import MetaFields from '@/components/MetaFields.vue'
import { useSession } from '@/stores/session'
import { emptyMeta, META_TYPE_ZH, type TicketMeta } from '@/utils/meta'

const route = useRoute()
const router = useRouter()
const session = useSession()
const projectId = route.params.projectId as string

const rows = ref<TemplateItem[]>([])
const loaded = ref(false)

// ---- 新建（管理员项目级 / key 个人）----
const createVisible = ref(false)
const createName = ref('')
const createMeta = ref<TicketMeta>(emptyMeta())
const createFieldsRef = ref<InstanceType<typeof MetaFields> | null>(null)
const creating = ref(false)

// ---- 编辑（属主）----
const editVisible = ref(false)
const editing = ref<TemplateItem | null>(null)
const editName = ref('')
const editMeta = ref<TicketMeta>(emptyMeta())
const editFieldsRef = ref<InstanceType<typeof MetaFields> | null>(null)
const saving = ref(false)

async function load() {
  try {
    rows.value = await listTemplates(projectId)
  } catch (e) {
    ElMessage.error((e as Error).message || '模板加载失败')
  } finally {
    loaded.value = true
  }
}

function scopeLabel(t: TemplateItem): string {
  if (t.scope === 'project') return '项目级'
  return t.shared ? '已共享' : '私有'
}

function openCreate() {
  createName.value = ''
  createMeta.value = emptyMeta()
  createVisible.value = true
}

async function submitCreate() {
  const errors = createFieldsRef.value?.validate() ?? []
  if (errors.length > 0) {
    ElMessage.warning(errors[0])
    return
  }
  if (!createName.value.trim()) {
    ElMessage.warning('请输入模板名称')
    return
  }
  creating.value = true
  try {
    await createTemplate(projectId, {
      name: createName.value.trim(),
      meta: { ...createMeta.value },
    })
    ElMessage.success('模板已创建')
    createVisible.value = false
    await load()
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    creating.value = false
  }
}

function openEdit(t: TemplateItem) {
  editing.value = t
  editName.value = t.name
  editMeta.value = { ...t.meta }
  editVisible.value = true
}

async function submitEdit() {
  if (!editing.value) return
  const errors = editFieldsRef.value?.validate() ?? []
  if (errors.length > 0) {
    ElMessage.warning(errors[0])
    return
  }
  if (!editName.value.trim()) {
    ElMessage.warning('请输入模板名称')
    return
  }
  saving.value = true
  try {
    await updateTemplate(editing.value.id, {
      name: editName.value.trim(),
      meta: { ...editMeta.value },
    })
    ElMessage.success('模板已更新')
    editVisible.value = false
    await load()
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    saving.value = false
  }
}

async function toggleShared(t: TemplateItem, shared: boolean) {
  try {
    await updateTemplate(t.id, { shared })
    t.shared = shared
    ElMessage.success(shared ? '已共享给本项目测试人员' : '已取消共享')
  } catch (e) {
    ElMessage.error((e as Error).message)
    await load() // 失败时回滚显示
  }
}

async function confirmRemove(t: TemplateItem) {
  try {
    await ElMessageBox.confirm(`确定删除模板「${t.name}」？已提交工单不受影响`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await deleteTemplate(t.id)
    ElMessage.success('模板已删除')
    await load()
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}

onMounted(load)
</script>

<template>
  <div class="page" v-if="loaded">
    <div class="page-nav">
      <el-button
        link
        @click="
          session.principal === 'admin'
            ? router.push(`/admin/projects/${projectId}`)
            : router.push(`/projects/${projectId}`)
        "
      >
        ← 返回
      </el-button>
    </div>
    <div class="head">
      <h2>模板管理</h2>
      <el-button type="primary" @click="openCreate">新建模板</el-button>
    </div>
    <p class="hint">
      管理员创建的项目级模板对项目全部测试人员可用；测试人员可将个人模板共享给同项目成员。
      仅创建者可编辑，删除需创建者或管理员权限。
    </p>

    <el-table :data="rows" style="width: 100%">
      <el-table-column prop="name" label="名称" min-width="160" show-overflow-tooltip />
      <el-table-column label="类型" width="90">
        <template #default="{ row }">
          <el-tag :type="row.scope === 'project' ? 'warning' : 'info'" effect="plain">
            {{ scopeLabel(row) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建者" width="110">
        <template #default="{ row }">{{ row.created_by.display_name }}</template>
      </el-table-column>
      <el-table-column label="测评类型" width="100">
        <template #default="{ row }">{{ META_TYPE_ZH[row.meta.type] ?? row.meta.type }}</template>
      </el-table-column>
      <el-table-column label="产品名称 / 版本" min-width="220">
        <template #default="{ row }">
          <span class="mono tpl-meta">{{ row.meta.product }} · {{ row.meta.version }}</span>
        </template>
      </el-table-column>
      <el-table-column label="产品SSG" min-width="140">
        <template #default="{ row }">
          <span class="mono tpl-meta">{{ row.meta.product_ssg }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="230" fixed="right">
        <template #default="{ row }">
          <template v-if="row.is_mine">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-switch
              v-if="row.scope === 'personal'"
              :model-value="row.shared"
              inline-prompt
              active-text="共享"
              inactive-text="私有"
              @change="(v: unknown) => toggleShared(row, Boolean(v))"
            />
          </template>
          <el-button v-if="row.can_delete" link type="danger" @click="confirmRemove(row)">
            删除
          </el-button>
          <span v-if="!row.is_mine && !row.can_delete" class="readonly-hint">只读</span>
        </template>
      </el-table-column>
      <template #empty>暂无模板，点击右上角「新建模板」创建</template>
    </el-table>

    <el-dialog v-model="createVisible" title="新建模板" width="520px">
      <el-form label-width="110px">
        <el-form-item label="模板名称" required>
          <el-input v-model="createName" maxlength="100" placeholder="如：ZXEDM iEMS 标准模板" />
        </el-form-item>
      </el-form>
      <MetaFields ref="createFieldsRef" v-model="createMeta" />
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editVisible" title="编辑模板" width="520px">
      <el-form label-width="110px">
        <el-form-item label="模板名称" required>
          <el-input v-model="editName" maxlength="100" />
        </el-form-item>
      </el-form>
      <MetaFields ref="editFieldsRef" v-model="editMeta" />
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.head h2 {
  margin: 0;
}
.hint {
  color: var(--vf-text-2, #64748b);
  font-size: 12.5px;
  margin: 0 0 14px;
}
.mono {
  font-family: ui-monospace, Consolas, monospace;
}
.tpl-meta {
  font-size: 12.5px;
  word-break: break-all;
}
.readonly-hint {
  color: #94a3b8;
  font-size: 12px;
}
</style>
