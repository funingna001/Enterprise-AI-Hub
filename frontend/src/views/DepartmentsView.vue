<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElDialog, ElTable, ElTableColumn } from 'element-plus'
import RecordForm from '../components/DepartmentForm.vue'
import { deleteDepartment as deleteRecord, getDepartment as getRecord, listDepartments as listRecords } from '../api/departments.js'
import { isAbortError } from '../api/client.js'

defineOptions({ inheritAttrs: false })
const props = defineProps({ permissions: { type: Array, default: () => [] } })

const label = '部门'
const kind = 'department'
const pageSize = 20
const page = ref(1)
const records = ref([])
const loading = ref(false)
const errorMessage = ref('')
const mutationError = ref('')
const successMessage = ref('')
const hasNext = ref(false)
const showForm = ref(false)
const editingRecord = ref(null)
const showDetails = ref(false)
const detail = ref(null)
const detailError = ref('')
const recordLoading = ref(false)
const deleteTarget = ref(null)
const showDelete = ref(false)
const deleting = ref(false)
const deleteError = ref('')
let controller
let recordController
let requestVersion = 0
let recordVersion = 0
let detailId
let disposed = false

async function load() {
  const version = ++requestVersion
  controller?.abort()
  controller = new AbortController()
  loading.value = true
  errorMessage.value = ''
  records.value = []
  hasNext.value = false
  try {
    const rows = await listRecords({ offset: (page.value - 1) * pageSize, limit: pageSize + 1 }, { signal: controller.signal })
    if (disposed || version !== requestVersion) return
    if (!rows.length && page.value > 1) { page.value -= 1; await load(); return }
    records.value = rows.slice(0, pageSize)
    hasNext.value = rows.length > pageSize
  } catch (error) {
    if (!disposed && version === requestVersion && !isAbortError(error)) errorMessage.value = error.message
  } finally { if (!disposed && version === requestVersion) loading.value = false }
}

function refresh() { load() }
function create() { editingRecord.value = null; showForm.value = true }
async function readRecord(id, edit = false) {
  if (recordLoading.value || deleting.value) return
  const version = ++recordVersion
  recordController?.abort()
  recordController = new AbortController()
  recordLoading.value = true
  detailError.value = ''
  mutationError.value = ''
  detail.value = null
  detailId = id
  if (!edit) showDetails.value = true
  try {
    const row = await getRecord(id, { signal: recordController.signal })
    if (disposed || version !== recordVersion) return
    if (edit) { editingRecord.value = row; showForm.value = true }
    else detail.value = row
  } catch (error) {
    if (!disposed && version === recordVersion && !isAbortError(error)) {
      if (edit) mutationError.value = error.message
      else detailError.value = error.message
    }
  } finally { if (!disposed && version === recordVersion) recordLoading.value = false }
}
function closeDetails(value) {
  showDetails.value = value
  if (!value) { recordController?.abort(); recordVersion += 1; recordLoading.value = false }
}
function saved(record) {
  successMessage.value = `${label} #${record.id} 已保存。`
  mutationError.value = ''
  refresh()
}
function askDelete(row) {
  if (recordLoading.value || deleting.value || showDelete.value) return
  deleteTarget.value = { ...row }
  deleteError.value = ''
  showDelete.value = true
}
function closeDelete(value = false) { if (!deleting.value) showDelete.value = value }
async function confirmDelete() {
  if (deleting.value || !deleteTarget.value) return
  const id = deleteTarget.value.id
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteRecord(id)
    if (disposed) return
    showDelete.value = false
    successMessage.value = `${label} #${id} 已删除。`
    mutationError.value = ''
    await load()
  } catch (error) { if (!disposed) deleteError.value = error.message }
  finally { if (!disposed) deleting.value = false }
}
function changePage(step) { page.value += step; load() }
onMounted(refresh)
onBeforeUnmount(() => { disposed = true; controller?.abort(); recordController?.abort() })
</script>

