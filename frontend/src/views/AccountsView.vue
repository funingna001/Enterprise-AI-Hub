<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElAlert, ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElOption, ElSelect, ElSwitch, ElTable, ElTableColumn } from 'element-plus'
import { fetchAllEmployees } from '../api/employees.js'
import { listAccounts, ROLE_LABELS, saveAccount } from '../api/identity.js'
import { isAbortError } from '../api/client.js'

defineOptions({ inheritAttrs: false })
const props = defineProps({ currentUser: { type: Object, required: true } })
const rows = ref([])
const employees = ref([])
const errors = ref({})
const loading = ref(false)
const pending = ref(false)
const loadError = ref('')
const formError = ref('')
const message = ref('')
const original = ref(null)
const open = ref(false)
const page = ref(1)
const hasNext = ref(false)
const size = 20
const form = reactive({ username: '', password: '', role: 'employee', active: true, employee_id: null })
let controller
let disposed = false

async function load() {
  controller?.abort()
  const request = new AbortController()
  controller = request
  loading.value = true
  loadError.value = ''
  try {
    const [accounts, directory] = await Promise.all([
      listAccounts({ offset: (page.value - 1) * size, limit: size + 1 }, { signal: request.signal }),
      fetchAllEmployees({ signal: request.signal }),
    ])
    if (controller !== request || disposed) return
    rows.value = accounts.slice(0, size)
    hasNext.value = accounts.length > size
    employees.value = directory
  } catch (error) {
    if (controller === request && !disposed && !isAbortError(error)) loadError.value = error.message
  } finally {
    if (controller === request && !disposed) loading.value = false
  }
}

function edit(row = null) {
  original.value = row
  Object.assign(form, {
    username: row?.username ?? '', password: '', role: row?.role ?? 'employee',
    active: row?.active ?? true, employee_id: row?.employee_id ?? null,
  })
  errors.value = {}
  formError.value = ''
  message.value = ''
  open.value = true
}

function close() {
  if (!pending.value) {
    open.value = false
    form.password = ''
  }
}

async function submit() {
  if (pending.value) return
  const row = original.value
  const employeeId = form.employee_id || null
  const fields = { role: form.role, employee_id: employeeId }
  const payload = row
    ? Object.fromEntries(Object.entries({ ...fields, active: form.active }).filter(([key, value]) => row[key] !== value))
    : { ...fields, username: form.username.trim(), password: form.password }
  errors.value = {}
  formError.value = ''
  if (!Object.keys(payload).length) {
    close()
    return
  }
  if (!row && !fields.employee_id && fields.role !== 'org_admin') {
    errors.value = { employee_id: '此角色必须绑定员工。' }
    return
  }
  if (!row && (!payload.username || Array.from(payload.password).length < 12)) {
    errors.value = {
      username: payload.username ? undefined : '请输入用户名。',
      password: Array.from(payload.password).length < 12 ? '密码至少需要 12 个字符。' : undefined,
    }
    return
  }
  pending.value = true
  try {
    const saved = await saveAccount(row?.id ?? null, payload)
    if (disposed) return
    open.value = false
    form.password = ''
    message.value = `账号 ${saved.username} 已保存。`
    await load() // 更新自己的权限可能已撤销当前会话。
  } catch (error) {
    if (disposed) return
    errors.value = error.fieldErrors || {}
    formError.value = error.uncertain ? '保存结果尚未确认。请关闭表单并刷新账号列表核实。' : error.message
  } finally {
    pending.value = false
  }
}

function turn(step) {
  page.value += step
  load()
}

onMounted(load)
onBeforeUnmount(() => {
  disposed = true
  controller?.abort()
  form.password = ''
})
</script>

