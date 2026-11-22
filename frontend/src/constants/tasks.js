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

const beijingDate = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
})

export function isTaskDueDateDisabled(status, dueDate, now = new Date()) {
  if (status === 'done' || !dueDate) return false
  // 日历单元格是浏览器本地日期，提交值是 YYYY-MM-DD。两者都表示用户看到的日历日。
  if (dueDate instanceof Date) {
    const year = String(dueDate.getFullYear()).padStart(4, '0')
    const month = String(dueDate.getMonth() + 1).padStart(2, '0')
    const day = String(dueDate.getDate()).padStart(2, '0')
    dueDate = `${year}-${month}-${day}`
  }
  return dueDate < beijingDate.format(now)
}
