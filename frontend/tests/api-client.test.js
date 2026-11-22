import assert from 'node:assert/strict'
import test from 'node:test'
import { ApiError, createApiClient, fetchAllPages, isAbortError, onSessionExpired, request, updateApiSession } from '../src/api/client.js'
import { createTask, getTaskStats, listTasks, updateTaskAssignee, updateTaskStatus } from '../src/api/tasks.js'
import { createDepartment, deleteDepartment, fetchAllDepartments, getDepartment, listDepartments, updateDepartment } from '../src/api/departments.js'
import { createEmployee, deleteEmployee, getEmployee, listEmployees, updateEmployee } from '../src/api/employees.js'
import { fetchHealth } from '../src/api/health.js'

const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json' },
})

const task = {
  id: 42, title: '接口测试任务', description: null, assignee_id: null,
  status: 'todo', priority: 'medium', due_date: null, created_at: '2026-11-17T00:00:00Z',
}

test('cookie requests send CSRF only on writes and ignore a previous session’s late 401', async () => {
  const originalFetch = globalThis.fetch
  let finish
  let expired = 0
  const unbind = onSessionExpired(() => { expired += 1 })
  try {
    updateApiSession('first-session')
    globalThis.fetch = async (url, options) => {
      assert.equal(options.credentials, 'include')
      assert.equal(options.headers['X-CSRF-Token'], undefined)
      return new Promise((resolve) => { finish = resolve })
    }
    const stale = request('/tasks')
    updateApiSession('current-session')
    finish(json({ detail: '失效' }, 401))
    await assert.rejects(stale, { status: 401 })
    assert.equal(expired, 0)

    globalThis.fetch = async (url, options) => {
      assert.equal(options.headers['X-CSRF-Token'], 'current-session')
      return json({ detail: '失效' }, 401)
    }
    await assert.rejects(request('/tasks/42/status', { method: 'PATCH', body: { status: 'done' } }), { status: 401 })
    assert.equal(expired, 1)

    globalThis.fetch = async (url, options) => {
      assert.equal(options.headers['X-CSRF-Token'], undefined)
      return json({ detail: '登录失败' }, 401)
    }
    await assert.rejects(request('/auth/login', { method: 'POST', login: true }), { status: 401 })
    assert.equal(expired, 1)
  } finally {
    unbind()
    updateApiSession(null)
    globalThis.fetch = originalFetch
  }
})

test('server errors on writes require checking the result before retrying', async () => {
  const client = createApiClient({ fetchImpl: async () => json({ detail: '数据库暂不可用' }, 503) })
  await assert.rejects(client('/tasks', { method: 'POST', body: {} }), { status: 503, uncertain: true })
})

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

test('statistics use only shared filters and accept real zero counts', async (context) => {
  const counts = { total: 0, todo: 0, in_progress: 0, done: 0 }
  let called
  context.mock.method(globalThis, 'fetch', async (url, options) => {
    called = { url: new URL(url), options }
    return json(counts)
  })
  assert.deepEqual(await getTaskStats({ status: 'done', assignee_id: 7, offset: 20, limit: 1 }), counts)
  assert.equal(called.url.pathname, '/tasks/stats')
  assert.deepEqual(Object.fromEntries(called.url.searchParams), { status: 'done', assignee_id: '7' })
  assert.equal(called.options.method, 'GET')
  await getTaskStats({ status: '', assignee_id: null })
  assert.equal(called.url.search, '')
})

test('invalid statistics are rejected rather than replaced with zero', async (context) => {
  let response
  context.mock.method(globalThis, 'fetch', async () => json(response))
  for (const value of [
    null, [], {}, { total: 2, todo: 1, in_progress: 0, done: 0 },
    { total: 1, todo: -1, in_progress: 1, done: 1 },
    { total: 1, todo: '1', in_progress: 0, done: 0 },
    { total: 1, todo: 0.5, in_progress: 0.5, done: 0 },
    { total: 0, todo: false, in_progress: 0, done: 0 },
    { total: Number.MAX_SAFE_INTEGER + 1, todo: Number.MAX_SAFE_INTEGER + 1, in_progress: 0, done: 0 },
  ]) {
    response = value
    await assert.rejects(getTaskStats(), (error) => error.code === 'INVALID_RESPONSE' && !error.uncertain)
  }
})

test('statistics failures propagate so the view can show an error and retry', async (context) => {
  let failing = true
  const counts = { total: 27, todo: 21, in_progress: 5, done: 1 }
  context.mock.method(globalThis, 'fetch', async () => failing
    ? json({ detail: '数据库暂不可用' }, 503) : json(counts))
  await assert.rejects(getTaskStats(), (error) => error.status === 503)
  failing = false
  assert.deepEqual(await getTaskStats(), counts)
})

