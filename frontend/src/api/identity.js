import { invalidResponse, request } from './client.js'

export const ROLE_LABELS = { employee: '普通员工', department_lead: '部门负责人', org_admin: '组织管理员' }
const positiveId = (value) => Number.isInteger(value) && value > 0

function account(data) {
  return data && positiveId(data.id) && typeof data.username === 'string'
    && Object.hasOwn(ROLE_LABELS, data.role) && typeof data.active === 'boolean'
    && (data.employee_id === null || positiveId(data.employee_id))
}

function currentUser(data, uncertain = false) {
  if (!account(data) || !data.active || !positiveId(data.organization_id)
    || typeof data.organization_name !== 'string'
    || !(data.department_id === null || positiveId(data.department_id))
    || typeof data.csrf_token !== 'string' || !/^[a-f0-9]{64}$/.test(data.csrf_token)
    || !Array.isArray(data.permissions) || data.permissions.some((item) => typeof item !== 'string')
    || typeof data.expires_at !== 'string' || !Number.isFinite(Date.parse(data.expires_at))) {
    throw invalidResponse('会话', uncertain)
  }
  return data
}

export async function login(payload) {
  return currentUser(await request('/auth/login', { method: 'POST', body: payload, login: true }), true)
}

export async function getCurrentUser(options) {
  return currentUser(await request('/auth/me', options))
}

export async function logout() {
  if (await request('/auth/logout', { method: 'POST' }) !== null) throw invalidResponse('退出登录', true)
}

export async function listAccounts(query, options) {
  const data = await request('/accounts', { ...options, query })
  if (!Array.isArray(data) || !data.every(account)) throw invalidResponse('账号')
  return data
}

export async function saveAccount(id, payload) {
  const data = await request(id === null ? '/accounts' : `/accounts/${id}`, {
    method: id === null ? 'POST' : 'PATCH', body: payload,
  })
  if (!account(data)) throw invalidResponse('账号', true)
  return data
}

export async function listAudit(query, options) {
  const data = await request('/audit-logs', { ...options, query })
  if (!Array.isArray(data) || data.some((row) => !positiveId(row?.id) || !row.action || !row.resource
    || !row.result || !Number.isFinite(Date.parse(row.created_at)))) throw invalidResponse('审计记录')
  return data
}
