<script setup>
import { ElAlert, ElButton } from 'element-plus'
import { TASK_STATUS_OPTIONS } from '../constants/tasks.js'

defineProps({
  stats: { type: Object, default: null },
  loading: Boolean,
  error: { type: String, default: '' },
})
defineEmits(['retry'])

const cards = [
  { value: 'total', label: '任务总数' },
  ...TASK_STATUS_OPTIONS,
]
</script>

<template>
  <section class="task-stats" aria-label="任务看板" :aria-busy="loading">
    <p class="muted-text stats-caption">当前筛选结果 · 全部匹配任务</p>
    <p v-if="loading" class="muted-text" role="status">正在加载任务统计…</p>
    <div v-else-if="error" class="stats-error">
      <ElAlert :title="`任务统计加载失败：${error}`" type="error" :closable="false" show-icon role="alert" />
      <ElButton size="small" @click="$emit('retry')">重试加载统计</ElButton>
    </div>
    <dl class="stats-grid">
      <div v-for="card in cards" :key="card.value" class="stats-card" :class="`stats-${card.value}`" :data-testid="`stat-${card.value}`">
        <dt>{{ card.label }}</dt>
        <dd>{{ loading || error ? '—' : (stats?.[card.value] ?? '—') }}</dd>
      </div>
    </dl>
  </section>
</template>
