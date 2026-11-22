import { request } from './client.js'

export const listDocuments = (page, signal) => request('/documents', { query: { offset: page * 20, limit: 21 }, signal })
export const readDocument = (id, signal) => request(`/documents/${id}`, { signal })
export const uploadDocument = (file, scope, id) => request(id ? `/documents/${id}/versions` : '/documents', {
  method: 'POST', query: { filename: file.name, scope: id ? undefined : scope }, body: file,
})
export const changeScope = (id, scope) => request(`/documents/${id}`, { method: 'PATCH', body: { scope } })
export const deleteDocument = id => request(`/documents/${id}`, { method: 'DELETE' })
export const retryVersion = (id, number) => request(`/documents/${id}/versions/${number}/retry`, { method: 'POST' })
export const downloadVersion = (id, number) => request(`/documents/${id}/versions/${number}/download`, { binary: true })