<template>
  <section aria-labelledby="departments-heading">
    <div class="page-heading"><div><p class="eyebrow">组织目录</p><h1 id="departments-heading">{{ label }}管理</h1><p class="intro-text">维护部门信息，为员工和任务协作建立清晰的组织归属。</p></div><div class="page-actions"><ElButton :loading="loading" @click="refresh">刷新{{ label }}</ElButton><ElButton v-if="props.permissions.includes('directory:write')" type="primary" :data-testid="`create-${kind}`" :disabled="recordLoading || deleting" @click="create">新增{{ label }}</ElButton></div></div>
    <ElAlert v-if="successMessage" :title="successMessage" type="success" :closable="false" show-icon class="inline-error" role="status" />
    <ElAlert v-if="mutationError" :title="mutationError" type="error" :closable="false" show-icon class="inline-error" role="alert" />
    <div class="panel" :aria-busy="loading">
      <div v-if="loading" class="loading-placeholder" role="status">正在加载{{ label }}…</div>
      <div v-else-if="errorMessage" class="error-state"><ElAlert :title="errorMessage" type="error" :closable="false" show-icon role="alert" /><ElButton @click="load">重试加载{{ label }}</ElButton></div>
      <div v-else class="table-scroll">
        <ElTable :data="records" row-key="id" :empty-text="`暂无${label}，点击「新增${label}」开始维护`" :aria-label="`${label}列表`">
          <ElTableColumn prop="id" :label="`${label} ID`" width="100" />
          <ElTableColumn prop="name" label="部门名称" min-width="180" />
          <ElTableColumn label="操作" width="216"><template #default="{ row }"><div class="row-actions"><ElButton size="small" :aria-label="`${label} ${row.id} 详情`" :disabled="recordLoading || deleting" @click="readRecord(row.id)">详情</ElButton><ElButton v-if="props.permissions.includes('directory:write')" size="small" :aria-label="`${label} ${row.id} 编辑`" :disabled="recordLoading || deleting" @click="readRecord(row.id, true)">编辑</ElButton><ElButton v-if="props.permissions.includes('directory:write')" size="small" type="danger" plain :aria-label="`${label} ${row.id} 删除`" :disabled="recordLoading || deleting" @click="askDelete(row)">删除</ElButton></div></template></ElTableColumn>
        </ElTable>
      </div>
      <div v-if="!loading && !errorMessage" class="page-footer"><p class="muted-text">第 {{ page }} 页 · 本页 {{ records.length }} 条</p><div class="pagination-actions"><ElButton :disabled="page === 1" @click="changePage(-1)">上一页</ElButton><ElButton :disabled="!hasNext" @click="changePage(1)">下一页</ElButton></div></div>
    </div>
    <RecordForm v-model="showForm" :record="editingRecord" @saved="saved" />
    <ElDialog :model-value="showDetails" :title="`${label}详情`" width="min(520px, calc(100vw - 32px))" @update:model-value="closeDetails">
      <div v-if="recordLoading" class="loading-placeholder" role="status">正在读取{{ label }}详情…</div>
      <div v-else-if="detailError" class="error-state"><ElAlert :title="detailError" type="error" :closable="false" role="alert" /><ElButton @click="readRecord(detailId)">重试读取详情</ElButton></div>
      <dl v-else-if="detail" class="resource-details"><dt>{{ label }} ID</dt><dd>{{ detail.id }}</dd><dt>部门名称</dt><dd>{{ detail.name }}</dd></dl>
    </ElDialog>
    <ElDialog :model-value="showDelete" :title="`删除${label}`" width="min(520px, calc(100vw - 32px))" :close-on-click-modal="!deleting" :close-on-press-escape="!deleting" :show-close="!deleting" @update:model-value="closeDelete">
      <p class="confirmation-copy">确认删除{{ label }}“{{ deleteTarget?.name }}”（#{{ deleteTarget?.id }}）？删除后无法恢复。</p>
      <ElAlert title="部门仍有员工时不能删除，请先调整员工的所属部门。此操作不会删除员工或任务。" type="warning" :closable="false" show-icon />
      <ElAlert v-if="deleteError" :title="deleteError" type="error" :closable="false" show-icon class="dialog-error" role="alert" />
      <template #footer><div class="form-actions"><ElButton :disabled="deleting" @click="closeDelete()">取消</ElButton><ElButton type="danger" :loading="deleting" :data-testid="`confirm-delete-${kind}`" @click="confirmDelete">确认删除</ElButton></div></template>
    </ElDialog>
  </section>
</template>
