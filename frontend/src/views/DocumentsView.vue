<script setup>
import KnowledgeQuestion from '../components/KnowledgeQuestion.vue'
import { onMounted, onBeforeUnmount, ref } from 'vue'
import * as api from '../api/documents.js'

const scopes = { private: '仅上传者', department: '部门可见', organization: '组织可见' }
const states = { pending: '待处理', processing: '处理中', ready: '可用', failed: '失败' }
const rows = ref([]), page = ref(0), selected = ref(null), doc = ref(null)
const scope = ref('private'), newScope = ref('private'), file = ref(null), picker = ref(null)
const busy = ref(false), loading = ref(false), error = ref(''), uncertain = ref(false)
let controller, disposed = false

async function refresh() {
  controller?.abort()
  const current = controller = new AbortController()
  loading.value = true
  doc.value = null
  rows.value = []
  try {
    const list = await api.listDocuments(page.value, current.signal)
    if (current.signal.aborted) return
    rows.value = list
    if (selected.value) {
      const result = await api.readDocument(selected.value, current.signal)
      if (current.signal.aborted) return
      doc.value = result
      scope.value = result.scope
    }
    uncertain.value = false
    error.value = ''
  } catch (e) {
    if (!current.signal.aborted) error.value = e.message
  } finally {
    if (!current.signal.aborted) loading.value = false
  }
}

function open(id) {
  selected.value = id
  file.value = null
  if (picker.value) picker.value.value = ''
  refresh()
}
async function write(fn, after) {
  if (busy.value || loading.value || uncertain.value) return
  busy.value = true
  try {
    const result = await fn()
    if (disposed) return
    after?.(result)
    file.value = null
    if (picker.value) picker.value.value = ''
    await refresh()
  } catch (e) {
    error.value = e.message
    uncertain.value = !!e.uncertain
  } finally { busy.value = false }
}
function upload() {
  if (!file.value) return
  write(() => api.uploadDocument(file.value, newScope.value, selected.value), result => { selected.value = result.id })
}
function remove() {
  if (window.confirm('永久删除文档、全部版本及索引？')) write(() => api.deleteDocument(selected.value), () => { selected.value = null })
}
async function download(version) {
  try {
    const blob = await api.downloadVersion(doc.value.id, version.number)
    if (disposed) return
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = version.filename
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  } catch (e) { error.value = e.message }
}
onMounted(refresh)
onBeforeUnmount(() => { disposed = true; controller?.abort() })
</script>

<template>
  <section class="panel knowledge">
    <h1>知识文档</h1>
    <p v-if="error" role="alert">{{ error }}</p>
    <button :disabled="busy" @click="refresh">刷新列表与处理进度</button>
    <p v-if="loading" role="status">正在读取文档…</p>
    <fieldset :disabled="busy || loading">
      <template v-if="selected">
        <button @click="open(null)">返回列表</button>
        <template v-if="doc">
          <h2>{{ doc.name }}</h2>
          <p>{{ scopes[doc.scope] }} · 上传账号 #{{ doc.owner_id }} · 生效版本 {{ doc.active_number ?? '暂无' }}</p>
          <div v-if="doc.can_manage">
            <label>访问范围 <select v-model="scope"><option v-for="(label,key) in scopes" :key="key" :value="key">{{ label }}</option></select></label>
            <button :disabled="uncertain || scope === doc.scope" @click="write(() => api.changeScope(doc.id, scope))">保存范围</button>
            <button :disabled="uncertain" @click="remove">删除文档</button>
          </div>
          <ul><li v-for="v in doc.versions" :key="v.id">
            <strong>v{{ v.number }} · {{ v.filename }}</strong> · {{ states[v.state] }} {{ v.progress }}% · {{ v.size }} 字节 · 上传账号 #{{ v.uploader_id }}
            <span v-if="v.error" role="alert">{{ v.error }}</span>
            <button @click="download(v)">下载</button>
            <button v-if="doc.can_manage && v.state === 'failed'" :disabled="uncertain" @click="write(() => api.retryVersion(doc.id,v.number))">重试处理</button>
          </li></ul>
        </template>
      </template>
      <template v-else>
        <ul><li v-for="item in rows.slice(0,20)" :key="item.id"><button @click="open(item.id)">{{ item.name }}</button> · {{ scopes[item.scope] }} · v{{ item.latest_number }}</li></ul>
        <p v-if="!rows.length && !loading && !error">暂无可见文档</p>
        <button :disabled="page === 0" @click="page--; refresh()">上一页</button>
        <span> 第 {{ page + 1 }} 页 </span>
        <button :disabled="rows.length <= 20" @click="page++; refresh()">下一页</button>
      </template>
      <form v-if="!selected || doc?.can_manage" @submit.prevent="upload">
        <h2>{{ selected ? '上传新版本' : '上传文档' }}</h2>
        <label>UTF-8 TXT 或 Markdown，最大 2 MiB <input ref="picker" type="file" accept=".md,.txt" required @change="file = $event.target.files[0]"></label>
        <label v-if="!selected">访问范围 <select v-model="newScope"><option v-for="(label,key) in scopes" :key="key" :value="key">{{ label }}</option></select></label>
        <button :disabled="!file || uncertain">上传</button>
      </form>
    </fieldset>
    <KnowledgeQuestion v-if="!loading && !busy" />
  </section>
</template>

<style scoped>
.knowledge fieldset { border: 0; padding: 0; min-width: 0 }
.knowledge form { display: grid; gap: 12px; justify-items: start; margin-top: 24px }
.knowledge li { margin-block: 12px; overflow-wrap: anywhere }
.knowledge button, .knowledge select { padding: 5px 10px; margin: 4px; font: inherit }
.knowledge [role=alert] { color: #99351d }
</style>
