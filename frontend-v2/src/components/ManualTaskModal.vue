<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{
  activeAction: string | null
}>()

const emit = defineEmits<{
  submit: [rawInput: string]
  close: []
}>()

const manualTaskInput = ref('')
const manualTaskStatus = ref<string | null>(null)

const isBusy = () => props.activeAction !== null

const handleSubmit = () => {
  if (!manualTaskInput.value) return
  emit('submit', manualTaskInput.value)
  manualTaskInput.value = ''
}

defineExpose({ manualTaskStatus })
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-50 flex items-center justify-center">
      <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" @click="emit('close')"></div>
      <div class="relative bg-slate-900 border border-slate-700 rounded-2xl shadow-2xl w-full max-w-lg mx-4">
        <div class="flex items-center justify-between p-5 border-b border-slate-800">
          <h2 class="text-sm font-bold text-cyan-400 uppercase tracking-wider flex items-center">
            <svg class="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
            Add Manual Task
          </h2>
          <button @click="emit('close')" class="text-slate-500 hover:text-slate-300 transition-colors">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>

        <div class="p-5 space-y-4">
          <div>
            <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1.5">Task Description</label>
            <textarea v-model="manualTaskInput" placeholder="Describe the task you want to add... The AI will format it into a structured subtask."
              class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2.5 text-xs focus:ring-1 focus:ring-cyan-500 focus:border-cyan-500 outline-none resize-y min-h-[100px]"></textarea>
          </div>

          <!-- Success feedback -->
          <div v-if="manualTaskStatus" class="bg-emerald-950/30 border border-emerald-900/50 rounded-lg px-3 py-2 text-xs text-emerald-300">
            {{ manualTaskStatus }}
          </div>

          <button @click="handleSubmit" :disabled="isBusy() || !manualTaskInput"
            class="bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-xs font-medium transition-colors flex items-center">
            <svg v-if="activeAction === 'manualTask'" class="animate-spin -ml-1 mr-2 h-4 w-4" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/></svg>
            {{ activeAction === 'manualTask' ? 'Creating...' : 'Create Task' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
