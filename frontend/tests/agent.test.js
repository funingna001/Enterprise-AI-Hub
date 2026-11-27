import test from 'node:test'
import assert from 'node:assert/strict'
import { submitRun, getRun, cancelRun } from '../src/api/agent.js'

test('agent preserves request identity and uses explicit cancellation endpoint', async () => {
  const original = globalThis.fetch
  const calls = []
  globalThis.fetch = async (url, options) => {
    calls.push([String(url), options])
    return new Response(JSON.stringify({ id: 9, state: 'cancelled' }), { status: 200 })
  }
  try {
    const payload = { request_id: 'identity', question: '待办', task_id: null }
    await submitRun(payload)
    await getRun(9)
    await cancelRun(9)
    assert.deepEqual(JSON.parse(calls[0][1].body), payload)
    assert.equal(calls[1][1].method, 'GET')
    assert.equal(calls[2][1].method, 'POST')
    assert.ok(calls[2][0].endsWith('/agent/runs/9/cancel'))
  } finally { globalThis.fetch = original }
})
