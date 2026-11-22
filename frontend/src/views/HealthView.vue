<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElTag } from 'element-plus'
import { fetchHealth, HEALTH_URL } from '../api/health.js'
import { isAbortError } from '../api/client.js'

defineOptions({ inheritAttrs: false })

const status = ref('idle')
const health = ref(null)
const errorMessage = ref('')
const checkedAt = ref('尚未检查')
const controller = new AbortController()
let disposed = false
const statusViews = {
  idle: { title: '等待检查', label: '待检查', type: 'info' },
  loading: { title: '正在检查服务', label: '连接中', type: 'warning' },
  success: { title: '后端服务已连接', label: '运行正常', type: 'success' },
  error: { title: '健康检查未通过', label: '连接异常', type: 'danger' },
}
const statusView = computed(() => statusViews[status.value])

async function checkHealth() {
  if (status.value === 'loading') return
  status.value = 'loading'
  health.value = null
  errorMessage.value = ''
  try {
    const result = await fetchHealth({ signal: controller.signal })
    if (disposed) return
    health.value = result
    status.value = 'success'
  } catch (error) {
    if (disposed || isAbortError(error)) return
    errorMessage.value = error.message
    status.value = 'error'
  } finally {
    if (!disposed) checkedAt.value = new Date().toLocaleString('zh-CN', { hour12: false })
  }
}

onMounted(checkHealth)
onBeforeUnmount(() => { disposed = true; controller.abort() })
</script>

<template>
  <section aria-labelledby="health-page-heading">
    <div class="page-heading"><div><p class="eyebrow">运行状态</p><h1 id="health-page-heading">服务状态</h1><p class="intro-text">确认后端服务能否响应请求。</p></div></div>
    <div class="health-card panel" :aria-busy="status === 'loading'">
      <div class="card-header"><div><p class="card-kicker">应用健康检查</p><h2 id="health-heading" role="status" aria-live="polite">{{ statusView.title }}</h2></div><ElTag :type="statusView.type" effect="light" round>{{ statusView.label }}</ElTag></div>
      <p class="status-description">健康检查仅表示应用能够响应 HTTP 请求，任务数据由各业务接口独立读取。</p>
      <ElAlert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" show-icon class="inline-error" role="alert" />
      <dl class="health-details"><div><dt>服务标识</dt><dd>{{ health?.service ?? '—' }}</dd></div><div><dt>最近检查</dt><dd>{{ checkedAt }}</dd></div><div class="endpoint-row"><dt>健康接口</dt><dd><code>{{ HEALTH_URL }}</code></dd></div></dl>
      <div class="card-footer"><p>请求失败时可检查服务启动状态，并重新检查。</p><ElButton type="primary" :loading="status === 'loading'" @click="checkHealth">{{ status === 'loading' ? '检查中' : '重新检查' }}</ElButton></div>
    </div>
  </section>
</template>
