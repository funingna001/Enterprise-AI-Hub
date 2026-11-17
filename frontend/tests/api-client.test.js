import assert from 'node:assert/strict'
import test from 'node:test'
import { ApiError, createApiClient, fetchAllPages, isAbortError } from '../src/api/client.js'
import { createTask, listTasks, updateTaskStatus } from '../src/api/tasks.js'
import { fetchAllDepartments, listDepartments } from '../src/api/departments.js'
import { listEmployees } from '../src/api/employees.js'
import { fetchHealth } from '../src/api/health.js'

const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json' },
})

const task = {
  id: 42, title: '接口测试任务', description: null, assignee_id: null,
  status: 'todo', priority: 'medium', due_date: null, created_at: '2026-11-17T00:00:00Z',
}

test('query encoding omits empty filters, retains offset zero, and preserves base path', async () => {
  let called
  const request = createApiClient({
    baseURL: 'http://127.0.0.1:8000/api/',
    fetchImpl: async (url, options) => { called = { url, options }; return json([]) },
  })
  assert.deepEqual(await request('/tasks', { query: {
    offset: 0, limit: 20, status: 'in_progress', assignee_id: null, absent: undefined, blank: '', text: '研发 & 协作',
  } }), [])
  const url = new URL(called.url)
  assert.equal(url.pathname, '/api/tasks')
  assert.equal(url.searchParams.get('offset'), '0')
  assert.equal(url.searchParams.get('status'), 'in_progress')
  assert.equal(url.searchParams.get('text'), '研发 & 协作')
  assert.equal(url.searchParams.has('assignee_id'), false)
  assert.equal(url.searchParams.has('absent'), false)
  assert.equal(url.searchParams.has('blank'), false)
  assert.equal(called.options.headers['Content-Type'], undefined)
  assert.equal(called.options.cache, 'no-store')
})

test('JSON writes serialize numeric and null IDs without automatic retry', async () => {
  let calls = 0
  const request = createApiClient({ fetchImpl: async (url, options) => {
    calls += 1
    assert.equal(options.method, 'POST')
    assert.equal(options.headers['Content-Type'], 'application/json')
    assert.deepEqual(JSON.parse(options.body), { title: '新任务', assignee_id: null })
    return json(task, 201)
  } })
  assert.deepEqual(await request('/tasks', { method: 'post', body: { title: '新任务', assignee_id: null } }), task)
  assert.equal(calls, 1)
})

test('Pydantic 422 errors map to field errors with readable Chinese messages', async () => {
  const request = createApiClient({ fetchImpl: async () => json({ detail: [
    { type: 'string_too_short', loc: ['body', 'title'], msg: 'String should have at least 1 character' },
    { type: 'literal_error', loc: ['body', 'status'], msg: 'Input should be todo, in_progress or done' },
    { type: 'int_parsing', loc: ['body', 'assignee_id'], msg: 'Input should be a valid integer' },
    { type: 'value_error', loc: ['body', 'description'], msg: 'Value error, 描述的 UTF-8 编码不能超过 65535 字节' },
  ] }, 422) })
  await assert.rejects(request('/tasks', { method: 'POST', body: {} }), (error) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.status, 422)
    assert.deepEqual(error.fieldErrors, {
      title: '标题不能为空', status: '状态只能为待办、进行中或已完成', assignee_id: '负责人必须是整数',
      description: '描述的 UTF-8 编码不能超过 65535 字节',
    })
    assert.equal(error.uncertain, false)
    return true
  })
})

test('business errors keep fixed server detail and status', async () => {
  for (const [status, detail] of [[404, '任务不存在'], [409, '任务状态更新发生数据冲突，请重试'], [422, '负责人不存在'], [503, '数据库暂不可用']]) {
    const request = createApiClient({ fetchImpl: async () => json({ detail }, status) })
    await assert.rejects(request('/tasks'), (error) => {
      assert.equal(error.status, status)
      assert.equal(error.message, detail)
      assert.deepEqual(error.fieldErrors, {})
      return true
    })
  }
})

test('non-JSON server failures do not display raw HTML', async () => {
  const request = createApiClient({ fetchImpl: async () => new Response('<h1>private upstream info</h1>', { status: 503 }) })
  await assert.rejects(request('/tasks'), (error) => {
    assert.equal(error.status, 503)
    assert.match(error.message, /暂不可用/)
    assert.doesNotMatch(error.message, /private|<h1>/)
    return true
  })
})

test('invalid successful JSON is reported and successful writes remain uncertain', async () => {
  for (const method of ['GET', 'POST']) {
    const request = createApiClient({ fetchImpl: async () => new Response('not-json', { status: 200 }) })
    await assert.rejects(request('/tasks', { method }), (error) => {
      assert.equal(error.code, 'INVALID_RESPONSE')
      assert.equal(error.uncertain, method === 'POST')
      return true
    })
  }
})

test('204 has no response body', async () => {
  const request = createApiClient({ fetchImpl: async () => new Response(null, { status: 204 }) })
  assert.equal(await request('/nothing'), null)
})

test('GET network failure has a readable connection message', async () => {
  const request = createApiClient({ fetchImpl: async () => { throw new TypeError('Failed to fetch') } })
  await assert.rejects(request('/tasks'), (error) => {
    assert.equal(error.code, 'NETWORK_ERROR')
    assert.equal(error.uncertain, false)
    assert.match(error.message, /无法连接后端/)
    return true
  })
})

