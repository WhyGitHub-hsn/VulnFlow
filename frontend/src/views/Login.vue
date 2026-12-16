<script setup lang="ts">
import { ElMessage, type InputInstance } from 'element-plus'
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
const keyInputRef = ref<InputInstance | null>(null)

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
  } else {
    keyInputRef.value?.focus()
  }
})
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-head">
        <span class="login-logo">V</span>
        <h2>VulnFlow</h2>
        <p class="login-sub">漏洞提单平台</p>
      </div>
      <el-tabs v-model="activeTab" stretch>
        <el-tab-pane label="测试人员（key 登录）" name="key">
          <el-form @submit.prevent="submitKey">
            <el-form-item label="临时 key">
              <el-input
                ref="keyInputRef"
                v-model="keyValue"
                size="large"
                placeholder="粘贴管理员发放的 key（vf_ 开头）"
                class="mono"
              />
            </el-form-item>
            <el-button
              type="primary"
              size="large"
              :loading="loading"
              native-type="submit"
              style="width: 100%"
            >
              登录
            </el-button>
            <p class="tip">没有 key？请联系项目管理员获取登录链接。</p>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="管理员登录" name="admin">
          <el-form @submit.prevent="submitAdmin">
            <el-form-item label="用户名">
              <el-input v-model="username" size="large" autocomplete="username" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="password"
                size="large"
                type="password"
                autocomplete="current-password"
                show-password
              />
            </el-form-item>
            <el-button
              type="primary"
              size="large"
              :loading="loading"
              native-type="submit"
              style="width: 100%"
            >
              登录
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </div>
    <p class="login-foot">内部测试交付协作 · 数据请勿外传</p>
  </div>
</template>

<style scoped>
.login-page {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 40px);
  margin: -20px;
  padding: 40px 16px;
  background:
    radial-gradient(900px 420px at 12% 0%, rgba(79, 70, 229, 0.4), transparent 60%),
    radial-gradient(820px 460px at 88% 100%, rgba(30, 64, 175, 0.32), transparent 60%),
    linear-gradient(160deg, #0f172a 0%, #17233d 55%, #1e1b4b 100%);
}
.login-card {
  width: 440px;
  max-width: 100%;
  background: #fff;
  border-radius: 16px;
  padding: 36px 36px 26px;
  box-shadow: 0 24px 64px rgba(2, 6, 23, 0.45);
}
.login-head {
  text-align: center;
  margin-bottom: 14px;
}
.login-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: linear-gradient(135deg, #6366f1, #4f46e5);
  color: #fff;
  font-size: 20px;
  font-weight: 700;
  box-shadow: 0 8px 20px rgba(79, 70, 229, 0.4);
  user-select: none;
}
.login-head h2 {
  margin: 14px 0 2px;
  font-size: 20px;
  letter-spacing: 0.5px;
  color: var(--vf-ink);
}
.login-sub {
  margin: 0;
  color: var(--vf-text-2);
  font-size: 13px;
}
.tip {
  color: var(--vf-text-2);
  font-size: 12px;
  text-align: left;
  margin: 14px 0 0;
}
.login-foot {
  margin-top: 24px;
  color: rgba(255, 255, 255, 0.45);
  font-size: 12px;
  letter-spacing: 2px;
}
.mono :deep(input) {
  font-family: ui-monospace, Consolas, monospace;
}
</style>
