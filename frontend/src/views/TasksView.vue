<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElMessageBox, ElOption, ElSelect, ElTable, ElTableColumn, ElTag } from 'element-plus'
import TaskForm from '../components/TaskForm.vue'
import TaskDetailDrawer from '../components/TaskDetailDrawer.vue'
import TaskStats from '../components/TaskStats.vue'
import { deleteTask, getTaskStats, listTasks, updateTaskAssignee, updateTaskStatus } from '../api/tasks.js'
import { fetchAllDepartments } from '../api/departments.js'
import { fetchAllEmployees } from '../api/employees.js'
import { isAbortError } from '../api/client.js'
import { TASK_PRIORITY_OPTIONS, TASK_STATUS_OPTIONS } from '../constants/tasks.js'

defineOptions({ inheritAttrs: false })
const props = defineProps({
  permissions: { type: Array, default: () => [] },
  currentUser: { type: Object, required: true },
})
const can = (permission) => props.permissions.includes(permission)

const pageSize = 20
const page = ref(1)
const tasks = ref([])
const stats = ref(null)
const statsError = ref('')
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')
const mutationError = ref('')
const successMessage = ref('')
const detailId = ref(null)
const keyword = ref('')
const dueFrom = ref('')
const dueTo = ref('')
const overdue = ref(false)
const archived = ref(false)
const selectedStatus = ref('')
const selectedAssignee = ref(null)
const employees = ref([])
const departments = ref([])
const lookupLoading = ref(false)
const lookupError = ref('')
const showCreate = ref(false)
const pendingIds = ref(new Set())
const employeeMap = computed(() => new Map(employees.value.map((item) => [item.id, item])))
const departmentMap = computed(() => new Map(departments.value.map((item) => [item.id, item.name])))
let taskController
let lookupController
let requestVersion = 0
let lookupVersion = 0
let disposed = false

function employeeLabel(employee) {
  return `${employee.name}（${departmentMap.value.get(employee.department_id) ?? `部门 #${employee.department_id}`} · #${employee.id}）`
}

function assigneeLabel(id) {
  if (id === null) return '未分配'
  const employee = employeeMap.value.get(id)
  return employee ? `${employee.name}（#${id}）` : `员工 #${id}`
}

function priorityOption(value) {
  return TASK_PRIORITY_OPTIONS.find((item) => item.value === value) ?? { label: value, type: 'info' }
}

function formatTime(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('zh-CN', { dateStyle: 'short', timeStyle: 'short', hour12: false }).format(date)
}

async function loadTasks() {
  const version = ++requestVersion
  taskController?.abort()
  taskController = new AbortController()
  loading.value = true
  errorMessage.value = ''
  statsError.value = ''
  stats.value = null
  tasks.value = []
  hasNext.value = false
  if (dueFrom.value && dueTo.value && dueFrom.value > dueTo.value) {
    errorMessage.value = statsError.value = '起始日期不能晚于结束日期'
    loading.value = false
    return
  }
  const filters = {
    keyword: keyword.value.trim() || undefined,
    due_from: dueFrom.value || undefined,
    due_to: dueTo.value || undefined,
    overdue: overdue.value || undefined,
    archived: archived.value || undefined,
    status: selectedStatus.value || undefined,
    assignee_id: typeof selectedAssignee.value === 'number' ? selectedAssignee.value : undefined,
    unassigned: selectedAssignee.value === 'unassigned' ? true : undefined,
  }
  const options = { signal: taskController.signal }
  try {
    // 使用同一份筛选快照；只让最新一轮结果更新界面，失败时不冒充零统计。
    const [listing, statistics] = await Promise.allSettled([
      listTasks({ ...filters, offset: (page.value - 1) * pageSize, limit: pageSize + 1 }, options),
      getTaskStats(filters, options),
    ])
    if (disposed || version !== requestVersion) return
    if (statistics.status === 'fulfilled') stats.value = statistics.value
    else if (!isAbortError(statistics.reason)) statsError.value = statistics.reason.message
    if (listing.status === 'fulfilled') {
      const rows = listing.value
      if (!rows.length && page.value > 1) {
        page.value -= 1
        await loadTasks()
        return
      }
      hasNext.value = rows.length > pageSize
      tasks.value = rows.slice(0, pageSize)
    } else if (!isAbortError(listing.reason)) {
      errorMessage.value = listing.reason.message
    }
  } finally {
    if (!disposed && version === requestVersion) loading.value = false
  }
}

async function loadLookups() {
  const version = ++lookupVersion
  lookupController?.abort()
  lookupController = new AbortController()
  lookupLoading.value = true
  lookupError.value = ''
  const results = await Promise.allSettled([
    fetchAllEmployees({ signal: lookupController.signal }),
    fetchAllDepartments({ signal: lookupController.signal }),
  ])
  if (disposed || version !== lookupVersion) return
  const failures = []
  if (results[0].status === 'fulfilled') employees.value = results[0].value
  else if (!isAbortError(results[0].reason)) failures.push(`员工：${results[0].reason.message}`)
  if (results[1].status === 'fulfilled') departments.value = results[1].value
  else if (!isAbortError(results[1].reason)) failures.push(`部门：${results[1].reason.message}`)
  lookupError.value = failures.join('；')
  lookupLoading.value = false
}

