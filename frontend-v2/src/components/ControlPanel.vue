<script setup lang="ts">
import type { SystemState } from '../types/api'

defineProps<{
  userGoal: string
  systemState: SystemState
  activeAction: string | null
  autoRunSteps: number
  topK: number
  autoRunProgress: number
  preserveFinalAnswer: boolean
}>()

const emit = defineEmits<{
  'update:userGoal': [value: string]
  'update:autoRunSteps': [value: number]
  'update:topK': [value: number]
  'update:preserveFinalAnswer': [value: boolean]
  'start': []
  'step': []
  'auto': []
  'stop': []
  'reset': []
  'updateTopK': []
}>()

const isBusy = (action: string | null) => action !== null
</script>

<template>
  <section class="bg-slate-900 rounded-xl p-5 shadow-sm border border-slate-800 shrink-0">
    <h2 class="text-sm font-semibold mb-3 text-slate-100 uppercase tracking-wider">Global Objectives</h2>
    <textarea
      :value="userGoal"
      @input="emit('update:userGoal', ($event.target as HTMLTextAreaElement).value)"
      placeholder="Describe the complex task..."
      class="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-sm focus:ring-1 focus:ring-blue-500 focus:border-blue-500 outline-none resize-y min-h-[60px]"></textarea>

    <div class="mt-4 flex flex-wrap gap-3 items-center">
      <!-- Initialize / Add Delta Tasks -->
      <button @click="emit('start')" :disabled="isBusy(activeAction) || !userGoal"
        class="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm flex items-center">
        <svg v-if="activeAction === 'init'" class="animate-spin -ml-1 mr-2 h-4 w-4" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/></svg>
        {{ activeAction === 'init' ? 'Initializing...' : systemState.global_status === 'IDLE' ? 'Initialize Task' : 'Add Delta Tasks' }}
      </button>

      <!-- Keep old answer checkbox (only shown when not IDLE) -->
      <label v-if="systemState.global_status !== 'IDLE'" class="flex items-center space-x-1.5 text-xs text-slate-400 cursor-pointer select-none">
        <input type="checkbox" :checked="preserveFinalAnswer" @change="emit('update:preserveFinalAnswer', ($event.target as HTMLInputElement).checked)" class="rounded border-slate-600 bg-slate-800 text-blue-500 focus:ring-blue-500 focus:ring-offset-0 w-3.5 h-3.5">
        <span>Keep old answer as reference</span>
      </label>

      <!-- Step Iteration -->
      <button @click="emit('step')" :disabled="isBusy(activeAction) || systemState.global_status === 'IDLE'"
        class="bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm flex items-center">
        <svg v-if="activeAction === 'step'" class="animate-spin -ml-1 mr-2 h-4 w-4" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/></svg>
        {{ activeAction === 'step' ? 'Iterating...' : 'Step Iteration' }}
      </button>

      <!-- Auto Steps Config -->
      <div class="flex items-center space-x-2 bg-slate-950 border border-slate-700 px-3 py-1.5 rounded-lg">
         <span class="text-xs text-slate-400 font-medium">Steps:</span>
         <input type="number" :value="autoRunSteps" @input="emit('update:autoRunSteps', Number(($event.target as HTMLInputElement).value))" min="1" max="50" :disabled="isBusy(activeAction)" class="w-12 bg-transparent text-sm text-slate-200 outline-none text-center disabled:opacity-50">
      </div>

      <!-- Top-K Config -->
      <div class="flex items-center space-x-2 bg-slate-950 border border-slate-700 px-3 py-1.5 rounded-lg">
         <span class="text-xs text-slate-400 font-medium">Top-K:</span>
         <input type="number" :value="topK" @input="emit('update:topK', Number(($event.target as HTMLInputElement).value))" min="1" max="20" :disabled="isBusy(activeAction)" @change="emit('updateTopK')" class="w-12 bg-transparent text-sm text-slate-200 outline-none text-center disabled:opacity-50">
      </div>

      <!-- Auto Run / Stop -->
      <button v-if="activeAction !== 'auto'" @click="emit('auto')"
        :disabled="isBusy(activeAction) || systemState.global_status === 'IDLE'"
        class="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm">
        Auto Run
      </button>
      <button v-else @click="emit('stop')"
        class="bg-red-600 hover:bg-red-500 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm flex items-center">
        <svg class="animate-spin -ml-1 mr-2 h-4 w-4" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/></svg>
        Stop ({{ autoRunProgress }}/{{ autoRunSteps }})
      </button>

      <!-- Reset -->
      <button @click="emit('reset')" :disabled="isBusy(activeAction) || systemState.global_status === 'IDLE'"
        class="bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-slate-300 px-4 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm flex items-center">
        <svg v-if="activeAction === 'reset'" class="animate-spin -ml-1 mr-2 h-4 w-4" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/></svg>
        {{ activeAction === 'reset' ? 'Resetting...' : 'Reset' }}
      </button>

      <!-- Status -->
      <div class="ml-auto text-xs bg-slate-950 px-4 py-2 rounded-lg border border-slate-800 flex items-center space-x-3 shadow-inner">
        <div><span class="text-slate-500">Status:</span>
          <span :class="{'text-blue-400': systemState.global_status === 'RUNNING', 'text-green-400': systemState.global_status === 'CONVERGED', 'text-yellow-500': systemState.global_status === 'IDLE', 'text-orange-400': systemState.global_status === 'INITIALIZING'}" class="font-bold ml-1">{{ systemState.global_status }}</span>
        </div>
        <div class="h-3 w-px bg-slate-700"></div>
        <div><span class="text-slate-500">Iter:</span> <span class="text-slate-200 font-mono ml-1">{{ systemState.iteration }}</span></div>
      </div>
    </div>
  </section>
</template>
