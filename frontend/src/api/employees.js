import { fetchAllPages, invalidResponse, request } from './client.js'

function employeeResponse(data, uncertain = false) {
  if (!data || !Number.isInteger(data.id) || data.id <= 0 || typeof data.name !== 'string'
    || !Number.isInteger(data.department_id) || data.department_id <= 0) {
    throw invalidResponse('员工', uncertain)
  }
  return data
}

export async function listEmployees(query = {}, options = {}) {
  const data = await request('/employees', { ...options, query })
  if (!Array.isArray(data) || data.some((row) => !Number.isInteger(row?.id) || row.id <= 0
    || typeof row.name !== 'string' || !Number.isInteger(row.department_id) || row.department_id <= 0)) {
    throw invalidResponse('员工')
  }
  return data
}

export async function getEmployee(id, options = {}) {
  return employeeResponse(await request(`/employees/${id}`, options))
}

export async function createEmployee(payload, options = {}) {
  return employeeResponse(await request('/employees', { ...options, method: 'POST', body: payload }), true)
}

export async function updateEmployee(id, payload, options = {}) {
  return employeeResponse(await request(`/employees/${id}`, { ...options, method: 'PATCH', body: payload }), true)
}

export async function deleteEmployee(id, options = {}) {
  const data = await request(`/employees/${id}`, { ...options, method: 'DELETE' })
  if (data !== null) throw invalidResponse('删除员工', true)
}

export function fetchAllEmployees(options = {}) {
  return fetchAllPages(listEmployees, options)
}
