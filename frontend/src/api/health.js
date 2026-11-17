import { API_BASE_URL, invalidResponse, request } from './client.js'

export const HEALTH_URL = `${API_BASE_URL}/health`

export async function fetchHealth(options = {}) {
  const data = await request('/health', { timeoutMs: 5000, ...options })
  if (data?.status !== 'ok' || data?.service !== 'enterprise-ai-hub') throw invalidResponse('健康')
  return data
}
