const { createRequire } = require('node:module')
const frontendRequire = createRequire(require.resolve('../../frontend/package.json'))
const { chromium } = frontendRequire('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')

async function main() {
  const accounts = JSON.parse(fs.readFileSync(0, 'utf8'))
  const origin = process.argv[4] || 'http://127.0.0.1:8000'
  const browser = await chromium.launch({ channel: process.argv[2] || 'chrome', headless: true })
  try {
    async function login(credentials) {
      const page = await browser.newPage()
      await page.route('**/*', route => new URL(route.request().url()).origin === origin
        ? route.continue() : route.abort())
      page.setDefaultTimeout(15000)
      await page.goto(origin)
      await page.getByLabel('用户名', {exact: true}).fill(credentials.username)
      await page.getByLabel('密码', {exact: true}).fill(credentials.password)
      await page.getByRole('button', {name:'登录', exact:true}).click()
      await page.getByRole('button', {name:'知识文档', exact:true}).click()
      return page
    }
    async function ask(page, text) {
      await page.getByLabel('问题', {exact:true}).fill(text)
      await page.getByRole('button', {name:'提问', exact:true}).click()
      return page.locator('.answer').innerText()
    }
    const page = await login(accounts[0])
    await page.getByRole('button', {name:'任务助手', exact:true}).click()
    await page.getByLabel('问题', {exact:true}).fill('统计我有权限查看的部门任务进度')
    await page.getByRole('button', {name:'执行', exact:true}).click()
    await page.getByRole('heading', {name:'统计可见任务进度 · 已完成', exact:true}).waitFor()
    await page.getByText(/共 \d+ 项，待办/).waitFor()
    await page.getByRole('button', {name:'知识文档', exact:true}).click()
    const name = '差旅制度.md'
    const question = '差旅报销申请必须在返程后多久提交？'
    const body = '# 报销\n差旅报销申请必须在返程后十个工作日内提交。'
    await page.locator('input[type=file]').setInputFiles({name, mimeType:'text/markdown', buffer:Buffer.from(body)})
    const uploaded = page.waitForResponse(r => new URL(r.url()).pathname === '/documents' && r.request().method() === 'POST')
    await page.getByRole('button', {name:'上传', exact:true}).click()
    const response = await uploaded
    assert.equal(response.status(), 201)
    const doc = await response.json()
    const ready = page.getByText(/可用 100%/)
    for (let i = 0; i < 35 && !await ready.isVisible(); i++) {
      await page.getByRole('button', {name:'刷新列表与处理进度'}).click()
      await page.waitForTimeout(700)
    }
    await ready.waitFor()
    assert.match(await ask(page, question), /十个工作日/)
    await page.getByRole('button', {name:'打开来源 [1]', exact:true}).click()
    assert.equal(await page.locator('article pre').innerText(), body)
    assert.match(await ask(page, '下周火星气温是多少？'), /没有足够依据/)
    console.log('PASS upload, worker ready, cited answer, original lines, unsupported question')
    await page.getByRole('button', {name:'任务管理', exact:true}).click()
    await page.getByRole('button', {name:'差旅验收任务', exact:true}).click()
    await page.getByLabel('可关联文档').selectOption(String(doc.id))
    await page.getByRole('button', {name:'关联', exact:true}).click()
    await page.getByRole('button', {name:'解除关联', exact:true}).waitFor()
    assert.match(await ask(page, question), /十个工作日/)
    console.log('PASS task association and scoped answer')
    const tasksResponse = await page.request.get(origin + '/tasks')
    const linkedTask = (await tasksResponse.json()).find(task => task.title === '差旅验收任务')
    await page.keyboard.press('Escape')
    await page.getByRole('button', {name:'任务助手', exact:true}).click()
    await page.getByLabel('问题', {exact:true}).fill(question)
    await page.getByLabel('任务编号（查询关联文档时填写）', {exact:true}).fill(String(linkedTask.id))
    await page.getByRole('button', {name:'执行', exact:true}).click()
    await page.getByRole('heading', {name:'检索关联文档 · 已完成', exact:true}).waitFor()
    await page.getByText(/十个工作日/).first().waitFor()
    console.log('PASS agent task detail and linked knowledge excerpt')
    if (process.argv[3] === 'fixture') {
      await page.getByLabel('执行方式').selectOption('agentcore')
      const request = page.waitForRequest(r => r.url().endsWith('/agent/runs') && r.method() === 'POST')
      await page.getByRole('button', {name:'执行', exact:true}).click()
      assert.equal((await request).postDataJSON().task_id, linkedTask.id)
      await page.getByRole('heading', {name:'检索关联文档 · 已完成', exact:true}).waitFor()
      assert.match(await page.locator('article li').filter({hasText:name}).innerText(), /第 1 版.*行[\s\S]*十个工作日/)
      const user = await (await page.request.get(origin + '/auth/me')).json()
      const unlink = await page.request.delete(origin + '/tasks/' + linkedTask.id + '/documents/' + doc.id,
        {headers:{'X-CSRF-Token':user.csrf_token}})
      assert.equal(unlink.status(), 204)
      await page.getByRole('button', {name:'刷新状态', exact:true}).click()
      await page.getByRole('alert').filter({hasText:'资料范围或版本已变化'}).waitFor()
      assert.equal(await page.getByText(/十个工作日/).count(), 0)
      await page.getByRole('button', {name:'执行', exact:true}).click()
      await page.getByText(/没有足够依据/).waitFor()
      console.log('PASS AgentCore task citation, unlink, stale excerpt removed and fresh abstention')
    }
    const beforeStats = await (await page.request.get(origin + '/tasks/stats')).json()
    const title = '阶段八浏览器验收任务'
    await page.getByLabel('任务标题', {exact:true}).fill(title)
    await page.getByRole('button', {name:'生成提议', exact:true}).click()
    await page.getByRole('heading', {name:/提议 #\d+ · 待确认/}).waitFor()
    const execution = page.waitForResponse(res => res.url().endsWith('/execute'))
    await page.getByRole('button', {name:'确认执行', exact:true}).click()
    const receipt = await (await execution).json()
    await page.getByText('当前可见任务共 ' + (beforeStats.total + 1) + ' 项', {exact:false}).waitFor()
    const currentUser = await (await page.request.get(origin + '/auth/me')).json()
    const replay = await page.request.post(origin + '/agent/proposals/' + receipt.id + '/execute', {
      headers: {'X-CSRF-Token': currentUser.csrf_token}, data: {digest: receipt.digest},
    })
    assert.equal((await replay.json()).result_id, receipt.result_id)
    const matching = await (await page.request.get(origin + '/tasks', {params:{keyword:title}})).json()
    assert.equal(matching.length, 1)
    assert.equal((await (await page.request.get(origin + '/tasks/stats')).json()).total, beforeStats.total + 1)
    await page.reload()
    await page.getByRole('button', {name:'任务助手', exact:true}).click()
    await page.getByRole('heading', {name:'提议 #' + receipt.id + ' · 已执行'}).waitFor()
    console.log('PASS confirmed task creation, replay, refreshed task and statistics')
    if (process.argv[3] === 'fixture') {
      await page.getByRole('button', {name:'新建提议', exact:true}).click()
      await page.getByLabel('生成方式').selectOption('model')
      await page.getByLabel('任务描述').fill('创建高优先级任务：核对报销制度')
      await page.getByRole('button', {name:'生成创建预览'}).click()
      await page.getByRole('heading', {name:/提议 #\d+ · 待确认/}).waitFor()
      await page.getByRole('row').filter({hasText:'标题'}).getByText('核对报销制度', {exact:true}).waitFor()
      await page.getByRole('row').filter({hasText:'优先级'}).getByText('高', {exact:true}).waitFor()
      assert.equal((await (await page.request.get(origin + '/tasks/stats')).json()).total, beforeStats.total + 1)
      await page.reload()
      await page.getByRole('button', {name:'任务助手', exact:true}).click()
      const written = page.waitForResponse(res => res.url().endsWith('/execute'))
      await page.getByRole('button', {name:'确认执行', exact:true}).click()
      const created = (await (await written).json()).result_id
      const history = await (await page.request.get(origin + '/tasks/' + created + '/history')).json()
      assert.deepEqual(history.map(h => [h.source,h.new_value]), [['agent_create','核对报销制度']])
      // 以同一任务编号核对创建历史和成功审计，避免误计另一笔写入。
      const audit = await (await page.request.get(origin + '/audit-logs')).json()
      assert.equal(audit.filter(row => row.resource === 'task' && row.resource_id === created &&
        row.action === 'agent_create' && row.result === 'success').length, 1)
      console.log('PASS same-task creation audit')
      console.log('PASS AgentCore create preview, refresh, manual confirmation and task history')
    }
    const other = await login(accounts[1])
    assert.match(await ask(other, question), /没有足够依据/)
    const inaccessible = await other.request.get(`${origin}/documents/${doc.id}/versions/1/chunks/1`)
    assert.equal(inaccessible.status(), 404)
    console.log('PASS other organization abstention and source 404')
  } finally {
    await browser.close()
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1 })
