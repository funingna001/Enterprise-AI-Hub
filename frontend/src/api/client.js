export const API_BASE_URL = (import.meta.env?.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000')
  .replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(message, { status = 0, fieldErrors = {}, uncertain = false, code = 'API_ERROR' } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
    this.uncertain = uncertain
    this.code = code
  }
}

export function isAbortError(error) {
  return error?.name === 'AbortError'
}

const fieldLabels = {
  name: '名称', department_id: '所属部门', username: '用户名', password: '密码', employee_id: '绑定员工',
  title: '标题', description: '描述', assignee_id: '负责人', status: '状态',
  priority: '优先级', due_date: '截止日期', offset: '分页位置', limit: '每页条数',
}

function validationMessage(issue, field) {
  const label = fieldLabels[field] || field || '该字段'
  const type = issue.type || ''
  if (type === 'missing') return `请填写${label}`
  if (type === 'literal_error' && field === 'status') return '状态只能为待办、进行中或已完成'
  if (type === 'literal_error' && field === 'priority') return '优先级只能为低、中或高'
  if (type === 'string_too_long') return `${label}最多 ${issue.ctx?.max_length ?? 200} 个字符`
  if (type === 'string_too_short') return `${label}不能为空`
  if (type === 'string_type') return `${label}必须填写文字`
  if (type === 'int_type' || type === 'int_parsing') return `${label}必须是整数`
  if (type === 'greater_than') return `${label}必须大于 ${issue.ctx?.gt ?? 0}`
  if (type === 'greater_than_equal') return `${label}不能小于 ${issue.ctx?.ge ?? 0}`
  if (type === 'less_than_equal') return `${label}不能超过 ${issue.ctx?.le}`
  if (type === 'extra_forbidden') return '包含接口不支持的字段'
  if (type.startsWith('date_')) return '截止日期必须是有效日期，格式为 YYYY-MM-DD'
  if (typeof issue.msg === 'string' && /[\u3400-\u9fff]/.test(issue.msg)) {
    return issue.msg.replace(/^Value error,\s*/i, '')
  }
  return `请检查${label}的填写内容`
}

function responseError(status, data) {
  const detail = data?.detail
  if (Array.isArray(detail)) {
    const fieldErrors = {}
    for (const issue of detail) {
      const location = Array.isArray(issue?.loc) ? issue.loc : []
      const field = location.filter((part) => part !== 'body' && part !== 'query' && part !== 'path').join('.')
      if (field && !fieldErrors[field]) fieldErrors[field] = validationMessage(issue, field)
    }
    return new ApiError('提交的数据不符合要求，请检查标出的字段。', { status, fieldErrors })
  }
  if (typeof detail === 'string' && detail.trim()) return new ApiError(detail, { status })
  const messages = {
    404: '请求的数据不存在，请刷新后重试。',
    409: '数据发生冲突，请刷新后重新确认。',
    422: '请求参数不符合要求，请检查填写内容。',
    500: '后端处理失败，请稍后重试。',
    503: '数据库或后端服务暂不可用，请稍后重试。',
  }
  return new ApiError(messages[status] || `请求失败（HTTP ${status}），请稍后重试。`, { status })
}

function failedResponse(status, data, mutation) {
  const error = responseError(status, data)
  if (mutation && status >= 500) {
    error.uncertain = true
    error.message += '。操作结果尚未确认，请刷新核实后再重试。'
  }
  return error
}

function cancelled() {
  return new DOMException('请求已取消', 'AbortError')
}

