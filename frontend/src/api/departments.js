import { fetchAllPages, invalidResponse, request } from './client.js'

function departmentResponse(data, uncertain = false) {
  if (!data || !Number.isInteger(data.id) || data.id <= 0 || typeof data.name !== 'string') {
    throw invalidResponse('部门', uncertain)
  }
  return data
}

export async function listDepartments(query = {}, options = {}) {
  const data = await request('/departments', { ...options, query })
  if (!Array.isArray(data) || data.some((row) => !Number.isInteger(row?.id) || row.id <= 0 || typeof row.name !== 'string')) {
    throw invalidResponse('部门')
  }
  return data
}

export async function getDepartment(id, options = {}) {
  return departmentResponse(await request(`/departments/${id}`, options))
}

export async function createDepartment(payload, options = {}) {
  return departmentResponse(await request('/departments', { ...options, method: 'POST', body: payload }), true)
}

export async function updateDepartment(id, payload, options = {}) {
  return departmentResponse(await request(`/departments/${id}`, { ...options, method: 'PATCH', body: payload }), true)
}

export async function deleteDepartment(id, options = {}) {
  const data = await request(`/departments/${id}`, { ...options, method: 'DELETE' })
  if (data !== null) throw invalidResponse('删除部门', true)
}

export function fetchAllDepartments(options = {}) {
  return fetchAllPages(listDepartments, options)
}
