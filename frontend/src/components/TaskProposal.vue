<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { proposeTask, readProposal, decideProposal, submitRun, getRun } from '../api/agent.js'
import { getTaskStats, getTask } from '../api/tasks.js'

const props = defineProps({ currentUser: { type: Object, required: true } })
const storageKey = 'task-proposal:' + props.currentUser.organization_id + ':' + props.currentUser.id

const operation = ref('create')
const source = ref('manual')
const description = ref('')
const pendingRun = ref(null)
const controller = new AbortController()
const title = ref('')
const taskId = ref('')
const assignee = ref('')
const status = ref('in_progress')
const proposal = ref(null)
const busy = ref(false)
const error = ref('')
const result = ref('')
const editing = ref(true)
let requestId, lastPayload
const labels = { title:'标题', description:'描述', assignee_id:'负责人编号', department_id:'部门编号', status:'状态', priority:'优先级', due_date:'截止日期' }
const values = { todo:'待办', in_progress:'进行中', done:'已完成', medium:'中', high:'高', low:'低' }
const states = { pending:'待确认', confirmed:'已确认，待执行', executed:'已执行', rejected:'已拒绝', cancelled:'已取消', expired:'已过期', invalidated:'数据或权限已变化', failed:'执行失败', superseded:'已被新提议替代' }
const active = computed(() => ['pending','confirmed'].includes(proposal.value?.state))
const useModel = computed(() => operation.value === 'create' && !active.value && source.value === 'model')
async function perform(fn) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await fn() }
  catch (e) { error.value = e.message }
  finally { busy.value = false }
}
async function generate() {
  if (useModel.value) {
    const key = JSON.stringify(['create_proposal', description.value])
    if (key !== lastPayload) { requestId = crypto.randomUUID(); lastPayload = key }
    const receipt = await submitRun({ request_id:requestId, planner:'agentcore', purpose:'create_proposal',
                                      question:description.value })
    pendingRun.value = receipt.id
    sessionStorage.setItem(storageKey + ':run', String(receipt.id))
    await loadModelPreview()
    return
  }
  const intent = { operation: operation.value }
  if (operation.value === 'create') intent.title = title.value
  else intent.task_id = Number(taskId.value)
  if (operation.value === 'assign') intent.assignee_id = assignee.value ? Number(assignee.value) : null
  if (operation.value === 'status') intent.status = status.value
  const payload = { intent, replaces: active.value ? proposal.value.id : null }
  const key = JSON.stringify(payload)
  if (key !== lastPayload) { requestId = crypto.randomUUID(); lastPayload = key }
  proposal.value = await proposeTask({ ...payload, request_id: requestId })
  sessionStorage.setItem(storageKey, String(proposal.value.id))
  editing.value = false
  result.value = ''
}
async function loadModelPreview() {
  while (!controller.signal.aborted) {
    let run
    try { run = await getRun(pendingRun.value, controller.signal) }
    catch (e) {
      if ([403,404].includes(e.status)) {
        sessionStorage.removeItem(storageKey + ':run')
        pendingRun.value = null
        lastPayload = null
      }
      throw e
    }
    if (['queued', 'running'].includes(run.state)) {
      await new Promise(resolve => setTimeout(resolve, 500))
      continue
    }
    const id = run.steps.find(s => s.tool === 'propose_task_create')?.summary?.proposal_id
    if (run.state === 'completed' && id) {
      proposal.value = await readProposal(id)
      sessionStorage.setItem(storageKey, String(id))
      editing.value = false
      result.value = ''
    }
    sessionStorage.removeItem(storageKey + ':run')
    pendingRun.value = null
    lastPayload = null
    if (run.state !== 'completed' || !id) throw new Error(run.error || '未生成创建预览，请重新提问')
    return
  }
}
async function refresh() {
  proposal.value = await readProposal(proposal.value.id)
  if (proposal.value.state === 'executed') {
    const stats = await getTaskStats()
    result.value = '当前可见任务共 ' + stats.total + ' 项'
    try {
      const task = await getTask(proposal.value.result_id)
      result.value += ' · #' + task.id + ' ' + task.title + ' · ' + values[task.status]
    } catch (e) { if (e.status !== 404) throw e }
  }
}
async function decide(action) {
  const { id, digest } = proposal.value
  try {
    proposal.value = await decideProposal(id, action, digest)
    if (action === 'confirm' && proposal.value.state === 'confirmed')
      proposal.value = await decideProposal(id, 'execute', digest)
  } catch (e) {
    await refresh()
    if (proposal.value.state !== 'executed') throw e
    return
  }
  await refresh()
}
function edit() {
  editing.value = true
  lastPayload = null
  result.value = ''
}
onMounted(() => {
  const runId = Number(sessionStorage.getItem(storageKey + ':run'))
  if (Number.isSafeInteger(runId) && runId > 0) {
    pendingRun.value = runId
    perform(loadModelPreview)
    return
  }
  const id = Number(sessionStorage.getItem(storageKey))
  if (Number.isSafeInteger(id) && id > 0) perform(async () => {
    proposal.value = await readProposal(id)
    editing.value = false
    if (proposal.value.state === 'executed') await refresh()
  })
})
onBeforeUnmount(() => controller.abort())
</script>