function filterChanged() {
  page.value = 1
  successMessage.value = ''
  loadTasks()
}

function resetFilters() {
  keyword.value = ''
  dueFrom.value = ''
  dueTo.value = ''
  overdue.value = false
  archived.value = false
  selectedStatus.value = ''
  selectedAssignee.value = null
  filterChanged()
}

function changePage(step) {
  page.value += step
  loadTasks()
}

async function changeStatus(task, status) {
  if (status === task.status || pendingIds.value.has(task.id)) return
  pendingIds.value = new Set([...pendingIds.value, task.id])
  mutationError.value = ''
  successMessage.value = ''
  try {
    const updated = await updateTaskStatus(task.id, status)
    if (disposed) return
    successMessage.value = `任务 #${updated.id} 状态已更新。`
    await loadTasks()
  } catch (error) {
    if (!disposed) mutationError.value = `任务 #${task.id}：${error.message}`
  } finally {
    pendingIds.value = new Set([...pendingIds.value].filter((id) => id !== task.id))
  }
}

async function removeTask(task) {
  if (pendingIds.value.has(task.id)) return
  pendingIds.value = new Set([...pendingIds.value, task.id])
  try {
    try {
      await ElMessageBox.confirm(`永久删除任务 #${task.id} 将同时删除评论和变更历史。要保留记录，请使用归档。`, '永久删除任务', {
        confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning',
      })
    } catch {
      return
    }
    if (disposed) return
    mutationError.value = ''
    successMessage.value = ''
    await deleteTask(task.id)
    if (disposed) return
    successMessage.value = `任务 #${task.id} 已删除。`
    await loadTasks()
  } catch (error) {
    if (!disposed) mutationError.value = error.message
  } finally {
    pendingIds.value = new Set([...pendingIds.value].filter((id) => id !== task.id))
  }
}

function taskCreated(task) {
  successMessage.value = `任务 #${task.id} 已创建，可按 ID 在列表中查找。`
  mutationError.value = ''
  loadTasks()
}

async function changeAssignee(task, value) {
  const assigneeId = value === 'unassigned' ? null : value
  if (assigneeId === task.assignee_id || pendingIds.value.has(task.id)) return
  pendingIds.value = new Set([...pendingIds.value, task.id])
  mutationError.value = ''
  successMessage.value = ''
  try {
    const updated = await updateTaskAssignee(task.id, assigneeId)
    if (disposed) return
    successMessage.value = `任务 #${updated.id} 负责人已${updated.assignee_id === null ? '清空' : '更新'}。`
    await loadTasks()
  } catch (error) {
    if (!disposed) mutationError.value = `任务 #${task.id}：${error.message}`
  } finally {
    pendingIds.value = new Set([...pendingIds.value].filter((id) => id !== task.id))
  }
}

onMounted(() => {
  loadTasks()
  loadLookups()
})
onBeforeUnmount(() => {
  disposed = true
  taskController?.abort()
  lookupController?.abort()
})
</script>

