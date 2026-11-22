const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')

async function main() {
  const accounts = JSON.parse(fs.readFileSync(0, 'utf8'))
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    async function login(credentials) {
      const page = await browser.newPage()
      page.setDefaultTimeout(15000)
      await page.goto('http://127.0.0.1:8000/')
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
    const other = await login(accounts[1])
    assert.match(await ask(other, question), /没有足够依据/)
    const inaccessible = await other.request.get(`http://127.0.0.1:8000/documents/${doc.id}/versions/1/chunks/1`)
    assert.equal(inaccessible.status(), 404)
    console.log('PASS other organization abstention and source 404')
  } finally {
    await browser.close()
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1 })