<template>
<section class="panel">
  <h2>任务变更提议</h2>
  <div v-if="pendingRun" role="status">
    正在核对创建预览 · 执行 #{{ pendingRun }}
    <button v-if="!busy" @click="perform(loadModelPreview)">重新读取预览</button>
  </div>
  <form v-else-if="editing" @submit.prevent="perform(generate)">
    <fieldset :disabled="busy">
      <label>操作 <select v-model="operation"><option value="create">创建任务</option><option value="assign">调整负责人</option><option value="status">修改状态</option></select></label>
      <label v-if="operation === 'create' && !active">生成方式 <select v-model="source"><option value="manual">手动填写</option><option value="model">AgentCore 生成预览</option></select></label>
      <label v-if="useModel">任务描述 <textarea v-model="description" required maxlength="1000" rows="3" /></label>
      <label v-else-if="operation === 'create'">任务标题 <input v-model="title" required maxlength="200" /></label>
      <label v-else>目标任务编号 <input v-model="taskId" type="number" min="1" required /></label>
      <label v-if="operation === 'assign'">新负责人编号（留空取消分配） <input type="number" min="1" v-model="assignee" /></label>
      <label v-if="operation === 'status'">目标状态 <select v-model="status"><option value="todo">待办</option><option value="in_progress">进行中</option><option value="done">已完成</option></select></label>
      <button>{{ useModel ? '生成创建预览' : '生成提议' }}</button>
    </fieldset>
  </form>
  <article v-if="proposal && !editing">
    <h3>提议 #{{ proposal.id }} · {{ states[proposal.state] }}</h3>
    <p v-if="proposal.preview.operation === 'create' && active">创建任务预览 · 请核对以下字段，点击「确认执行」后写入任务。</p>
    <p v-if="proposal.preview.task_id">任务 #{{ proposal.preview.task_id }} {{ proposal.preview.title }}</p>
    <p>{{ proposal.preview.impact }} · 确认有效至 {{ new Date(proposal.expires_at).toLocaleTimeString() }}</p>
    <table><thead><tr><th>字段</th><th>当前值</th><th>目标值</th></tr></thead><tbody>
      <tr v-for="(v,k) in proposal.preview.target" :key="k"><th>{{ labels[k] }}</th><td>{{ (['priority','status'].includes(k) ? values[proposal.preview.current?.[k]] : proposal.preview.current?.[k]) ?? '—' }}</td><td>{{ (['priority','status'].includes(k) ? values[v] : v) ?? '—' }}</td></tr>
    </tbody></table>
    <fieldset :disabled="busy">
      <button v-if="proposal.state === 'pending'" @click="perform(() => decide('confirm'))">确认执行</button>
      <button v-if="proposal.state === 'confirmed'" @click="perform(() => decide('execute'))">执行已确认提议</button>
      <button v-if="proposal.state === 'pending'" @click="perform(() => decide('reject'))">拒绝</button>
      <button v-if="active" @click="perform(() => decide('cancel'))">取消提议</button>
      <button @click="perform(refresh)">核对结果</button>
      <button @click="edit">{{ active ? '修改提议' : '新建提议' }}</button>
    </fieldset>
    <p v-if="result">{{ result }}</p>
  </article>
  <p v-if="error" role="alert">{{ error }}</p>
</section>
</template>
<style scoped>
fieldset { display:flex; flex-wrap:wrap; gap:12px; align-items:center; border:0; padding:12px 0 }
td, th { text-align:left; padding:4px 12px }
</style>
