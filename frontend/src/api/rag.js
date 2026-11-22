import { fetchAllPages, invalidResponse, request } from './client.js'

export async function askQuestion(question, taskId, requestId, signal) {
  const result = await request('/rag/questions', {
    method: 'POST', body: { question, task_id: taskId, request_id: requestId }, signal, timeoutMs: 105000,
  })
  if (!['answered', 'insufficient'].includes(result?.status) || typeof result.answer !== 'string'
      || !Array.isArray(result.citations) || (result.status === 'answered') !== Boolean(result.citations.length)) {
    throw invalidResponse('问答', true)
  }
  return result
}

export const openSource = (citation, signal) => request(
  `/documents/${citation.document_id}/versions/${citation.version}/chunks/${citation.ordinal}`, { signal },
)

export const taskDocuments = (id, signal) => fetchAllPages(
  query => request(`/tasks/${id}/documents`, { query, signal }),
)
export const availableDocuments = signal => fetchAllPages(query => request('/documents', { query, signal }))
export const linkDocument = (task, doc, attach) => request(`/tasks/${task}/documents/${doc}`, {
  method: attach ? 'PUT' : 'DELETE',
})
