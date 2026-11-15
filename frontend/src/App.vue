<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElTag } from 'element-plus'
import { fetchHealth, HEALTH_URL } from './api/health.js'

const status = ref('idle')
const health = ref(null)
const errorMessage = ref('')
const checkedAt = ref('尚未检查')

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
    health.value = await fetchHealth()
    status.value = 'success'
  } catch (error) {
    errorMessage.value = error.message
    status.value = 'error'
  } finally {
    checkedAt.value = new Date().toLocaleString('zh-CN', { hour12: false })
  }
}

onMounted(checkHealth)
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <a class="brand" href="/" aria-label="Enterprise AI Hub 首页">
        <span class="brand-mark" aria-hidden="true">E</span>
        <span>Enterprise <strong>AI Hub</strong></span>
      </a>
      <ElTag type="info" effect="plain">本地开发</ElTag>
    </header>

    <main>
      <div class="page-intro">
        <p class="eyebrow">企业协作，从可靠连接开始</p>
        <h1>企业智能任务与知识协作平台</h1>
        <p class="intro-text">连接任务、知识与智能执行，让协作有据可循。</p>
      </div>

      <section class="health-card" aria-labelledby="health-heading" :aria-busy="status === 'loading'">
        <div class="card-header">
          <div>
            <p class="card-kicker">服务状态</p>
            <h2 id="health-heading" role="status" aria-live="polite">{{ statusView.title }}</h2>
          </div>
          <ElTag :type="statusView.type" effect="light" round>{{ statusView.label }}</ElTag>
        </div>

        <p class="status-description">健康检查用于确认后端能否响应请求。</p>

        <ElAlert
          v-if="errorMessage"
          class="error-alert"
          :title="errorMessage"
          type="error"
          :closable="false"
          show-icon
        />

        <dl class="health-details">
          <div>
            <dt>服务标识</dt>
            <dd>{{ health?.service ?? '—' }}</dd>
          </div>
          <div>
            <dt>最近检查</dt>
            <dd>{{ checkedAt }}</dd>
          </div>
          <div class="endpoint-row">
            <dt>健康接口</dt>
            <dd><code>{{ HEALTH_URL }}</code></dd>
          </div>
        </dl>

        <div class="card-footer">
          <p>本页尚未接入任务数据，服务状态来自实时请求。</p>
          <ElButton type="primary" :loading="status === 'loading'" @click="checkHealth">
            {{ status === 'loading' ? '检查中' : '重新检查' }}
          </ElButton>
        </div>
      </section>
    </main>

    <footer class="app-footer">Enterprise AI Hub · 企业智能协作</footer>
  </div>
</template>