export function createApiClient({
  baseURL = API_BASE_URL,
  fetchImpl = (...args) => globalThis.fetch(...args),
  timeoutMs: defaultTimeout = 10000,
  session,
} = {}) {
  const base = String(baseURL).trim().replace(/\/+$/, '')

  return async function request(path, { method = 'GET', body, query, signal, timeoutMs = defaultTimeout, login = false, binary = false } = {}) {
    if (signal?.aborted) throw cancelled()
    const verb = method.toUpperCase()
    const mutation = !['GET', 'HEAD', 'OPTIONS'].includes(verb)
    const context = session?.current()
    let url
    try {
      if (typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//')) throw new TypeError()
      url = new URL(`${base}${path}`, globalThis.location?.origin)
      if (!['http:', 'https:'].includes(url.protocol)) throw new TypeError()
      for (const [key, value] of Object.entries(query || {})) {
        if (value !== undefined && value !== null && value !== '') url.searchParams.set(key, String(value))
      }
    } catch {
      throw new ApiError('后端地址配置无效，请检查 VITE_API_BASE_URL。', { code: 'CONFIG_ERROR' })
    }

    const controller = new AbortController()
    let timedOut = false
    const onAbort = () => controller.abort()
    signal?.addEventListener('abort', onAbort, { once: true })
    const timer = setTimeout(() => {
      timedOut = true
      controller.abort()
    }, timeoutMs)

    try {
      const headers = { Accept: 'application/json' }
      const options = { method: verb, headers, signal: controller.signal, cache: 'no-store' }
      if (session) options.credentials = 'include'
      if (mutation && !login && context?.csrfToken) headers['X-CSRF-Token'] = context.csrfToken
      if (body instanceof Blob) {
        headers['Content-Type'] = 'application/octet-stream'
        options.body = body
      } else if (body !== undefined) {
        headers['Content-Type'] = 'application/json'
        options.body = JSON.stringify(body)
      }
      const response = await fetchImpl(url.toString(), options)
      if (response.status === 401 && !login) session?.expired(context)
      if (binary && response.ok) return await response.blob()
      const raw = response.status === 204 ? '' : await response.text()
      let data = null
      if (raw) {
        try {
          data = JSON.parse(raw)
        } catch {
          if (!response.ok) throw failedResponse(response.status, null, mutation)
          throw new ApiError(
            mutation
              ? '服务返回了无效 JSON，操作结果尚未确认，请刷新列表核实后再决定是否重试。'
              : '接口未返回有效 JSON，请检查后端地址和服务。',
            { status: response.status, uncertain: mutation, code: 'INVALID_RESPONSE' },
          )
        }
      }
      if (!response.ok) throw failedResponse(response.status, data, mutation)
      return data
    } catch (error) {
      if (controller.signal.aborted) {
        if (!timedOut) throw cancelled()
        throw new ApiError(
          mutation
            ? '请求超时，操作结果尚未确认，请刷新列表核实后再决定是否重试。'
            : '请求超时，请确认后端可用后重试。',
          { uncertain: mutation, code: 'TIMEOUT' },
        )
      }
      if (error instanceof ApiError) throw error
      throw new ApiError(
        mutation
          ? '连接中断，操作结果尚未确认，请刷新列表核实后再决定是否重试。'
          : '无法连接后端，请检查服务地址、启动状态和跨域配置。',
        { uncertain: mutation, code: 'NETWORK_ERROR' },
      )
    } finally {
      clearTimeout(timer)
      signal?.removeEventListener('abort', onAbort)
    }
  }
}

let currentSession = null
let handleExpired = () => {}

export function updateApiSession(csrfToken) {
  currentSession = csrfToken ? { csrfToken } : null
}

export function onSessionExpired(callback) {
  handleExpired = callback
  return () => { if (handleExpired === callback) handleExpired = () => {} }
}

export const request = createApiClient({
  session: {
    current: () => currentSession,
    expired: (context) => { if (context && context === currentSession) handleExpired() },
  },
})

export function invalidResponse(resource, uncertain = false) {
  return new ApiError(
    uncertain
      ? `${resource}接口响应不符合约定，操作结果尚未确认，请刷新列表核实。`
      : `${resource}接口响应不符合约定，请检查后端服务。`,
    { uncertain, code: 'INVALID_RESPONSE' },
  )
}

export async function fetchAllPages(list, options) {
  const all = []
  const seen = new Set()
  for (let offset = 0; ; offset += 100) {
    const page = await list({ offset, limit: 100 }, options)
    for (const row of page) {
      if (seen.has(row.id)) throw invalidResponse('分页数据')
      seen.add(row.id)
      all.push(row)
    }
    if (page.length < 100) return all
  }
}
