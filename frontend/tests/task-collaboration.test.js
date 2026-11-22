import assert from 'node:assert/strict'
import test from 'node:test'
import { addTaskComment, archiveTask, editTask, getTaskStats, listTaskActivity, listTasks } from '../src/api/tasks.js'

test('列表与统计发送相同的归档、逾期、日期、关键词和负责人条件', async t => {
  const urls = []
  t.mock.method(globalThis, 'fetch', async url => {
    urls.push(new URL(url))
    return Response.json(urls.length === 1 ? [] : { total: 0, todo: 0, in_progress: 0, done: 0 })
  })
  const filters = { keyword: '报%_', archived: true, overdue: true, due_from: '2026-11-01',
    due_to: '2026-11-10', assignee_id: 7, status: 'todo' }
  await listTasks({ ...filters, limit: 20, offset: 40 })
  await getTaskStats({ ...filters, limit: 20, offset: 40 })
  for (const [key, value] of Object.entries(filters)) {
    assert.ok(urls.every(url => url.searchParams.get(key) === String(value)))
  }
  assert.ok(!urls[1].searchParams.has('limit') && !urls[1].searchParams.has('offset'))
})

test('编辑只发送指定字段并保留 null，恢复与评论均独立写入', async t => {
  const calls = []
  const task = { id: 5, title: '任务', status: 'done', priority: 'medium', description: null,
    assignee_id: null, due_date: null, created_at: '2026-11-20T08:00:00Z' }
  const comment = { id: 1, actor_id: 3, username: 'worker', body: '移交完成', created_at: task.created_at }
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push([new URL(url).pathname, options.method, JSON.parse(options.body)])
    return Response.json(options.method === 'POST' ? comment : task)
  })
  await editTask(5, { due_date: null, description: null })
  await archiveTask(5, false)
  assert.deepEqual(await addTaskComment(5, '移交完成'), comment)
  assert.deepEqual(calls, [
    ['/tasks/5', 'PATCH', { due_date: null, description: null }],
    ['/tasks/5/archive', 'PATCH', { archived: false }],
    ['/tasks/5/comments', 'POST', { body: '移交完成' }],
  ])
})

test('协作记录响应错误可重试读取，评论写入结果不确定时只发一次请求', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({}))
  await assert.rejects(listTaskActivity(5, 'history', { limit: 20 }), { uncertain: false })
  await assert.rejects(addTaskComment(5, '移交'), { uncertain: true })
  assert.equal(fetch.mock.callCount(), 2)
})
