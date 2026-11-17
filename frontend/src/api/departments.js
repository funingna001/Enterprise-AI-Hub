import { fetchAllPages, invalidResponse, request } from './client.js'

export async function listDepartments(query = {}, options = {}) {
  const data = await request('/departments', { ...options, query })
  if (!Array.isArray(data) || data.some((row) => !Number.isInteger(row?.id) || row.id <= 0 || typeof row.name !== 'string')) {
    throw invalidResponse('部门')
  }
  return data
}

export function fetchAllDepartments(options = {}) {
  return fetchAllPages(listDepartments, options)
}
