<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { FileText, LoaderCircle, MessageCircle, Send, Trash2, Upload } from 'lucide-vue-next'
import { askDocuments, deleteDocument, listDocuments, processDocument, uploadDocument } from '../../services/documentService'
import type { DocumentRecord, DocumentSource } from '../../services/documentService'

type Message = { role: 'user' | 'assistant'; content: string; sources?: DocumentSource[] }
const documents = ref<DocumentRecord[]>([])
const messages = ref<Message[]>([])
const question = ref('')
const loading = ref(false)
const uploading = ref(false)
const error = ref('')
const fileInput = ref<HTMLInputElement | null>(null)
const readyCount = computed(() => documents.value.filter(doc => doc.status === 'COMPLETED').length)

async function refresh() {
  try { documents.value = await listDocuments(); error.value = '' }
  catch (reason) { error.value = (reason as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Could not load documents. Check that the backend is running.' }
}

async function upload(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  if (!file.name.toLowerCase().endsWith('.pdf')) { error.value = 'Choose a PDF file.'; return }
  uploading.value = true; error.value = ''
  try {
    let doc = await uploadDocument(file)
    documents.value = [doc, ...documents.value]
    doc = await processDocument(doc.id)
    documents.value = documents.value.map(item => item.id === doc.id ? doc : item)
  } catch (reason) {
    const detail = (reason as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    error.value = detail || 'Upload or processing failed. You can retry processing from the document list.'
    await refresh()
  } finally { uploading.value = false; if (fileInput.value) fileInput.value.value = '' }
}

async function reprocess(doc: DocumentRecord) {
  documents.value = documents.value.map(item => item.id === doc.id ? { ...item, status: 'PROCESSING' } : item)
  try { const updated = await processDocument(doc.id); documents.value = documents.value.map(item => item.id === doc.id ? updated : item) }
  catch (reason) { error.value = (reason as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Processing failed.'; await refresh() }
}

async function remove(doc: DocumentRecord) {
  try { await deleteDocument(doc.id); documents.value = documents.value.filter(item => item.id !== doc.id) }
  catch { error.value = 'Could not delete this document.' }
}

async function ask() {
  const text = question.value.trim()
  if (!text || loading.value) return
  messages.value.push({ role: 'user', content: text }); question.value = ''; loading.value = true; error.value = ''
  try { const result = await askDocuments(text); messages.value.push({ role: 'assistant', content: result.answer, sources: result.sources }) }
  catch (reason) { error.value = (reason as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Could not reach the document assistant.' }
  finally { loading.value = false }
}

onMounted(refresh)
</script>

<template>
  <section class="mx-auto grid w-full max-w-6xl gap-6 text-left lg:grid-cols-[0.9fr_1.1fr]">
    <div class="space-y-5">
      <header><p class="text-sm font-semibold uppercase tracking-wide text-blue-600">Milestone 4</p><h2 class="mt-1 text-2xl font-bold text-slate-900">Document Intelligence</h2><p class="mt-2 text-sm text-slate-500">Upload statements and ask questions grounded in their contents.</p></header>
      <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <input ref="fileInput" class="sr-only" type="file" accept="application/pdf,.pdf" @change="upload" />
        <button :disabled="uploading" class="flex w-full flex-col items-center rounded-xl border-2 border-dashed border-blue-200 bg-blue-50/50 px-4 py-8 text-center hover:border-blue-400 disabled:opacity-60" @click="fileInput?.click()">
          <LoaderCircle v-if="uploading" class="mb-3 animate-spin text-blue-600" :size="26" /><Upload v-else class="mb-3 text-blue-600" :size="26" />
          <span class="font-semibold text-slate-800">{{ uploading ? 'Processing PDF…' : 'Upload a PDF' }}</span><span class="mt-1 text-xs text-slate-500">Text PDFs up to 20 MB · scanned PDF OCR is not available yet</span>
        </button>
      </div>
      <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div class="mb-4 flex items-center justify-between"><h3 class="font-semibold text-slate-900">Your documents</h3><span class="text-xs text-slate-500">{{ readyCount }} ready</span></div>
        <div v-if="documents.length === 0" class="py-8 text-center text-sm text-slate-500"><FileText class="mx-auto mb-2 text-slate-300" />No documents yet. Upload a PDF to get started.</div>
        <ul v-else class="space-y-3">
          <li v-for="doc in documents" :key="doc.id" class="flex items-start gap-3 rounded-xl bg-slate-50 p-3">
            <FileText class="mt-0.5 shrink-0 text-blue-600" :size="18" /><div class="min-w-0 flex-1"><p class="break-all text-sm font-medium text-slate-800">{{ doc.filename }}</p><p class="mt-1 text-xs text-slate-500">{{ doc.page_count ? `${doc.page_count} pages · ` : '' }}{{ doc.status }}<span v-if="doc.error_message"> · {{ doc.error_message }}</span></p>
              <button v-if="doc.status === 'PENDING' || doc.status === 'FAILED'" class="mt-1 text-xs font-semibold text-blue-700 underline" @click="reprocess(doc)">Process / retry</button>
            </div><button class="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600" aria-label="Delete document" @click="remove(doc)"><Trash2 :size="16" /></button>
          </li>
        </ul>
      </div>
    </div>

    <section class="flex min-h-[620px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <header class="flex items-center gap-3 border-b border-slate-100 px-5 py-4"><div class="rounded-xl bg-blue-50 p-2 text-blue-700"><MessageCircle :size="20" /></div><div><h3 class="font-semibold text-slate-900">Ask your documents</h3><p class="text-xs text-slate-500">{{ readyCount ? 'Answers include source pages' : 'Process a document before asking' }}</p></div></header>
      <div class="flex-1 space-y-4 overflow-y-auto bg-slate-50/50 p-4" aria-live="polite">
        <div v-if="messages.length === 0" class="mx-auto mt-14 max-w-sm text-center"><MessageCircle class="mx-auto mb-3 text-blue-300" :size="30" /><p class="font-semibold text-slate-800">Ask a question about your financial PDFs</p><p class="mt-2 text-sm text-slate-500">For example: “What was the closing balance on page 2?”</p></div>
        <article v-for="(message, index) in messages" :key="index" class="ml-auto max-w-[92%] rounded-2xl p-4 text-sm leading-6" :class="message.role === 'user' ? 'bg-blue-600 text-white' : 'mr-auto border border-slate-200 bg-white text-slate-800'"><p class="whitespace-pre-wrap">{{ message.content }}</p><div v-if="message.sources?.length" class="mt-4 border-t border-slate-100 pt-3"><p class="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Sources</p><div v-for="(source, sourceIndex) in message.sources" :key="sourceIndex" class="mb-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600"><p class="font-semibold text-slate-800">{{ source.document_name }} · Page {{ source.page_number }}</p><p class="mt-1 line-clamp-3">{{ source.excerpt }}</p></div></div></article>
        <div v-if="loading" class="flex items-center gap-2 text-sm text-slate-500"><LoaderCircle class="animate-spin" :size="16" /> Finding relevant passages…</div>
      </div>
      <div class="border-t border-slate-100 p-4"><p v-if="error" role="alert" class="mb-3 rounded-lg bg-red-50 p-2 text-sm text-red-700">{{ error }}</p><form class="flex gap-2" @submit.prevent="ask"><input v-model="question" maxlength="4000" placeholder="Ask about your uploaded documents…" class="min-w-0 flex-1 rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-blue-400" /><button :disabled="loading || !question.trim() || !readyCount" class="grid size-11 shrink-0 place-items-center rounded-xl bg-blue-600 text-white disabled:bg-slate-300" aria-label="Send question"><Send :size="17" /></button></form><p class="mt-2 text-center text-[11px] text-slate-400">Answers use retrieved document text and may need verification.</p></div>
    </section>
  </section>
</template>
