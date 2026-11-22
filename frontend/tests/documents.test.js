import test from 'node:test'
import assert from 'node:assert/strict'
import { uploadDocument, downloadVersion } from '../src/api/documents.js'
import { updateApiSession } from '../src/api/client.js'

test('上传发送原始字节及 CSRF，下载保留 UTF-8 原文', async t => {
  const file = new File(['原文'], '记录.md')
  updateApiSession('document-test')
  t.after(() => updateApiSession(null))
  t.mock.method(globalThis, 'fetch', async (raw, options) => {
    const url = new URL(raw)
    if (options.method === 'POST') {
      assert.equal(url.searchParams.get('filename'), file.name)
      assert.equal(options.headers['X-CSRF-Token'], 'document-test')
      assert.equal(options.body, file)
      assert.equal(options.headers['Content-Type'], 'application/octet-stream')
      return Response.json({ id: 1 })
    }
    assert.equal(options.credentials, 'include')
    assert.equal(url.pathname, '/documents/1/versions/1/download')
    return new Response(file)
  })
  assert.deepEqual(await uploadDocument(file, 'private'), { id: 1 })
  assert.equal(await (await downloadVersion(1, 1)).text(), '原文')
})
