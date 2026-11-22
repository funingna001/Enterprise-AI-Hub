<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import {
  ElAlert, ElButton, ElDatePicker, ElDialog, ElForm, ElFormItem,
  ElInput, ElOption, ElSelect,
} from 'element-plus'
import { createTask } from '../api/tasks.js'
import { isTaskDueDateDisabled, TASK_PRIORITY_OPTIONS, TASK_STATUS_OPTIONS } from '../constants/tasks.js'

const props = defineProps({
  modelValue: Boolean,
  chooseDepartment: Boolean,
  employees: { type: Array, default: () => [] },
  departments: { type: Array, default: () => [] },
  lookupLoading: Boolean,
  lookupError: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'created', 'retry-lookups'])
const initial = () => ({ title: '', description: '', assignee_id: null, department_id: null, status: 'todo', priority: 'medium', due_date: null })
const form = reactive(initial())
const fieldErrors = reactive({})
const errorMessage = ref('')
const submitting = ref(false)
const departmentNames = computed(() => new Map(props.departments.map((item) => [item.id, item.name])))
let disposed = false

onBeforeUnmount(() => { disposed = true })

watch(() => props.modelValue, (open) => {
  if (open) {
    Object.assign(form, initial())
    clearErrors()
  }
})

function clearErrors() {
  for (const key of Object.keys(fieldErrors)) delete fieldErrors[key]
  errorMessage.value = ''
}

function employeeLabel(employee) {
  return `${employee.name}（${departmentNames.value.get(employee.department_id) ?? `部门 #${employee.department_id}`} · #${employee.id}）`
}

function closeDialog(value = false) {
  if (!submitting.value) emit('update:modelValue', value)
}

function clearAssignee() {
  form.assignee_id = null
  delete fieldErrors.assignee_id
}

function validateDueDate() {
  if (isTaskDueDateDisabled(form.status, form.due_date)) {
    fieldErrors.due_date = '待办或进行中任务的截止日期不能早于今天（北京时间）'
  } else {
    delete fieldErrors.due_date
  }
}

watch(() => [form.status, form.due_date], validateDueDate)

async function submit() {
  if (submitting.value || props.lookupLoading) return
  clearErrors()
  validateDueDate()
  const title = form.title.trim()
  if (!title) fieldErrors.title = '请输入任务标题，不能只填写空格。'
  else if (Array.from(title).length > 200) fieldErrors.title = '任务标题不能超过 200 个字符。'
  if (new TextEncoder().encode(form.description).length > 65535) {
    fieldErrors.description = '描述内容过长，UTF-8 编码不能超过 65535 字节。'
  }
  if (props.lookupError && form.assignee_id !== null) {
    fieldErrors.assignee_id = '请重试加载负责人选项，或先设为未分配。'
  }
  if (Object.keys(fieldErrors).length) return

  submitting.value = true
  try {
    const task = await createTask({
      title,
      description: form.description || null,
      assignee_id: form.assignee_id ?? null,
      department_id: form.assignee_id ? null : (form.department_id || null),
      status: form.status,
      priority: form.priority,
      due_date: form.due_date || null,
    })
    if (disposed) return
    emit('created', task)
    emit('update:modelValue', false)
  } catch (error) {
    if (disposed) return
    Object.assign(fieldErrors, error.fieldErrors || {})
    errorMessage.value = error.message || '创建任务失败，请稍后重试。'
  } finally {
    if (!disposed) submitting.value = false
  }
}
</script>

<template>
  <ElDialog
    :model-value="modelValue"
    title="创建任务"
    width="min(620px, calc(100vw - 32px))"
    :close-on-click-modal="!submitting"
    :close-on-press-escape="!submitting"
    :show-close="!submitting"
    destroy-on-close
    @update:model-value="closeDialog"
  >
    <ElAlert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" show-icon class="inline-error" role="alert" />
    <div v-if="lookupError" class="lookup-warning">
      <ElAlert title="负责人选项暂不可用，可重试加载，或先创建未分配任务。" :description="lookupError" type="warning" :closable="false" show-icon />
      <ElButton size="small" :disabled="lookupLoading" @click="emit('retry-lookups')">重试加载负责人</ElButton>
      <ElButton v-if="form.assignee_id !== null" size="small" @click="clearAssignee">设为未分配</ElButton>
    </div>
    <ElForm :model="form" label-position="top" @submit.prevent="submit">
      <ElFormItem label="任务标题" required :error="fieldErrors.title">
        <ElInput v-model="form.title" aria-label="任务标题" data-testid="task-title" placeholder="例如：整理本周项目需求" :disabled="submitting" @input="delete fieldErrors.title" />
      </ElFormItem>
      <ElFormItem label="任务描述" :error="fieldErrors.description">
        <ElInput v-model="form.description" type="textarea" :rows="3" aria-label="任务描述" placeholder="补充任务背景、交付要求等，可选" :disabled="submitting" @input="delete fieldErrors.description" />
      </ElFormItem>
      <ElFormItem label="负责人" :error="fieldErrors.assignee_id">
        <ElSelect v-model="form.assignee_id" aria-label="负责人" placeholder="未分配" clearable filterable :loading="lookupLoading" :disabled="submitting || lookupLoading || !!lookupError" @change="delete fieldErrors.assignee_id">
          <ElOption v-for="employee in employees" :key="employee.id" :label="employeeLabel(employee)" :value="employee.id" />
        </ElSelect>
        <p class="field-help">选定负责人后，任务归入其所属部门。</p>
      </ElFormItem>
      <ElFormItem v-if="chooseDepartment && !form.assignee_id" label="任务部门" :error="fieldErrors.department_id">
        <ElSelect v-model="form.department_id" aria-label="任务部门" clearable placeholder="组织任务池" :disabled="submitting || lookupLoading || !!lookupError">
          <ElOption v-for="department in departments" :key="department.id" :label="department.name" :value="department.id" />
        </ElSelect>
      </ElFormItem>
      <div class="form-grid">
        <ElFormItem label="初始状态" :error="fieldErrors.status">
          <ElSelect v-model="form.status" aria-label="初始状态" :disabled="submitting" @change="delete fieldErrors.status">
            <ElOption v-for="item in TASK_STATUS_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="优先级" :error="fieldErrors.priority">
          <ElSelect v-model="form.priority" aria-label="优先级" :disabled="submitting" @change="delete fieldErrors.priority">
            <ElOption v-for="item in TASK_PRIORITY_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
        </ElFormItem>
      </div>
      <ElFormItem label="截止日期" :error="fieldErrors.due_date">
        <ElDatePicker v-model="form.due_date" type="date" value-format="YYYY-MM-DD" format="YYYY-MM-DD" aria-label="截止日期" placeholder="选择日期，可选" :disabled="submitting" :disabled-date="date => isTaskDueDateDisabled(form.status, date)" />
      </ElFormItem>
    </ElForm>
    <template #footer>
      <div class="form-actions">
        <ElButton :disabled="submitting" @click="closeDialog()">取消</ElButton>
        <ElButton type="primary" :loading="submitting" :disabled="lookupLoading" data-testid="submit-task" @click="submit">{{ submitting ? '正在创建' : '确认创建' }}</ElButton>
      </div>
    </template>
  </ElDialog>
</template>
