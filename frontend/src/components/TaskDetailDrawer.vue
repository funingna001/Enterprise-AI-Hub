<script setup>
import TaskKnowledge from './TaskKnowledge.vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElButton, ElDrawer } from 'element-plus'
import { addTaskComment, archiveTask, editTask, getTask, listTaskActivity, updateTaskStatus } from '../api/tasks.js'
import { isAbortError } from '../api/client.js'
import { TASK_PRIORITY_OPTIONS, TASK_STATUS_OPTIONS } from '../constants/tasks.js'

const props = defineProps({
  taskId: { type: Number, required: true }, employees: { type: Array, required: true },
  permissions: { type: Array, required: true }, lookupDisabled: Boolean,
  assigneeLabel: { type: Function, required: true },
})
const emit = defineEmits(['close', 'changed'])
const task = ref(null)
const draft = ref(null)
const comment = ref('')
const editing = ref(false)
const saving = ref(false)
const loading = ref(false)
const readError = ref('')
const writeError = ref('')
const uncertain = ref(false)
const notice = ref('')
const tab = ref('comments')
const page = ref(0)
const pageSize = 20
const entries = ref([])
const activityError = ref('')
const activityLoading = ref(false)
const locked = computed(() => saving.value || loading.value || uncertain.value)
const canEdit = computed(() => props.permissions.includes('tasks:edit') && !task.value?.archived_at)
let detailRequest
let activityRequest
let disposed = false

const fields = { title: '标题', description: '描述', priority: '优先级', due_date: '截止日期',
  assignee_id: '负责人', department_id: '部门', status: '状态', archived_at: '归档时间' }
const priorities = Object.fromEntries(TASK_PRIORITY_OPTIONS.map(item => [item.value, item.label]))
const statuses = Object.fromEntries(TASK_STATUS_OPTIONS.map(item => [item.value, item.label]))
const formatTime = value => new Date(value).toLocaleString('zh-CN', { hour12: false })
function display(field, value) {
  if (value == null || value === '') return '无'
  if (field === 'priority') return priorities[value]
  if (field === 'status') return statuses[value]
  if (field === 'assignee_id') return props.assigneeLabel(Number(value))
  if (field === 'archived_at') return formatTime(value)
  return value
}

async function loadActivity() {
  activityRequest?.abort()
  const controller = activityRequest = new AbortController()
  activityError.value = ''
  entries.value = []
  activityLoading.value = true
  try {
    const rows = await listTaskActivity(props.taskId, tab.value,
      { offset: page.value * pageSize, limit: pageSize + 1 }, { signal: controller.signal })
    if (!controller.signal.aborted) entries.value = rows
  } catch (error) {
    if (!isAbortError(error) && !controller.signal.aborted) activityError.value = error.message
  } finally {
    if (!controller.signal.aborted) activityLoading.value = false
  }
}

function changeTab(kind) {
  tab.value = kind
  page.value = 0
}
watch([tab, page], loadActivity)

