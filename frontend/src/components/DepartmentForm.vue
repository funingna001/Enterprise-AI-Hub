<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElAlert, ElButton, ElDialog, ElForm, ElFormItem, ElInput } from 'element-plus'
import { createDepartment, updateDepartment } from '../api/departments.js'

const props = defineProps({ modelValue: Boolean, record: { type: Object, default: null } })
const emit = defineEmits(['update:modelValue', 'saved'])
const form = reactive({ name: '' })
const fieldErrors = reactive({})
const errorMessage = ref('')
const submitting = ref(false)
const editing = computed(() => !!props.record)
let disposed = false
onBeforeUnmount(() => { disposed = true })
watch(() => props.modelValue, (open) => {
  if (open) {
    form.name = props.record?.name ?? ''
    errorMessage.value = ''
    for (const key of Object.keys(fieldErrors)) delete fieldErrors[key]
  }
})
function close(value = false) { if (!submitting.value) emit('update:modelValue', value) }
async function submit() {
  if (submitting.value) return
  errorMessage.value = ''
  for (const key of Object.keys(fieldErrors)) delete fieldErrors[key]
  const name = form.name.trim()
  if (!name) fieldErrors.name = '请输入部门名称，不能只填写空格。'
  else if (Array.from(name).length > 100) fieldErrors.name = '部门名称不能超过 100 个字符。'
  if (Object.keys(fieldErrors).length) return
  if (editing.value && name === props.record.name) { errorMessage.value = '请先修改部门名称。'; return }
  submitting.value = true
  try {
    const saved = editing.value ? await updateDepartment(props.record.id, { name }) : await createDepartment({ name })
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
  <ElDialog :model-value="modelValue" :title="editing ? '编辑部门' : '新增部门'" width="min(520px, calc(100vw - 32px))" :close-on-click-modal="!submitting" :close-on-press-escape="!submitting" :show-close="!submitting" destroy-on-close @update:model-value="close">
    <ElAlert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" show-icon class="inline-error" role="alert" />
    <ElForm :model="form" label-position="top" @submit.prevent="submit">
      <ElFormItem label="部门名称" required :error="fieldErrors.name"><ElInput v-model="form.name" aria-label="部门名称" data-testid="department-name" :disabled="submitting" placeholder="请输入部门名称" @input="delete fieldErrors.name" /></ElFormItem>
    </ElForm>
    <template #footer><div class="form-actions"><ElButton :disabled="submitting" @click="close()">取消</ElButton><ElButton type="primary" :loading="submitting" data-testid="submit-department" @click="submit">{{ submitting ? '正在保存' : '确认保存' }}</ElButton></div></template>
  </ElDialog>
</template>
