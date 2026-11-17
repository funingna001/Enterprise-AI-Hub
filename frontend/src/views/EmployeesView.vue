<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElTable, ElTableColumn } from 'element-plus'
import { listEmployees } from '../api/employees.js'
import { fetchAllDepartments } from '../api/departments.js'
import { isAbortError } from '../api/client.js'

const pageSize = 20
const page = ref(1)
const employees = ref([])
const departments = ref([])
const loading = ref(false)
const departmentLoading = ref(false)
const errorMessage = ref('')
const departmentError = ref('')
const hasNext = ref(false)
const departmentNames = computed(() => new Map(departments.value.map((item) => [item.id, item.name])))
let controller
let departmentController
let requestVersion = 0
let departmentVersion = 0
let disposed = false

async function load() {
  const version = ++requestVersion
  controller?.abort()
  controller = new AbortController()
  loading.value = true
  errorMessage.value = ''
  employees.value = []
  try {
    const rows = await listEmployees({ offset: (page.value - 1) * pageSize, limit: pageSize + 1 }, { signal: controller.signal })
    if (disposed || version !== requestVersion) return
    employees.value = rows.slice(0, pageSize)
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

async function loadDepartmentNames() {
  const version = ++departmentVersion
  departmentController?.abort()
  departmentController = new AbortController()
  departmentLoading.value = true
  departmentError.value = ''
  try {
    const rows = await fetchAllDepartments({ signal: departmentController.signal })
    if (!disposed && version === departmentVersion) departments.value = rows
  } catch (error) {
    if (!disposed && version === departmentVersion && !isAbortError(error)) departmentError.value = error.message
  } finally {
    if (!disposed && version === departmentVersion) departmentLoading.value = false
  }
}

function refresh() { load(); loadDepartmentNames() }
function changePage(step) { page.value += step; load() }
onMounted(refresh)
onBeforeUnmount(() => { disposed = true; controller?.abort(); departmentController?.abort() })
</script>

<template>
  <section aria-labelledby="employees-heading">
    <div class="page-heading"><div><p class="eyebrow">组织目录</p><h1 id="employees-heading">员工查询</h1><p class="intro-text">查找员工及其所属部门，为任务分配明确负责人。</p></div><ElButton :loading="loading || departmentLoading" @click="refresh">刷新员工</ElButton></div>
    <div v-if="departmentError" class="lookup-warning"><ElAlert :title="departmentError" description="部门名称暂不可用，先显示部门编号。" type="warning" :closable="false" show-icon /><ElButton size="small" :loading="departmentLoading" @click="loadDepartmentNames">重试加载部门名称</ElButton></div>
    <div class="panel" :aria-busy="loading">
      <div v-if="loading" class="loading-placeholder" role="status">正在加载员工…</div>
      <div v-else-if="errorMessage" class="error-state"><ElAlert :title="errorMessage" type="error" :closable="false" show-icon role="alert" /><ElButton @click="load">重试加载员工</ElButton></div>
      <div v-else class="table-scroll"><ElTable :data="employees" row-key="id" empty-text="暂无员工数据" aria-label="员工列表"><ElTableColumn prop="id" label="员工 ID" width="120" /><ElTableColumn prop="name" label="员工姓名" min-width="180" /><ElTableColumn label="所属部门" min-width="200"><template #default="{ row }">{{ departmentNames.get(row.department_id) ?? `部门 #${row.department_id}` }}</template></ElTableColumn></ElTable></div>
      <div class="page-footer"><p class="muted-text">第 {{ page }} 页 · 本页 {{ employees.length }} 条</p><div class="pagination-actions"><ElButton :disabled="loading || page === 1" @click="changePage(-1)">上一页</ElButton><ElButton :disabled="loading || !hasNext" @click="changePage(1)">下一页</ElButton></div></div>
    </div>
  </section>
</template>