<template>
  <section aria-labelledby="tasks-heading">
    <div class="page-heading">
      <div><p class="eyebrow">任务协作</p><h1 id="tasks-heading">任务管理</h1><p class="intro-text">安排工作、明确负责人，持续跟进任务进展。</p></div>
      <ElButton v-if="can('tasks:create')" type="primary" data-testid="create-task" @click="showCreate = true">创建任务</ElButton>
    </div>
    <ElAlert v-if="successMessage" :title="successMessage" type="success" :closable="false" show-icon class="inline-error" role="status" />
    <ElAlert v-if="mutationError" :title="mutationError" type="error" :closable="false" show-icon class="inline-error" role="alert" />
    <div v-if="lookupError" class="lookup-warning">
      <ElAlert :title="lookupError" description="任务仍可查看；暂不可用的姓名将显示为编号。" type="warning" :closable="false" show-icon />
      <ElButton size="small" :loading="lookupLoading" @click="loadLookups">重试加载部门与员工</ElButton>
    </div>
    <div class="panel" :aria-busy="loading">
      <div class="panel-toolbar filter-bar">
        <div class="filter-field"><label for="status-filter">任务状态</label><ElSelect id="status-filter" v-model="selectedStatus" aria-label="筛选任务状态" clearable placeholder="全部状态" @change="filterChanged"><ElOption v-for="item in TASK_STATUS_OPTIONS" :key="item.value" :label="item.label" :value="item.value" /></ElSelect></div>
        <div class="filter-field"><label for="assignee-filter">负责人</label><ElSelect id="assignee-filter" v-model="selectedAssignee" aria-label="筛选负责人" clearable filterable placeholder="全部负责人" :loading="lookupLoading" @change="filterChanged"><ElOption label="全部负责人" value="" /><ElOption label="未分配" value="unassigned" /><ElOption v-for="employee in employees" :key="employee.id" :label="employeeLabel(employee)" :value="employee.id" /></ElSelect></div>
        <label class="filter-field">标题关键词<input v-model="keyword" type="search" maxlength="200" @input="filterChanged"></label>
        <label class="filter-field">截止日从<input v-model="dueFrom" type="date" @change="filterChanged"></label>
        <label class="filter-field">截止日到<input v-model="dueTo" type="date" @change="filterChanged"></label>
        <label><input v-model="overdue" type="checkbox" @change="filterChanged"> 仅逾期</label>
        <label><input v-model="archived" type="checkbox" @change="filterChanged"> 归档视图</label>
        <ElButton @click="resetFilters">清空筛选</ElButton>
        <ElButton :loading="loading" @click="loadTasks">刷新任务与统计</ElButton>
      </div>
      <TaskStats :stats="stats" :loading="loading" :error="statsError" @retry="loadTasks" />
      <div v-if="loading" class="loading-placeholder" role="status">正在加载任务…</div>
      <div v-else-if="errorMessage" class="error-state"><ElAlert :title="errorMessage" type="error" :closable="false" show-icon role="alert" /><ElButton @click="loadTasks">重试加载任务</ElButton></div>
      <div v-else class="table-scroll">
        <ElTable :data="tasks" row-key="id" empty-text="当前视图没有匹配的任务" aria-label="任务列表">
          <ElTableColumn prop="id" label="ID" width="76" />
          <ElTableColumn prop="title" label="任务标题" min-width="220">
            <template #default="{ row }"><ElButton link type="primary" :disabled="pendingIds.has(row.id)" class="task-title-link" @click="detailId = row.id">{{ row.title }}</ElButton></template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="160"><template #default="{ row }"><ElSelect :key="`${row.id}-${row.status}-${pendingIds.has(row.id)}`" :model-value="row.status" :aria-label="`任务 ${row.id} 状态`" :loading="pendingIds.has(row.id)" :disabled="!!row.archived_at || pendingIds.has(row.id)" @change="changeStatus(row, $event)"><ElOption v-for="item in TASK_STATUS_OPTIONS" :key="item.value" :label="item.label" :value="item.value" /></ElSelect></template></ElTableColumn>
          <ElTableColumn label="优先级" width="94"><template #default="{ row }"><ElTag :type="priorityOption(row.priority).type" effect="light">{{ priorityOption(row.priority).label }}</ElTag></template></ElTableColumn>
          <ElTableColumn label="负责人" min-width="230"><template #default="{ row }"><ElSelect v-if="can('tasks:assign')" :key="`${row.id}-${row.assignee_id}-${pendingIds.has(row.id)}`" :model-value="row.assignee_id ?? 'unassigned'" :aria-label="`任务 ${row.id} 负责人`" filterable :loading="pendingIds.has(row.id) || lookupLoading" :disabled="!!row.archived_at || pendingIds.has(row.id) || lookupLoading || !!lookupError" @change="changeAssignee(row, $event)"><ElOption label="未分配" value="unassigned" /><ElOption v-if="row.assignee_id !== null && !employeeMap.has(row.assignee_id)" :label="assigneeLabel(row.assignee_id)" :value="row.assignee_id" disabled /><ElOption v-for="employee in employees" :key="employee.id" :label="employeeLabel(employee)" :value="employee.id" /></ElSelect><span v-else>{{ assigneeLabel(row.assignee_id) }}</span></template></ElTableColumn>
          <ElTableColumn label="部门" min-width="140"><template #default="{ row }">{{ row.department_id ? (departmentMap.get(row.department_id) ?? `部门 #${row.department_id}`) : '组织任务池' }}</template></ElTableColumn>
          <ElTableColumn v-if="can('tasks:delete')" label="操作" width="108"><template #default="{ row }"><ElButton size="small" type="danger" plain :disabled="pendingIds.has(row.id)" @click="removeTask(row)">永久删除</ElButton></template></ElTableColumn>
          <ElTableColumn label="截止日期" width="122"><template #default="{ row }">{{ row.due_date ?? '—' }}</template></ElTableColumn>
          <ElTableColumn label="创建时间" min-width="166"><template #default="{ row }">{{ formatTime(row.created_at) }}</template></ElTableColumn>
        </ElTable>
      </div>
      <div v-if="!loading && !errorMessage" class="page-footer"><p class="muted-text">第 {{ page }} 页 · 本页 {{ tasks.length }} 条<span v-if="stats"> · 共 {{ stats.total }} 条</span></p><div class="pagination-actions"><ElButton :disabled="page === 1" @click="changePage(-1)">上一页</ElButton><ElButton :disabled="!hasNext" @click="changePage(1)">下一页</ElButton></div></div>
    </div>
    <TaskDetailDrawer v-if="detailId" :key="detailId" :task-id="detailId" :permissions="permissions" :employees="employees"
      :lookup-disabled="lookupLoading || !!lookupError" :assignee-label="assigneeLabel" @close="detailId = null" @changed="loadTasks" />
    <TaskForm v-if="can('tasks:create')" v-model="showCreate" :choose-department="props.currentUser.role === 'org_admin'" :employees="employees" :departments="departments" :lookup-loading="lookupLoading" :lookup-error="lookupError" @created="taskCreated" @retry-lookups="loadLookups" />
  </section>
</template>