test('organization detail, creation, partial updates and deletion follow the API contract', async (context) => {
  const calls = []
  const department = { id: 7, name: '研发部' }
  const employee = { id: 8, name: '张三', department_id: 7 }
  context.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ path: new URL(url).pathname, method: options.method, body: options.body && JSON.parse(options.body) })
    if (options.method === 'DELETE') return new Response(null, { status: 204 })
    return json(new URL(url).pathname.startsWith('/departments') ? department : employee, options.method === 'POST' ? 201 : 200)
  })
  assert.deepEqual(await getDepartment(7), department)
  assert.deepEqual(await createDepartment({ name: '研发部' }), department)
  assert.deepEqual(await updateDepartment(7, { name: '研发部' }), department)
  assert.equal(await deleteDepartment(7), undefined)
  assert.deepEqual(await getEmployee(8), employee)
  assert.deepEqual(await createEmployee({ name: '张三', department_id: 7 }), employee)
  assert.deepEqual(await updateEmployee(8, { department_id: 7 }), employee)
  assert.equal(await deleteEmployee(8), undefined)
  assert.deepEqual(calls, [
    { path: '/departments/7', method: 'GET', body: undefined },
    { path: '/departments', method: 'POST', body: { name: '研发部' } },
    { path: '/departments/7', method: 'PATCH', body: { name: '研发部' } },
    { path: '/departments/7', method: 'DELETE', body: undefined },
    { path: '/employees/8', method: 'GET', body: undefined },
    { path: '/employees', method: 'POST', body: { name: '张三', department_id: 7 } },
    { path: '/employees/8', method: 'PATCH', body: { department_id: 7 } },
    { path: '/employees/8', method: 'DELETE', body: undefined },
  ])
})

test('organization responses reject malformed records and mark invalid writes uncertain', async (context) => {
  context.mock.method(globalThis, 'fetch', async () => json({ id: 1 }))
  for (const read of [() => getDepartment(1), () => getEmployee(1)]) {
    await assert.rejects(read(), (error) => error.code === 'INVALID_RESPONSE' && !error.uncertain)
  }
  for (const write of [
    () => createDepartment({ name: '部门' }), () => updateDepartment(1, { name: '部门' }),
    () => createEmployee({ name: '员工', department_id: 1 }), () => updateEmployee(1, { name: '员工' }),
    () => deleteDepartment(1), () => deleteEmployee(1),
  ]) {
    await assert.rejects(write(), (error) => error.code === 'INVALID_RESPONSE' && error.uncertain)
  }
})

test('organization field errors use Chinese labels and preserve server business conflicts', async (context) => {
  let response = json({ detail: [
    { type: 'string_too_long', loc: ['body', 'name'], ctx: { max_length: 100 } },
    { type: 'int_type', loc: ['body', 'department_id'] },
  ] }, 422)
  context.mock.method(globalThis, 'fetch', async () => response)
  await assert.rejects(createEmployee({}), (error) => {
    assert.equal(error.status, 422)
    assert.match(error.fieldErrors.name, /名称.*100/)
    assert.match(error.fieldErrors.department_id, /部门.*整数/)
    return true
  })
  response = json({ detail: '部门仍有员工，不能删除' }, 409)
  await assert.rejects(deleteDepartment(1), (error) => error.status === 409 && error.message.includes('仍有员工'))
})

test('organization deletion network failures are not retried and require result verification', async (context) => {
  let calls = 0
  context.mock.method(globalThis, 'fetch', async () => { calls += 1; throw new TypeError('Failed to fetch') })
  await assert.rejects(deleteEmployee(8), (error) => error.code === 'NETWORK_ERROR' && error.uncertain)
  assert.equal(calls, 1)
})

test('task assignment sends numeric or null IDs and validates mutation response', async (context) => {
  const calls = []
  context.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ url: new URL(url), options })
    return json({ ...task, assignee_id: JSON.parse(options.body).assignee_id })
  })
  assert.equal((await updateTaskAssignee(42, 7)).assignee_id, 7)
  assert.equal((await updateTaskAssignee(42, null)).assignee_id, null)
  assert.equal(calls[0].url.pathname, '/tasks/42/assignee')
  assert.equal(calls[0].options.method, 'PATCH')
  assert.deepEqual(JSON.parse(calls[1].options.body), { assignee_id: null })
})

test('unassigned filter is passed to both list and statistics', async (context) => {
  const urls = []
  context.mock.method(globalThis, 'fetch', async (url) => {
    urls.push(new URL(url))
    return json(urls.at(-1).pathname === '/tasks/stats' ? { total: 0, todo: 0, in_progress: 0, done: 0 } : [])
  })
  await listTasks({ unassigned: true, status: 'done' })
  await getTaskStats({ unassigned: true, status: 'done' })
  assert.ok(urls.every(url => url.searchParams.get('unassigned') === 'true' && url.searchParams.get('status') === 'done' && !url.searchParams.has('assignee_id')))
})