<template>
  <section aria-labelledby="accounts-heading">
    <div class="page-heading">
      <div><h1 id="accounts-heading">账号管理</h1><p class="intro-text">创建账号，管理角色、启用状态和员工绑定。</p></div>
      <div class="page-actions">
        <ElButton :loading="loading" @click="load">刷新账号</ElButton>
        <ElButton type="primary" :disabled="loading || !!loadError" @click="edit()">新增账号</ElButton>
      </div>
    </div>
    <ElAlert v-if="message" :title="message" type="success" :closable="false" show-icon class="inline-error" />
    <ElAlert v-if="loadError" :title="loadError" type="error" :closable="false" show-icon class="inline-error" />
    <div v-else class="card table-shell">
      <p v-if="loading" class="inline-error" role="status">正在加载账号…</p>
      <ElTable v-else :data="rows" row-key="id" empty-text="暂无账号">
        <ElTableColumn prop="username" label="用户名" min-width="145" />
        <ElTableColumn label="角色" min-width="125"><template #default="{ row }">{{ ROLE_LABELS[row.role] }}</template></ElTableColumn>
        <ElTableColumn label="绑定员工" min-width="145"><template #default="{ row }">{{ employees.find((employee) => employee.id === row.employee_id)?.name ?? '未绑定' }}</template></ElTableColumn>
        <ElTableColumn label="状态" width="100"><template #default="{ row }">{{ row.active ? '已启用' : '已禁用' }}</template></ElTableColumn>
        <ElTableColumn label="操作" width="105"><template #default="{ row }"><ElButton size="small" @click="edit(row)">编辑</ElButton></template></ElTableColumn>
      </ElTable>
      <div class="page-footer">
        <span>第 {{ page }} 页</span>
        <div class="pagination-actions"><ElButton :disabled="loading || page === 1" @click="turn(-1)">上一页</ElButton><ElButton :disabled="loading || !hasNext" @click="turn(1)">下一页</ElButton></div>
      </div>
    </div>
    <ElDialog :model-value="open" :title="original ? '编辑账号' : '新增账号'" width="min(560px, calc(100vw - 32px))"
      :show-close="!pending" :close-on-click-modal="false" :close-on-press-escape="!pending" @update:model-value="close">
      <ElAlert v-if="formError" :title="formError" type="error" :closable="false" show-icon class="inline-error" />
      <p v-if="original?.id === props.currentUser.id" class="field-help">更改自己的权限或绑定会要求重新登录。</p>
      <ElForm :model="form" :disabled="pending" label-position="top" @submit.prevent="submit">
        <ElFormItem v-if="!original" label="用户名" required :error="errors.username">
          <ElInput v-model="form.username" aria-label="新账号用户名" autocomplete="off" maxlength="64" />
        </ElFormItem>
        <ElFormItem v-if="!original" label="临时密码" required :error="errors.password">
          <ElInput v-model="form.password" aria-label="临时密码" type="password" autocomplete="new-password" maxlength="128" />
        </ElFormItem>
        <ElFormItem label="角色" required :error="errors.role">
          <ElSelect v-model="form.role" aria-label="角色"><ElOption v-for="(label, key) in ROLE_LABELS" :key="key" :label="label" :value="key" /></ElSelect>
        </ElFormItem>
        <ElFormItem label="绑定员工" :error="errors.employee_id">
          <ElSelect v-model="form.employee_id" aria-label="绑定员工" clearable filterable placeholder="未绑定">
            <ElOption v-for="employee in employees" :key="employee.id" :value="employee.id" :label="`${employee.name} · #${employee.id}`" />
          </ElSelect>
          <p v-if="original?.employee_id && !form.employee_id" class="field-help">解除绑定后账号会被禁用，现有会话会失效。</p>
        </ElFormItem>
        <ElFormItem v-if="original" label="启用账号" :error="errors.active"><ElSwitch v-model="form.active" aria-label="启用账号" /></ElFormItem>
        <div class="form-actions"><ElButton :disabled="pending" @click="close">取消</ElButton><ElButton type="primary" native-type="submit" :loading="pending">保存账号</ElButton></div>
      </ElForm>
    </ElDialog>
  </section>
</template>
