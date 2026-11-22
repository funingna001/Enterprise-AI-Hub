import { invalidResponse, request } from './client.js'

const states = new Set(['todo', 'in_progress', 'done'])
const priorities = new Set(['low', 'medium', 'high'])
const positiveId = (value) => Number.isInteger(value) && value > 0

function taskResponse(data, uncertain = false) {
  if (!data || !positiveId(data.id) || typeof data.title !== 'string'
    || !(data.description === null || typeof data.description === 'string')
    || !(data.assignee_id === null || positiveId(data.assignee_id))
    || !states.has(data.status) || !priorities.has(data.priority)
    || !(data.due_date === null || (typeof data.due_date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(data.due_date)))
    || typeof data.created_at !== 'string' || Number.isNaN(Date.parse(data.created_at))) {
    throw invalidResponse('任务', uncertain)
  }
  return data
}

export async function listTasks(query = {}, options = {}) {
  const data = await request('/tasks', { ...options, query })
  if (!Array.isArray(data)) throw invalidResponse('任务列表')
  return data.map((row) => taskResponse(row))
}


export async function getTaskStats({ status, assignee_id, unassigned, keyword, due_from, due_to, archived, overdue } = {}, options = {}) {
  const query = { status, assignee_id, unassigned, keyword, due_from, due_to, archived, overdue }
  const data = await request('/tasks/stats', { ...options, query })
  const fields = ['total', 'todo', 'in_progress', 'done']
  if (!data || !fields.every((key) => Number.isSafeInteger(data[key]) && data[key] >= 0)
    || data.total !== data.todo + data.in_progress + data.done) {
    throw invalidResponse('任务统计')
  }
  return data
}

export async function createTask(payload, options = {}) {
  return taskResponse(await request('/tasks', { ...options, method: 'POST', body: payload }), true)
}

export async function updateTaskStatus(id, status, options = {}) {
  return taskResponse(await request(`/tasks/${id}/status`, { ...options, method: 'PATCH', body: { status } }), true)
}

export async function updateTaskAssignee(id, assignee_id, options = {}) {
  return taskResponse(await request(`/tasks/${id}/assignee`, { ...options, method: 'PATCH', body: { assignee_id } }), true)
}

export async function getTask(id, options = {}) {
  return taskResponse(await request(`/tasks/${id}`, options))
}

export async function editTask(id, changes) {
  return taskResponse(await request(`/tasks/${id}`, { method: 'PATCH', body: changes }), true)
}

export async function archiveTask(id, archived) {
  return taskResponse(await request(`/tasks/${id}/archive`, { method: 'PATCH', body: { archived } }), true)
}

function activityResponse(row, kind, uncertain = false) {
  if (!row || !positiveId(row.id) || !positiveId(row.actor_id) || typeof row.username !== 'string'
    || typeof row.created_at !== 'string' || Number.isNaN(Date.parse(row.created_at))
    || (kind === 'comments' ? typeof row.body !== 'string' : typeof row.field !== 'string'
      || typeof row.source !== 'string' || ![row.old_value, row.new_value].every(v => v === null || typeof v === 'string'))) {
    throw invalidResponse('协作记录', uncertain)
  }
  return row
}

export async function listTaskActivity(id, kind, query, options = {}) {
  const rows = await request(`/tasks/${id}/${kind}`, { ...options, query })
  if (!Array.isArray(rows)) throw invalidResponse('协作记录')
  return rows.map(row => activityResponse(row, kind))
}

export async function addTaskComment(id, body) {
  const row = await request(`/tasks/${id}/comments`, { method: 'POST', body: { body } })
  return activityResponse(row, 'comments', true)
}

export async function deleteTask(id, options = {}) {
  if (await request(`/tasks/${id}`, { ...options, method: 'DELETE' }) !== null) {
    throw invalidResponse('删除任务', true)
  }
}
