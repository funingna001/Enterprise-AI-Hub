<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import KnowledgeQuestion from './KnowledgeQuestion.vue'
import { availableDocuments, linkDocument, taskDocuments } from '../api/rag.js'

const props = defineProps({ taskId: { type: Number, required: true }, canEdit: Boolean })
const links = ref([]), choices = ref([]), selected = ref(''), busy = ref(false), error = ref('')
const ready = ref(false)
const options = computed(() => choices.value.filter(doc => !links.value.some(link => link.id === doc.id)))
let controller = new AbortController(), disposed = false
async function refresh() {
  controller.abort()
  const current = controller = new AbortController()
  ready.value = false
  error.value = ''
  selected.value = ''
  try {
    const [linked, available] = await Promise.all([taskDocuments(props.taskId, current.signal),
      props.canEdit ? availableDocuments(current.signal) : []])
    if (current.signal.aborted) return
    links.value = linked
    choices.value = available
    ready.value = true
  } catch (e) {
    if (!current.signal.aborted) error.value = e.message
  }
}
async function write(id, attach) {
  if (!ready.value || busy.value || !id) return
  busy.value = true
  try {
    await linkDocument(props.taskId, id, attach)
    if (!disposed) await refresh()
  } catch (e) {
    if (!disposed) { ready.value = false; error.value = e.message }
  } finally { busy.value = false }
}
onMounted(refresh)
onBeforeUnmount(() => { disposed = true; controller.abort() })
</script>

<template>
  <section aria-label="关联知识文档">
    <h3>关联知识文档</h3>
    <p v-if="error" role="alert">{{ error }} <button @click="refresh">刷新关联</button></p>
    <p v-else-if="!ready" role="status">正在读取关联…</p>
    <template v-else>
      <ul v-if="links.length"><li v-for="d in links" :key="d.id">{{ d.name }}
        <button v-if="canEdit" :disabled="busy" @click="write(d.id, false)">解除关联</button>
      </li></ul>
      <p v-else>暂无可见的关联文档</p>
      <form v-if="canEdit" @submit.prevent="write(selected, true)">
        <label>可关联文档 <select v-model="selected" :disabled="busy"><option value="">选择文档</option>
          <option v-for="d in options" :key="d.id" :value="d.id">{{ d.name }}</option></select></label>
        <button :disabled="busy || !selected">关联</button>
      </form>
      <KnowledgeQuestion v-if="!busy" :task-id="taskId" />
    </template>
  </section>
</template>
