<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { askQuestion, openSource } from '../api/rag.js'

const props = defineProps({ taskId: { type: Number, default: null } })
const question = ref(''), result = ref(null), source = ref(null), busy = ref(false)
const error = ref(''), loadingSource = ref(false)
let controller, sourceController, retryId

function clearAnswer() {
  sourceController?.abort()
  source.value = null
  loadingSource.value = false
  result.value = null
  error.value = ''
}
function edit() {
  retryId = null
  clearAnswer()
}
async function ask() {
  if (busy.value || !question.value.trim()) return
  clearAnswer()
  const current = controller = new AbortController()
  busy.value = true
  try {
    retryId ??= crypto.randomUUID()
    const data = await askQuestion(question.value.trim(), props.taskId, retryId, current.signal)
    if (current.signal.aborted) return
    result.value = data
    retryId = null
  } catch (e) {
    if (current.signal.aborted) return
    error.value = e.message
    if (e.status && !e.message.includes('正在处理') && e.code !== 'INVALID_RESPONSE') retryId = null
  } finally {
    if (!current.signal.aborted) busy.value = false
  }
}
async function open(citation) {
  sourceController?.abort()
  const current = sourceController = new AbortController()
  source.value = null
  loadingSource.value = true
  error.value = ''
  try {
    const data = await openSource(citation, current.signal)
    if (!current.signal.aborted) source.value = data
  } catch (e) {
    if (!current.signal.aborted) {
      error.value = e.message
      if ([403, 404].includes(e.status)) result.value = null
    }
  } finally {
    if (!current.signal.aborted) loadingSource.value = false
  }
}
onBeforeUnmount(() => { controller?.abort(); sourceController?.abort() })
</script>

<template>
  <section class="question-panel" aria-label="知识问答">
    <h2>{{ taskId ? '查询任务关联知识' : '知识问答' }}</h2>
    <form @submit.prevent="ask">
      <label>问题<textarea v-model="question" rows="2" maxlength="1000" required :disabled="busy" @input="edit" /></label>
      <button :disabled="busy || !question.trim()">{{ busy ? '正在检索…' : '提问' }}</button>
    </form>
    <p v-if="error" role="alert">{{ error }}</p>
    <div v-if="result" aria-live="polite">
      <p class="answer">{{ result.answer }}</p>
      <ol v-if="result.citations.length"><li v-for="(c,i) in result.citations" :key="c.chunk_id">
        {{ c.name }} · v{{ c.version }} · 片段 {{ c.ordinal }} · 第 {{ c.line_start }}–{{ c.line_end }} 行 {{ c.section }}
        <button @click="open(c)">打开来源 [{{ i + 1 }}]</button>
      </li></ol>
    </div>
    <p v-if="loadingSource" role="status">正在读取来源…</p>
    <article v-if="source"><h3>{{ source.name }} · v{{ source.version }} · 片段 {{ source.ordinal }}</h3>
      <p>第 {{ source.line_start }}–{{ source.line_end }} 行 {{ source.section }}</p>
      <pre>{{ source.text }}</pre>
    </article>
  </section>
</template>

<style scoped>
.question-panel { margin-block: 1.25rem; border-top: 1px solid #cbd5df; padding-top: 1rem }
.question-panel form, .question-panel label { display: grid; gap: .5rem }
.question-panel button { justify-self: start }
.question-panel textarea { font: inherit; max-width: 100%; padding: .5rem }
.answer, pre { white-space: pre-wrap; overflow-wrap: anywhere }
[role=alert] { color: #99351d }
</style>
