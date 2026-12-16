<script setup lang="ts">
import { useSession } from '@/stores/session'

const session = useSession()
</script>

<template>
  <div class="page">
    <h2>选择项目</h2>
    <p class="hint">你的 key 被授权到以下项目，请选择要进入的项目。</p>
    <el-space wrap size="large">
      <el-card
        v-for="p in session.projects"
        :key="p.id"
        shadow="hover"
        class="project-card"
        @click="$router.push(`/projects/${p.id}`)"
      >
        <div class="project-name">{{ p.name }}</div>
        <div class="project-go">进入提单 →</div>
      </el-card>
    </el-space>
  </div>
</template>

<style scoped>
.project-card {
  width: 260px;
  cursor: pointer;
  border-radius: 14px;
  transition:
    transform 0.15s ease,
    box-shadow 0.15s ease,
    border-color 0.15s ease;
}
.project-card:hover {
  transform: translateY(-2px);
  border-color: var(--el-color-primary-light-5);
  box-shadow: var(--vf-shadow-lg);
}
.project-name {
  font-size: 16px;
  font-weight: 600;
  color: var(--vf-ink);
  margin-bottom: 10px;
}
.project-go {
  color: var(--el-color-primary);
  font-size: 13px;
  transition: letter-spacing 0.15s ease;
}
.project-card:hover .project-go {
  letter-spacing: 1px;
}
.hint {
  color: var(--vf-text-2);
}
</style>