test('mutation network failure is not retried and asks to verify before resubmitting', async () => {
  let calls = 0
  const request = createApiClient({ fetchImpl: async () => { calls += 1; throw new TypeError('Failed to fetch') } })
  await assert.rejects(request('/tasks', { method: 'POST', body: {} }), (error) => {
    assert.equal(error.uncertain, true)
    assert.match(error.message, /操作结果尚未确认/)
    return true
  })
  assert.equal(calls, 1)
})

const pendingFetch = (url, { signal }) => new Promise((resolve, reject) => {
  signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')), { once: true })
})

test('timeout differs from user cancellation and mutation timeout is uncertain', async () => {
  const request = createApiClient({ fetchImpl: pendingFetch, timeoutMs: 5 })
  await assert.rejects(request('/tasks', { method: 'PATCH', body: { status: 'done' } }), (error) => {
    assert.equal(error.name, 'ApiError')
    assert.equal(error.code, 'TIMEOUT')
    assert.equal(error.uncertain, true)
    assert.equal(isAbortError(error), false)
    return true
  })
})

test('external AbortController cancellation can be ignored by views', async () => {
  const controller = new AbortController()
  const request = createApiClient({ fetchImpl: pendingFetch })
  const result = request('/tasks', { signal: controller.signal })
  controller.abort()
  await assert.rejects(result, isAbortError)
})

test('pre-aborted requests never reach fetch', async () => {
  const controller = new AbortController()
  controller.abort()
  let calls = 0
  const request = createApiClient({ fetchImpl: async () => { calls += 1; return json([]) } })
  await assert.rejects(request('/tasks', { signal: controller.signal }), isAbortError)
  assert.equal(calls, 0)
})

test('invalid base URLs fail before network access', async () => {
  const request = createApiClient({ baseURL: 'file:///private', fetchImpl: async () => { throw new Error('must not call') } })
  await assert.rejects(request('/tasks'), (error) => error.code === 'CONFIG_ERROR')
})

test('lookup pagination retrieves beyond the first 100 records and passes cancellation signal', async () => {
  const controller = new AbortController()
  const records = Array.from({ length: 101 }, (_, i) => ({ id: i + 1, name: `部门${i + 1}` }))
  const calls = []
  const result = await fetchAllPages(async (query, options) => {
    calls.push(query)
    assert.equal(options.signal, controller.signal)
    return records.slice(query.offset, query.offset + query.limit)
  }, { signal: controller.signal })
  assert.deepEqual(result, records)
  assert.deepEqual(calls, [{ offset: 0, limit: 100 }, { offset: 100, limit: 100 }])
})

test('repeated directory pages are rejected instead of looping forever', async () => {
  const rows = Array.from({ length: 100 }, (_, i) => ({ id: i + 1 }))
  let calls = 0
  await assert.rejects(fetchAllPages(async () => { calls += 1; return rows }), /分页数据接口响应不符合约定/)
  assert.equal(calls, 2)
})

test('resource APIs use the correct methods, fields and raw backend response', async (context) => {
  const calls = []
  context.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ url, options })
    return json(options.method === 'GET' ? [task] : task, options.method === 'POST' ? 201 : 200)
  })
  assert.deepEqual(await listTasks({ status: 'todo', assignee_id: 3 }), [task])
  assert.deepEqual(await createTask({ title: '测试', assignee_id: 3 }), task)
  assert.deepEqual(await updateTaskStatus(42, 'done'), task)
  assert.equal(new URL(calls[0].url).searchParams.get('assignee_id'), '3')
  assert.equal(calls[1].options.method, 'POST')
  assert.deepEqual(JSON.parse(calls[1].options.body), { title: '测试', assignee_id: 3 })
  assert.equal(new URL(calls[2].url).pathname, '/tasks/42/status')
  assert.deepEqual(JSON.parse(calls[2].options.body), { status: 'done' })
})

test('malformed resource responses fail instead of substituting fake lists', async (context) => {
  context.mock.method(globalThis, 'fetch', async () => json({ items: [] }))
  await assert.rejects(listTasks(), /任务列表接口响应不符合约定/)
  await assert.rejects(listDepartments(), /部门接口响应不符合约定/)
  await assert.rejects(listEmployees(), /员工接口响应不符合约定/)
  await assert.rejects(fetchHealth(), /健康接口响应不符合约定/)
})

test('invalid task writes report uncertain success instead of claiming no record was created', async (context) => {
  context.mock.method(globalThis, 'fetch', async () => json({ id: 42 }, 201))
  await assert.rejects(createTask({ title: '任务' }), (error) => {
    assert.equal(error.uncertain, true)
    assert.equal(error.code, 'INVALID_RESPONSE')
    return true
  })
})

test('directory helpers accept actual rows and paginate all departments', async (context) => {
  context.mock.method(globalThis, 'fetch', async (url) => {
    const endpoint = new URL(url)
    if (endpoint.pathname === '/employees') return json([{ id: 2, name: '员工乙', department_id: 1 }])
    return json([{ id: 1, name: '研发部' }])
  })
  assert.deepEqual(await listEmployees(), [{ id: 2, name: '员工乙', department_id: 1 }])
  assert.deepEqual(await fetchAllDepartments(), [{ id: 1, name: '研发部' }])
})

test('health still requires the declared service identifier', async (context) => {
  context.mock.method(globalThis, 'fetch', async () => json({ status: 'ok', service: 'another-service' }))
  await assert.rejects(fetchHealth(), /健康接口响应不符合约定/)
})
