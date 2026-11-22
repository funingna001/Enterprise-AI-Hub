<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElTable, ElTableColumn } from 'element-plus'
import { isAbortError } from '../api/client.js'
import { listAudit } from '../api/identity.js'

defineOptions({ inheritAttrs: false })
const rows = ref([])
const loading = ref(false)
const errorMessage = ref('')
const page = ref(1)
const hasNext = ref(false)
const pageSize = 20
const actions = { login: '登录', logout: '退出', create: '创建', update: '修改', delete: '删除', assign: '分配负责人', update_status: '更新状态', request: '校验请求' }
const resources = { account: '账号', task: '任务', employee: '员工', department: '部门', csrf: '会话校验' }
const results = { success: '成功', failed: '失败', denied: '拒绝' }
let controller

async function load() {
  controller?.abort()
  const request = new AbortController()
  controller = request
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await listAudit({ offset: (page.value - 1) * pageSize, limit: pageSize + 1 }, { signal: request.signal })
    if (controller !== request) return
    rows.value = data.slice(0, pageSize)
    hasNext.value = data.length > pageSize
  } catch (error) {
    if (controller === request && !isAbortError(error)) errorMessage.value = error.message
  } finally {
    if (controller === request) loading.value = false
  }
}
function turn(step) {
  page.value += step
  load()
}
onMounted(load)
onBeforeUnmount(() => {
  controller?.abort()
  controller = null
})
</script>

<template>
  <section aria-labelledby="audit-heading">
    <div class="page-heading"><h1 id="audit-heading">操作审计</h1><ElButton :loading="loading" @click="load">刷新记录</ElButton></div>
    <ElAlert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" show-icon />
    <div v-else class="card table-shell">
      <p v-if="loading" class="inline-error" role="status">正在加载审计记录…</p>
      <ElTable v-else :data="rows" row-key="id" empty-text="暂无审计记录">
        <ElTableColumn label="时间" min-width="175"><template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template></ElTableColumn>
        <ElTableColumn label="操作者" width="115"><template #default="{ row }">{{ row.actor_id ? `账号 #${row.actor_id}` : '—' }}</template></ElTableColumn>
        <ElTableColumn label="操作" min-width="115"><template #default="{ row }">{{ actions[row.action] ?? row.action }}</template></ElTableColumn>
        <ElTableColumn label="对象" min-width="140"><template #default="{ row }">{{ resources[row.resource] ?? row.resource }} {{ row.resource_id ? `#${row.resource_id}` : '' }}</template></ElTableColumn>
        <ElTableColumn label="结果" width="90"><template #default="{ row }">{{ results[row.result] ?? row.result }}</template></ElTableColumn>
      </ElTable>
      <div class="page-footer"><span>第 {{ page }} 页</span><div class="pagination-actions"><ElButton :disabled="loading || page === 1" @click="turn(-1)">上一页</ElButton><ElButton :disabled="loading || !hasNext" @click="turn(1)">下一页</ElButton></div></div>
    </div>
  </section>
</template>
