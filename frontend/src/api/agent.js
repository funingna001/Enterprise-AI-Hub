import { request } from './client.js'

export const submitRun = body => request('/agent/runs', { method: 'POST', body })
export const getRun = (id, signal) => request(`/agent/runs/${id}`, { signal })
export const cancelRun = id => request(`/agent/runs/${id}/cancel`, { method: 'POST' })

export const proposeTask = body => request('/agent/proposals', { method: 'POST', body })
export const readProposal = id => request(`/agent/proposals/${id}`)
export const decideProposal = (id, action, digest) => request(`/agent/proposals/${id}/${action}`, {
  method: 'POST', body: { digest },
})
