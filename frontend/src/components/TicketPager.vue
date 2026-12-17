<script setup lang="ts">
/**
 * 工单详情页「上一条 / 下一条」翻页条。
 * 边界由父组件按列表页同一筛选上下文计算；index < 0（工单不在筛选结果内）时整体隐藏。
 */
defineProps<{
  index: number
  total: number
  prevId: string | null
  nextId: string | null
}>()
defineEmits<{ (e: 'go', id: string): void }>()
</script>

<template>
  <div v-if="index >= 0 && total > 0" class="pager">
    <el-button size="small" :disabled="!prevId" @click="prevId && $emit('go', prevId)">
      ← 上一条
    </el-button>
    <span class="pos">{{ index + 1 }} / {{ total }}</span>
    <el-button size="small" :disabled="!nextId" @click="nextId && $emit('go', nextId)">
      下一条 →
    </el-button>
  </div>
</template>

<style scoped>
.pager {
  display: flex;
  align-items: center;
  gap: 10px;
}
.pos {
  color: var(--vf-text-2);
  font-size: 12.5px;
  min-width: 52px;
  text-align: center;
}
</style>
