const apiBaseURL = (import.meta.env.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000')
  .replace(/\/+$/, '')

export const HEALTH_URL = `${apiBaseURL}/health`

export async function fetchHealth() {
  // 超时后主动终止请求，避免后端不可达时页面一直等待。
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), 5000)

  try {
    const response = await fetch(HEALTH_URL, {
      signal: controller.signal,
      cache: 'no-store',
    })

    if (!response.ok) {
      throw new Error(`健康检查失败（HTTP ${response.status}），请稍后重试。`)
    }

    const data = await response.json()
    // 只把符合后端接口约定的响应视为成功，不用模拟数据代替真实结果。
    if (data?.status !== 'ok' || data?.service !== 'enterprise-ai-hub') {
      throw new Error('健康接口返回的内容不符合约定，请检查后端服务。')
    }

    return data
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('请求超时，请确认后端已启动后重试。')
    }
    if (error instanceof TypeError) {
      throw new Error('无法连接后端，请检查服务地址、启动状态和跨域配置。')
    }
    if (error instanceof SyntaxError) {
      throw new Error('健康接口未返回有效 JSON，请检查后端服务。')
    }
    throw error
  } finally {
    clearTimeout(timeoutId)
  }
}
