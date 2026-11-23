<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElConfigProvider } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { onSessionExpired, updateApiSession } from './api/client.js'
import { getCurrentUser, login, logout, ROLE_LABELS } from './api/identity.js'
import LoginView from './views/LoginView.vue'

const pages = [
  { id: 'agent', label: '任务助手', component: defineAsyncComponent(() => import('./views/AgentView.vue')) },
  { id: 'documents', label: '知识文档', component: defineAsyncComponent(() => import('./views/DocumentsView.vue')) },
  { id: 'tasks', label: '任务管理', component: defineAsyncComponent(() => import('./views/TasksView.vue')) },
  { id: 'departments', label: '部门管理', component: defineAsyncComponent(() => import('./views/DepartmentsView.vue')) },
  { id: 'employees', label: '员工管理', component: defineAsyncComponent(() => import('./views/EmployeesView.vue')) },
  { id: 'accounts', label: '账号管理', permission: 'accounts:manage', component: defineAsyncComponent(() => import('./views/AccountsView.vue')) },
  { id: 'audit', label: '操作审计', permission: 'audit:read', component: defineAsyncComponent(() => import('./views/AuditView.vue')) },
  { id: 'health', label: '服务状态', component: defineAsyncComponent(() => import('./views/HealthView.vue')) },
]
const user = ref(null)
const activePage = ref('tasks')
const visiblePages = computed(() => pages.filter((page) => !page.permission || user.value?.permissions.includes(page.permission)))
const currentPage = computed(() => visiblePages.value.find((page) => page.id === activePage.value) ?? visiblePages.value[0])
const checking = ref(true)
const pending = ref(false)
const restoreError = ref('')
const message = ref('')
const fields = ref({})
let expirationTimer
let disposed = false

function clearSession(reason = '') {
  clearTimeout(expirationTimer)
  updateApiSession(null)
  user.value = null
  activePage.value = 'tasks'
  message.value = reason
  fields.value = {}
}

const removeExpired = onSessionExpired(() => clearSession('登录已失效，请重新登录。'))

function setSession(current) {
  if (disposed) return
  clearTimeout(expirationTimer)
  user.value = current
  updateApiSession(current.csrf_token)
  message.value = ''
  expirationTimer = setTimeout(() => clearSession('登录已到期，请重新登录。'),
    Math.max(0, Date.parse(current.expires_at) - Date.now()))
}

async function restore() {
  checking.value = true
  restoreError.value = ''
  try {
    setSession(await getCurrentUser())
  } catch (error) {
    if (error.status === 401) clearSession()
    else restoreError.value = error.message
  } finally {
    checking.value = false
  }
}

async function signIn(payload) {
  if (pending.value) return
  pending.value = true
  message.value = ''
  fields.value = {}
  try {
    setSession(await login(payload))
  } catch (error) {
    fields.value = error.fieldErrors || {}
    message.value = error.uncertain ? '登录结果尚未确认，请刷新页面检查会话后再试。' : error.message
  } finally {
    pending.value = false
  }
}

async function signOut() {
  if (pending.value) return
  pending.value = true
  message.value = ''
  try {
    await logout()
    clearSession()
  } catch (error) {
    if (error.status === 401) clearSession()
    else if (error.uncertain) {
      try {
        setSession(await getCurrentUser())
        message.value = '会话仍有效，请重试退出。'
      } catch (checkError) {
        if (checkError.status === 401) clearSession()
        else {
          clearSession()
          restoreError.value = '无法确认退出结果，请重试检查会话。'
        }
      }
    } else message.value = error.message
  } finally {
    pending.value = false
  }
}

onMounted(restore)
onBeforeUnmount(() => {
  disposed = true
  removeExpired()
  clearTimeout(expirationTimer)
  updateApiSession(null)
})
</script>

<template>
  <ElConfigProvider :locale="zhCn">
    <main v-if="checking || restoreError" class="auth-page">
      <section class="auth-card" aria-live="polite">
        <p v-if="checking">正在检查登录状态…</p>
        <template v-else>
          <ElAlert :title="restoreError" type="error" :closable="false" show-icon />
          <ElButton @click="restore">重试检查会话</ElButton>
        </template>
      </section>
    </main>
    <LoginView v-else-if="!user" :pending="pending" :message="message" :errors="fields" @submit="signIn" />
    <div v-else class="workspace">
      <aside class="sidebar">
        <a class="brand" href="#" aria-label="Enterprise AI Hub 首页" @click.prevent="activePage = 'tasks'">
          <span class="brand-mark" aria-hidden="true">E</span>
          <span>Enterprise <strong>AI Hub</strong></span>
        </a>
        <p class="nav-caption">工作空间</p>
        <nav class="main-nav" aria-label="主导航">
          <button v-for="page in visiblePages" :key="page.id" class="nav-item"
            :class="{ 'is-active': currentPage.id === page.id }"
            :aria-current="currentPage.id === page.id ? 'page' : undefined" @click="activePage = page.id">
            {{ page.label }}
          </button>
        </nav>
      </aside>
      <div class="workspace-main">
        <header class="workspace-header">
          <strong>{{ user.organization_name }}</strong>
          <div class="session-controls">
            <span>{{ user.username }} · {{ ROLE_LABELS[user.role] }}</span>
            <ElButton size="small" :loading="pending" @click="signOut">退出登录</ElButton>
          </div>
        </header>
        <main class="page-content" id="main-content">
          <ElAlert v-if="message" :title="message" type="warning" :closable="false" show-icon class="inline-error" />
          <component :is="currentPage.component" :key="`${user.id}-${currentPage.id}`"
            :permissions="user.permissions" :current-user="user" />
        </main>
      </div>
    </div>
  </ElConfigProvider>
</template>
