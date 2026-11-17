<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElTable, ElTableColumn } from 'element-plus'
import { listDepartments } from '../api/departments.js'
import { isAbortError } from '../api/client.js'

const pageSize = 20
const page = ref(1)
const departments = ref([])
const loading = ref(false)
const errorMessage = ref('')
const hasNext = ref(false)
let controller
let requestVersion = 0
let disposed = false

async function load() {
  const version = ++requestVersion
  controller?.abort()
  controller = new AbortController()
  loading.value = true
  errorMessage.value = ''
  departments.value = []
  try {
    const rows = await listDepartments({ offset: (page.value - 1) * pageSize, limit: pageSize + 1 }, { signal: controller.signal })
    if (disposed || version !== requestVersion) return
    departments.value = rows.slice(0, pageSize)
    hasNext.value = rows.length > pageSize
  } catch (error) {
    if (!disposed && version === requestVersion && !isAbortError(error)) {
      errorMessage.value = error.message
      hasNext.value = false
    }
  } finally {
    if (!disposed && version === requestVersion) loading.value = false
  }
}

function changePage(step) { page.value += step; load() }
onMounted(load)
onBeforeUnmount(() => { disposed = true; controller?.abort() })
</script>

<template>
  <section aria-labelledby="departments-heading">
    <div class="page-heading"><div><p class="eyebrow">组织目录</p><h1 id="departments-heading">部门查询</h1><p class="intro-text">查看当前组织中的部门信息。</p></div><ElButton :loading="loading" @click="load">刷新部门</ElButton></div>
    <div class="panel" :aria-busy="loading">
      <div v-if="loading" class="loading-placeholder" role="status">正在加载部门…</div>
      <div v-else-if="errorMessage" class="error-state"><ElAlert :title="errorMessage" type="error" :closable="false" show-icon role="alert" /><ElButton @click="load">重试加载部门</ElButton></div>
      <div v-else class="table-scroll"><ElTable :data="departments" row-key="id" empty-text="暂无部门数据" aria-label="部门列表"><ElTableColumn prop="id" label="部门 ID" width="120" /><ElTableColumn prop="name" label="部门名称" min-width="200" /></ElTable></div>
      <div class="page-footer"><p class="muted-text">第 {{ page }} 页 · 本页 {{ departments.length }} 条</p><div class="pagination-actions"><ElButton :disabled="loading || page === 1" @click="changePage(-1)">上一页</ElButton><ElButton :disabled="loading || !hasNext" @click="changePage(1)">下一页</ElButton></div></div>
    </div>
  </section>
</template>
