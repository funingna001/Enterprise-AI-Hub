import test from 'node:test'
import assert from 'node:assert/strict'
import { askQuestion, linkDocument, openSource } from '../src/api/rag.js'

test('任务提问保留范围和重试编号，来源按版本和序号定位', async t => {
  const calls = []
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push([new URL(url).pathname, options.method, options.body])
    return Response.json({status: 'insufficient', answer: '依据不足', citations: []})
  })
  await askQuestion('报销期限？', 3, 'id')
  await openSource({ document_id: 7, version: 2, ordinal: 4 })
  await linkDocument(3, 7, true)
  await linkDocument(3, 7, false)
  assert.deepEqual(JSON.parse(calls[0][2]), {question:'报销期限？', task_id:3, request_id:'id'})
  assert.deepEqual(calls.map(([path,method]) => [path,method]), [
    ['/rag/questions','POST'], ['/documents/7/versions/2/chunks/4','GET'],
    ['/tasks/3/documents/7','PUT'], ['/tasks/3/documents/7','DELETE'],
  ])
})

test('回答缺少来源时阻止展示', async t => {
  t.mock.method(globalThis, 'fetch', async () => Response.json({status:'answered', answer:'未知', citations:[]}))
  await assert.rejects(askQuestion('问题', null, 'id'), {code:'INVALID_RESPONSE'})
})
