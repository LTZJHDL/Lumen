<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{
  activeAction: string | null
}>()

const emit = defineEmits<{
  submit: [title: string, content: string]
  close: []
}>()

const refTitle = ref('')
const refContent = ref('')

const isBusy = () => props.activeAction !== null

const handleSubmit = () => {
  if (!refTitle.value || !refContent.value) return
  emit('submit', refTitle.value, refContent.value)
  refTitle.value = ''
  refContent.value = ''
}
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-50 flex items-center justify-center">
      <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" @click="emit('close')"></div>
      <div class="relative bg-slate-900 border border-slate-700 rounded-2xl shadow-2xl w-full max-w-lg mx-4">
        <div class="flex items-center justify-between p-5 border-b border-slate-800">
          <h2 class="text-sm font-bold text-amber-400 uppercase tracking-wider flex items-center">
            <svg class="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/></svg>
            Add Reference
          </h2>
          <button @click="emit('close')" class="text-slate-500 hover:text-slate-300 transition-colors">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>

        <div class="p-5 space-y-4">
          <div class="bg-slate-950/50 rounded-lg border border-slate-800/50 p-4 space-y-3">
            <input v-model="refTitle" placeholder="Title (e.g., API docs, background info)"
              class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs focus:ring-1 focus:ring-amber-500 focus:border-amber-500 outline-none">
            <textarea v-model="refContent" placeholder="Content / known information..."
              class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs focus:ring-1 focus:ring-amber-500 focus:border-amber-500 outline-none resize-y min-h-[80px]"></textarea>
            <button @click="handleSubmit" :disabled="isBusy() || !refTitle || !refContent"
              class="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-xs font-medium transition-colors">
              {{ activeAction === 'addRef' ? 'Adding...' : 'Add Reference' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
