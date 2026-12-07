<script setup>
import TaskProposal from "../components/TaskProposal.vue"
defineProps({ currentUser: { type: Object, required: true } })
import { ref, onBeforeUnmount } from 'vue'
import { submitRun, getRun, cancelRun } from '../api/agent.js'
const question = ref('查看我负责的待办任务。')
const planner = ref('rules')
const taskId = ref('')
const run = ref(null)
const error = ref('')
const pending = ref(false)
let requestId = null
let fingerprint = ''
let timer
let refreshVersion = 0
let disposed = false
const controller = new AbortController()
const labels = { my_tasks: '查询我的待办', task_stats: '统计可见任务进度', task_detail: '读取任务详情', knowledge_search: '检索关联文档' }
const states = { queued: '等待执行', running: '执行中', completed: '已完成', failed: '失败', partial: '部分完成', timeout: '超时', cancelled: '已取消' }
async function refresh() {
  const version = ++refreshVersion
  clearTimeout(timer)
  try {
    const result = await getRun(run.value.id, controller.signal)
    if (disposed || version !== refreshVersion) return
    run.value = result
    error.value = ''
    if (['queued', 'running'].includes(result.state)) timer = setTimeout(refresh, 1000)
  } catch (e) {
    if (disposed || version !== refreshVersion) return
    if ([401, 403, 404, 409].includes(e.status)) {
      // 旧引用可能已经失效，去掉已显示的正文，再提问时创建新的运行。
      run.value = null
      fingerprint = ''
    }
    error.value = e.message
  }
}
async function submit() {
  if (pending.value) return
  pending.value = true
  error.value = ''
  clearTimeout(timer)
  ++refreshVersion
  const task = taskId.value ? Number(taskId.value) : null
  const key = JSON.stringify([planner.value, question.value, task])
  if (key !== fingerprint || (run.value?.state && !['queued', 'running'].includes(run.value.state))) {
    requestId = crypto.randomUUID()
    fingerprint = key
    run.value = null
  }
  try {
    const result = await submitRun({ request_id: requestId, question: question.value, task_id: task, planner: planner.value })
    if (disposed) return
    run.value = result
    await refresh()
  } catch (e) { if (!disposed) error.value = `${e.message}。可保持输入重试以查询同一次执行。` }
  finally { pending.value = false }
}
async function cancel() {
  try { await cancelRun(run.value.id); await refresh() }
  catch (e) { error.value = e.message }
}
onBeforeUnmount(() => { disposed = true; clearTimeout(timer); controller.abort() })
</script>

<template>
  <section class="panel">
    <h2>只读助手</h2>
    <p>查询我的待办或统计可见任务进度。填写任务编号可查询该任务的关联文档。</p>
    <form @submit.prevent="submit">
      <label>执行方式
        <select v-model="planner">
          <option value="rules">规则助手</option>
          <option value="agentcore">AgentCore 模型选工具</option>
        </select>
      </label>
      <label>问题 <textarea v-model="question" required maxlength="1000" rows="3" /></label>
      <label>任务编号（查询关联文档时填写） <input v-model="taskId" type="number" min="1" max="2147483647" /></label>
      <button :disabled="pending || ['queued', 'running'].includes(run?.state)">执行</button>
    </form>
    <p v-if="error" role="alert">{{ error }}</p>
    <div v-if="run">
      <p>执行 {{ run.id }} · {{ states[run.state] || '正在读取状态' }}</p>
      <button @click="refresh">刷新状态</button>
      <button v-if="['queued', 'running'].includes(run.state)" @click="cancel">取消执行</button>
      <p v-if="run.error" role="alert">{{ run.error }}</p>
      <article v-for="(step, index) in run.steps" :key="index">
        <h3>{{ labels[step.tool] }} · {{ states[step.state] }}</h3>
        <p v-if="step.elapsed_ms != null">耗时 {{ step.elapsed_ms }} ms</p>
        <p v-if="step.result?.answer">{{ step.result.answer }}</p>
        <ul v-if="step.result?.citations"><li v-for="source in step.result.citations" :key="source.chunk_id">{{ source.name }} · 第 {{ source.version }} 版 · {{ source.line_start }}–{{ source.line_end }} 行<br />{{ source.text }}</li></ul>
        <template v-else-if="step.tool === 'task_stats' && step.result">
          <p>共 {{ step.result.total }} 项，待办 {{ step.result.todo }} 项，进行中 {{ step.result.in_progress }} 项，已完成 {{ step.result.done }} 项。</p>
        </template>
        <template v-else-if="step.tool === 'my_tasks' && step.result">
          <p v-if="!step.result.length">当前没有由你负责的待办任务。</p>
          <ul v-else><li v-for="task in step.result" :key="task.id">#{{ task.id }} {{ task.title }}<span v-if="task.due_date"> · 截止 {{ task.due_date }}</span></li></ul>
          <p v-if="step.result.length === (step.summary?.arguments?.limit ?? 20)">显示前 {{ step.result.length }} 项，更多任务可在任务管理页查看。</p>
        </template>
        <template v-else-if="step.tool === 'task_detail' && step.result">
          <p>#{{ step.result.id }} {{ step.result.title }}</p>
          <p v-if="step.result.description">{{ step.result.description }}</p>
        </template>
      </article>
    </div>
  </section>
  <TaskProposal :current-user="currentUser" />
</template>

<style scoped>
form, label { display: grid; gap: 12px; margin-bottom: 16px; }
textarea, input { padding: 10px; font: inherit; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; }
article { border-top: 1px solid #ddd; padding: 16px 0; }
</style>
