<script setup>
import { computed, defineAsyncComponent, ref } from 'vue'
import { ElConfigProvider, ElTag } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'

const TasksView = defineAsyncComponent(() => import('./views/TasksView.vue'))
const DepartmentsView = defineAsyncComponent(() => import('./views/DepartmentsView.vue'))
const EmployeesView = defineAsyncComponent(() => import('./views/EmployeesView.vue'))
const HealthView = defineAsyncComponent(() => import('./views/HealthView.vue'))

const pages = [
  { id: 'tasks', label: '任务管理', caption: '工作安排与进度', number: '01', component: TasksView },
  { id: 'departments', label: '部门查询', caption: '查看组织部门', number: '02', component: DepartmentsView },
  { id: 'employees', label: '员工查询', caption: '查看员工与归属', number: '03', component: EmployeesView },
  { id: 'health', label: '服务状态', caption: '检查后端连接', number: '04', component: HealthView },
]
const activePage = ref('tasks')
const currentPage = computed(() => pages.find(page => page.id === activePage.value))
</script>

<template>
  <ElConfigProvider :locale="zhCn">
    <div class="workspace">
      <aside class="sidebar">
        <a class="brand" href="#" aria-label="Enterprise AI Hub 首页" @click.prevent="activePage = 'tasks'">
          <span class="brand-mark" aria-hidden="true">E</span>
          <span>Enterprise <strong>AI Hub</strong><small>企业任务与协作</small></span>
        </a>
        <p class="nav-caption">工作空间</p>
        <nav class="main-nav" aria-label="主导航">
          <button
            v-for="page in pages"
            :key="page.id"
            class="nav-item"
            :class="{ 'is-active': activePage === page.id }"
            :aria-current="activePage === page.id ? 'page' : undefined"
            @click="activePage = page.id"
          >
            <span class="nav-number" aria-hidden="true">{{ page.number }}</span>
            <span>{{ page.label }}<small>{{ page.caption }}</small></span>
          </button>
        </nav>
        <div class="sidebar-note"><span class="note-dot" />业务 MVP<small>任务 · 部门 · 员工</small></div>
      </aside>
      <div class="workspace-main">
        <header class="workspace-header">
          <span class="breadcrumb">工作空间 <span aria-hidden="true">/</span> <strong>{{ currentPage.label }}</strong></span>
          <ElTag type="info" effect="plain" size="small">本地开发</ElTag>
        </header>
        <main class="page-content" id="main-content">
          <component :is="currentPage.component" :key="activePage" />
        </main>
        <footer class="app-footer">Enterprise AI Hub · 企业智能任务与知识协作平台</footer>
      </div>
    </div>
  </ElConfigProvider>
</template>
