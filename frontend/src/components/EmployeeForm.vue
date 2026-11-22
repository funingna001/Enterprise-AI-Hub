<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElAlert, ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElOption, ElSelect } from 'element-plus'
import { createEmployee, updateEmployee } from '../api/employees.js'

const props = defineProps({
  modelValue: Boolean, record: { type: Object, default: null },
  departments: { type: Array, default: () => [] }, lookupLoading: Boolean,
  lookupError: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'saved', 'retry-lookups'])
const form = reactive({ name: '', department_id: null })
const fieldErrors = reactive({})
const errorMessage = ref('')
const submitting = ref(false)
const editing = computed(() => !!props.record)
let disposed = false
onBeforeUnmount(() => { disposed = true })
watch(() => props.modelValue, (open) => {
  if (open) {
    form.name = props.record?.name ?? ''
    form.department_id = props.record?.department_id ?? null
    errorMessage.value = ''
    for (const key of Object.keys(fieldErrors)) delete fieldErrors[key]
  }
})
function close(value = false) { if (!submitting.value) emit('update:modelValue', value) }
async function submit() {
  if (submitting.value || props.lookupLoading || props.lookupError) return
  errorMessage.value = ''
  for (const key of Object.keys(fieldErrors)) delete fieldErrors[key]
  const name = form.name.trim()
  if (!name) fieldErrors.name = '请输入员工姓名，不能只填写空格。'
  else if (Array.from(name).length > 100) fieldErrors.name = '员工姓名不能超过 100 个字符。'
  if (!Number.isInteger(form.department_id) || !props.departments.some((item) => item.id === form.department_id)) {
    fieldErrors.department_id = '请选择有效部门；部门尚未建立时，请先到部门管理新增。'
  }
  if (Object.keys(fieldErrors).length) return
  const payload = {}
  if (!editing.value || name !== props.record.name) payload.name = name
  if (!editing.value || form.department_id !== props.record.department_id) payload.department_id = form.department_id
  if (!Object.keys(payload).length) { errorMessage.value = '请先修改姓名或所属部门。'; return }
  submitting.value = true
  try {
    const saved = editing.value ? await updateEmployee(props.record.id, payload) : await createEmployee(payload)
    if (disposed) return
    emit('saved', saved)
    emit('update:modelValue', false)
  } catch (error) {
    if (disposed) return
    Object.assign(fieldErrors, error.fieldErrors || {})
    errorMessage.value = error.message
  } finally { if (!disposed) submitting.value = false }
}
</script>

<template>
  <ElDialog :model-value="modelValue" :title="editing ? '编辑员工' : '新增员工'" width="min(520px, calc(100vw - 32px))" :close-on-click-modal="!submitting" :close-on-press-escape="!submitting" :show-close="!submitting" destroy-on-close @update:model-value="close">
    <ElAlert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" show-icon class="inline-error" role="alert" />
    <div v-if="lookupError" class="lookup-warning"><ElAlert title="部门选项加载失败，请重试后保存。" :description="lookupError" type="warning" :closable="false" show-icon /><ElButton :loading="lookupLoading" @click="emit('retry-lookups')">重试加载部门</ElButton></div>
    <ElAlert v-else-if="!lookupLoading && !departments.length" title="暂无可用部门，请先到部门管理新增部门。" type="info" :closable="false" show-icon class="inline-error" />
    <ElForm :model="form" label-position="top" @submit.prevent="submit">
      <ElFormItem label="员工姓名" required :error="fieldErrors.name"><ElInput v-model="form.name" aria-label="员工姓名" data-testid="employee-name" :disabled="submitting" placeholder="请输入员工姓名" @input="delete fieldErrors.name" /></ElFormItem>
      <ElFormItem label="所属部门" required :error="fieldErrors.department_id"><ElSelect v-model="form.department_id" aria-label="员工所属部门" filterable placeholder="请选择部门" :loading="lookupLoading" :disabled="submitting || lookupLoading || !!lookupError" @change="delete fieldErrors.department_id"><ElOption v-for="department in departments" :key="department.id" :label="department.name" :value="department.id" /></ElSelect></ElFormItem>
    </ElForm>
    <template #footer><div class="form-actions"><ElButton :disabled="submitting" @click="close()">取消</ElButton><ElButton type="primary" :loading="submitting" :disabled="lookupLoading || !!lookupError || !departments.length" data-testid="submit-employee" @click="submit">{{ submitting ? '正在保存' : '确认保存' }}</ElButton></div></template>
  </ElDialog>
</template>