async function refresh() {
  detailRequest?.abort()
  activityRequest?.abort()
  const controller = detailRequest = new AbortController()
  loading.value = true
  readError.value = ''
  editing.value = false
  try {
    const current = await getTask(props.taskId, { signal: controller.signal })
    if (controller.signal.aborted) return
    task.value = current
    await loadActivity()
    if (!controller.signal.aborted && !activityError.value) {
      uncertain.value = false
      writeError.value = ''
    }
  } catch (error) {
    if (!controller.signal.aborted) {
      task.value = null
      entries.value = []
      readError.value = error.message
    }
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

function edit() {
  draft.value = Object.fromEntries(['title','description','priority','due_date','assignee_id']
    .map(key => [key, task.value[key] ?? '']))
  editing.value = true
  writeError.value = ''
}

async function mutate(operation, success, after) {
  if (locked.value) return
  saving.value = true
  writeError.value = notice.value = ''
  try {
    await operation()
    if (disposed) return
    after?.()
    notice.value = success
    emit('changed')
    page.value = 0
    await refresh()
  } catch (error) {
    if (!disposed) {
      writeError.value = [error.message, ...Object.values(error.fieldErrors || {})].join(' ')
      uncertain.value = !!error.uncertain
      if (error.status === 404) await refresh()
    }
  } finally {
    saving.value = false
  }
}

function saveEdit() {
  const changes = {}
  for (const [field, raw] of Object.entries(draft.value)) {
    if (raw === (task.value[field] ?? '')) continue
    const value = field === 'title' ? raw.trim() : raw === '' ? null : raw
    if (value !== task.value[field]) changes[field] = value
  }
  if (!Object.keys(changes).length) {
    editing.value = false
    return
  }
  mutate(() => editTask(props.taskId, changes), '任务已保存')
}

function changeStatus(event) {
  const next = event.target.value
  event.target.value = task.value.status
  mutate(() => updateTaskStatus(props.taskId, next), '状态已更新')
}

function postComment() {
  if (!comment.value.trim()) return
  mutate(() => addTaskComment(props.taskId, comment.value.trim()), '评论已发表', () => { comment.value = '' })
}
function close() {
  if (!saving.value) emit('close')
}
onMounted(refresh)
onBeforeUnmount(() => {
  disposed = true
  detailRequest?.abort()
  activityRequest?.abort()
})
</script>

<template>
  <ElDrawer :model-value="true" :title="`任务详情 #${taskId}`" size="min(640px, 100vw)"
    :before-close="close" :close-on-click-modal="!saving" :close-on-press-escape="!saving">
    <div class="task-detail">
      <p v-if="notice" role="status">{{ notice }}</p>
      <p v-if="writeError || readError" role="alert">{{ writeError || readError }}</p>
      <ElButton :disabled="saving || loading" @click="refresh">刷新详情</ElButton>
      <p v-if="loading" role="status">正在读取任务…</p>
      <template v-else-if="task">
        <h2>{{ task.title }}</h2>
        <p class="task-description">{{ task.description || '暂无描述' }}</p>
        <dl>
          <dt>负责人</dt><dd>{{ assigneeLabel(task.assignee_id) }}</dd>
          <dt>业务状态</dt><dd>{{ statuses[task.status] }}</dd>
          <dt>优先级</dt><dd>{{ priorities[task.priority] }}</dd>
          <dt>截止日期</dt><dd>{{ task.due_date || '未设置' }}</dd>
          <dt>创建时间</dt><dd>{{ formatTime(task.created_at) }}</dd>
          <dt>更新时间</dt><dd>{{ formatTime(task.updated_at || task.created_at) }}</dd>
          <template v-if="task.archived_at"><dt>归档时间</dt><dd>{{ formatTime(task.archived_at) }}</dd></template>
        </dl>
        <fieldset v-if="editing" :disabled="locked">
          <legend>编辑任务</legend>
          <form class="detail-form" @submit.prevent="saveEdit">
            <label>标题<input v-model="draft.title" required maxlength="200"></label>
            <label>完整描述<textarea v-model="draft.description" rows="4"></textarea></label>
            <label>优先级<select v-model="draft.priority"><option v-for="item in TASK_PRIORITY_OPTIONS" :key="item.value" :value="item.value">{{ item.label }}</option></select></label>
            <label>截止日期<input v-model="draft.due_date" type="date"></label>
            <label>负责人<select v-model="draft.assignee_id" :disabled="lookupDisabled">
              <option value="">未分配</option>
              <option v-for="employee in employees" :key="employee.id" :value="employee.id">{{ assigneeLabel(employee.id) }}</option>
            </select></label>
            <div><ElButton type="primary" native-type="submit">保存修改</ElButton><ElButton @click="editing = false">取消</ElButton></div>
          </form>
        </fieldset>
        <div v-else class="detail-actions">
          <ElButton v-if="canEdit" :disabled="locked" @click="edit">编辑任务</ElButton>
          <label v-if="!task.archived_at">更新状态
            <select :value="task.status" :disabled="locked" @change="changeStatus">
              <option v-for="item in TASK_STATUS_OPTIONS" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select>
          </label>
          <ElButton v-if="permissions.includes('tasks:archive')" :disabled="locked"
            @click="mutate(() => archiveTask(taskId, !task.archived_at), task.archived_at ? '任务已恢复' : '任务已归档')">
            {{ task.archived_at ? '恢复任务' : '归档任务' }}
          </ElButton>
        </div>
        <TaskKnowledge :key="`${task.id}-${canEdit}`" :task-id="task.id" :can-edit="canEdit" />
        <section aria-label="任务协作记录">
          <div class="detail-actions">
            <ElButton :type="tab === 'comments' ? 'primary' : 'default'" @click="changeTab('comments')">评论</ElButton>
            <ElButton :type="tab === 'history' ? 'primary' : 'default'" @click="changeTab('history')">变更历史</ElButton>
          </div>
          <form v-if="tab === 'comments' && !task.archived_at" class="detail-form" @submit.prevent="postComment">
            <label>评论内容<textarea v-model="comment" maxlength="2000" required :disabled="locked" rows="3"></textarea></label>
            <ElButton native-type="submit" :disabled="locked || !comment.trim()">发表评论</ElButton>
          </form>
          <p v-if="activityLoading" role="status">正在读取记录…</p>
          <div v-else-if="activityError" role="alert">{{ activityError }} <ElButton @click="loadActivity">重试读取</ElButton></div>
          <p v-else-if="!entries.length">{{ tab === 'comments' ? '暂无评论' : '暂无变更历史' }}</p>
          <ol v-else class="task-activity"><li v-for="row in entries.slice(0, pageSize)" :key="row.id">
            <strong>{{ row.username }}</strong> <time>{{ formatTime(row.created_at) }}</time>
            <p v-if="tab === 'comments'">{{ row.body }}</p>
            <p v-else>{{ fields[row.field] || row.field }}：{{ display(row.field, row.old_value) }} → {{ display(row.field, row.new_value) }}
              <small v-if="row.source?.startsWith('agent_')">（助手代为执行）</small>
              <small v-if="row.source === 'employee_delete'">（删除员工）</small>
              <small v-if="row.source === 'employee_transfer'">（员工调动）</small>
            </p>
          </li></ol>
          <div v-if="page || entries.length > pageSize" class="detail-actions">
            <ElButton :disabled="!page || activityLoading" @click="page--">较新记录</ElButton>
            <ElButton :disabled="entries.length <= pageSize || activityLoading" @click="page++">较早记录</ElButton>
          </div>
        </section>
      </template>
    </div>
  </ElDrawer>
</template>

<style scoped>
.task-detail { display: grid; gap: 16px; overflow-wrap: anywhere; }
.task-detail h2, .task-detail p, .task-detail dl, .task-detail dd { margin: 0; }
.task-detail dl { display: grid; grid-template-columns: auto 1fr; gap: 8px 20px; }
.task-detail dt, .task-activity time { color: #586673; }
.task-detail fieldset { border: 1px solid #ccd6dd; border-radius: 8px; min-width: 0; }
.detail-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.detail-form, .detail-form label { display: grid; gap: 6px; }
.detail-form { padding-block: 12px; gap: 12px; }
.detail-form input, .detail-form textarea, .task-detail select { font: inherit; padding: 6px; max-width: 100%; }
.task-description, .task-activity p { white-space: pre-wrap; }
.task-activity { list-style: none; padding: 0; }
.task-activity li { padding: 12px 0; border-bottom: 1px solid #dce2e6; }
.task-activity time { font-size: .85em; }
.task-detail [role=alert] { color: #99351d; }
</style>
