export const TASK_STATUS_OPTIONS = [
  { value: 'todo', label: '待办', type: 'info' },
  { value: 'in_progress', label: '进行中', type: 'warning' },
  { value: 'done', label: '已完成', type: 'success' },
]

export const TASK_PRIORITY_OPTIONS = [
  { value: 'low', label: '低', type: 'info' },
  { value: 'medium', label: '中', type: 'warning' },
  { value: 'high', label: '高', type: 'danger' },
]

export const statusLabel = (value) => TASK_STATUS_OPTIONS.find((item) => item.value === value)?.label || value
export const statusType = (value) => TASK_STATUS_OPTIONS.find((item) => item.value === value)?.type || 'info'
export const priorityLabel = (value) => TASK_PRIORITY_OPTIONS.find((item) => item.value === value)?.label || value
export const priorityType = (value) => TASK_PRIORITY_OPTIONS.find((item) => item.value === value)?.type || 'info'

export function formatDateTime(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString('zh-CN', { hour12: false })
}
