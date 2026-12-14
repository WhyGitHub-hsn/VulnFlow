<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useSession } from '@/stores/session'

const session = useSession()
const route = useRoute()
const router = useRouter()

const activeTab = ref<'key' | 'admin'>('key')
const keyValue = ref('')
const username = ref('')
const password = ref('')
const loading = ref(false)

async function submitKey() {
  if (!keyValue.value.trim()) {
    ElMessage.warning('请输入临时 key')
    return
  }
  loading.value = true
  try {
    const { redirect } = await session.keyLogin(keyValue.value.trim())
    router.push(redirect ? `/projects/${redirect}` : '/select')
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    loading.value = false
  }
}

async function submitAdmin() {
  loading.value = true
  try {
    await session.adminLogin(username.value, password.value)
    router.push('/admin/projects')
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    loading.value = false
  }
}

// 登录链接直达：/login?key=vf_xxx 自动登录（research D-10）
onMounted(() => {
  const fromLink = route.query.key
  if (typeof fromLink === 'string' && fromLink) {
    keyValue.value = fromLink
    activeTab.value = 'key'
    void submitKey()
  }
})
</script>

<template>
  <div class="login-page">
    <el-card class="login-card">
      <h2>VulnFlow · 漏洞提单平台</h2>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="测试人员（key 登录）" name="key">
          <el-form @submit.prevent="submitKey">
            <el-form-item label="临时 key">
              <el-input
                v-model="keyValue"
                placeholder="粘贴管理员发放的 key（vf_ 开头）"
                class="mono"
              />
            </el-form-item>
            <el-button type="primary" :loading="loading" native-type="submit" style="width: 100%">
              登录
            </el-button>
            <p class="tip">没有 key？请联系项目管理员获取登录链接。</p>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="管理员登录" name="admin">
          <el-form @submit.prevent="submitAdmin">
            <el-form-item label="用户名">
              <el-input v-model="username" autocomplete="username" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="password"
                type="password"
                autocomplete="current-password"
                show-password
              />
            </el-form-item>
            <el-button type="primary" :loading="loading" native-type="submit" style="width: 100%">
              登录
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<style scoped>
.login-page {
  display: flex;
  justify-content: center;
  padding-top: 8vh;
}
.login-card {
  width: 420px;
  text-align: center;
}
.login-card h2 {
  margin: 8px 0 16px;
}
.tip {
  color: #909399;
  font-size: 12px;
  text-align: left;
}
.mono :deep(input) {
  font-family: ui-monospace, Consolas, monospace;
}
</style>
