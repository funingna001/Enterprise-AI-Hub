import { fetchAllPages, invalidResponse, request } from './client.js'

export async function listEmployees(query = {}, options = {}) {
  const data = await request('/employees', { ...options, query })
  if (!Array.isArray(data) || data.some((row) => !Number.isInteger(row?.id) || row.id <= 0
    || typeof row.name !== 'string' || !Number.isInteger(row.department_id) || row.department_id <= 0)) {
    throw invalidResponse('员工')
  }
  return data
}

export function fetchAllEmployees(options = {}) {
  return fetchAllPages(listEmployees, options)
}
