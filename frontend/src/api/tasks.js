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

export async function createTask(payload, options = {}) {
  return taskResponse(await request('/tasks', { ...options, method: 'POST', body: payload }), true)
}

export async function updateTaskStatus(id, status, options = {}) {
  return taskResponse(await request(`/tasks/${id}/status`, { ...options, method: 'PATCH', body: { status } }), true)
}
