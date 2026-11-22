<script setup>
import { reactive } from 'vue'
import { ElAlert, ElButton, ElForm, ElFormItem, ElInput } from 'element-plus'

const props = defineProps({ pending: Boolean, message: String, errors: Object })
const emit = defineEmits(['submit'])
const values = reactive({ username: '', password: '' })

function submit() {
  if (props.pending || !values.username.trim() || !values.password) return
  emit('submit', { username: values.username.trim(), password: values.password })
  values.password = ''
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card" aria-labelledby="login-heading">
      <div class="brand"><span class="brand-mark" aria-hidden="true">E</span><span>Enterprise <strong>AI Hub</strong></span></div>
      <h1 id="login-heading">登录工作空间</h1>
      <ElAlert v-if="message" :title="message" type="warning" :closable="false" show-icon />
      <ElForm :model="values" label-position="top" @submit.prevent="submit">
        <ElFormItem label="用户名" required :error="errors?.username">
          <ElInput v-model="values.username" aria-label="用户名" autocomplete="username" maxlength="64" :disabled="pending" />
        </ElFormItem>
        <ElFormItem label="密码" required :error="errors?.password">
          <ElInput v-model="values.password" aria-label="密码" type="password" autocomplete="current-password" maxlength="128" :disabled="pending" />
        </ElFormItem>
        <ElButton type="primary" native-type="submit" :loading="pending" :disabled="!values.username.trim() || !values.password">登录</ElButton>
      </ElForm>
    </section>
  </main>
</template>
