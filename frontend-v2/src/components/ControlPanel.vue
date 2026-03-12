<script setup lang="ts">
import { computed } from 'vue'
import type { SessionState } from '../types/api'

const props = defineProps<{
  userGoal: string
  sessionState: SessionState | null
  requestPending: string | null
  autoRunSteps: number
  topK: number
  preserveFinalAnswer: boolean
}>()

const emit = defineEmits<{
  'update:userGoal': [value: string]
  'update:autoRunSteps': [value: number]
  'update:topK': [value: number]
  'update:preserveFinalAnswer': [value: boolean]
  start: []
  step: []
  auto: []
  stop: []
  reset: []
  updateTopK: []
}>()

const activeJob = computed(() => {
  const job = props.sessionState?.current_job
  if (!job) return null
  return ['QUEUED', 'RUNNING'].includes(job.status) ? job : null
})

const hasSession = computed(() => props.sessionState !== null)
const isLocked = computed(() => activeJob.value !== null || props.requestPending !== null)
const currentStatus = computed(() => props.sessionState?.global_status ?? 'IDLE')
const iteration = computed(() => props.sessionState?.iteration ?? 0)
</script>

<template>
  <section class="bg-slate-900 rounded-xl p-5 shadow-sm border border-slate-800 shrink-0">
    <div class="flex items-center justify-between mb-3 gap-3">
      <div>
        <h2 class="text-sm font-semibold text-slate-100 uppercase tracking-wider">Global Objectives</h2>
        <p v-if="sessionState" class="text-[11px] text-slate-500 mt-1">{{ sessionState.title }} · {{ sessionState.session_id }}</p>
        <p v-else class="text-[11px] text-slate-500 mt-1">Create or select a session to begin.</p>
      </div>
      <div v-if="activeJob" class="text-[11px] px-3 py-1.5 rounded-lg bg-emerald-950/40 border border-emerald-900/50 text-emerald-300">
        {{ activeJob.job_type }} · {{ activeJob.status }}
        <span v-if="activeJob.progress_total">({{ activeJob.progress_current }}/{{ activeJob.progress_total }})</span>
      </div>
    </div>

    <textarea
      :value="userGoal"
      @input="emit('update:userGoal', ($event.target as HTMLTextAreaElement).value)"
      :disabled="!hasSession"
      placeholder="Describe the complex task..."
      class="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-sm focus:ring-1 focus:ring-blue-500 focus:border-blue-500 outline-none resize-y min-h-[60px] disabled:opacity-40"
    ></textarea>

    <div class="mt-4 flex flex-wrap gap-3 items-center">
      <button
        @click="emit('start')"
        :disabled="!hasSession || isLocked || !userGoal"
        class="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm"
      >
        {{ currentStatus === 'IDLE' ? 'Initialize Task' : 'Add Delta Tasks' }}
      </button>

      <label v-if="hasSession" class="flex items-center space-x-1.5 text-xs text-slate-400 cursor-pointer select-none">
        <input
          type="checkbox"
          :checked="preserveFinalAnswer"
          @change="emit('update:preserveFinalAnswer', ($event.target as HTMLInputElement).checked)"
          class="rounded border-slate-600 bg-slate-800 text-blue-500 focus:ring-blue-500 focus:ring-offset-0 w-3.5 h-3.5"
        >
        <span>Keep old answer as reference</span>
      </label>

      <button
        @click="emit('step')"
        :disabled="!hasSession || isLocked || currentStatus === 'IDLE'"
        class="bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm"
      >
        Step Iteration
      </button>

      <div class="flex items-center space-x-2 bg-slate-950 border border-slate-700 px-3 py-1.5 rounded-lg">
        <span class="text-xs text-slate-400 font-medium">Steps:</span>
        <input
          type="number"
          :value="autoRunSteps"
          @input="emit('update:autoRunSteps', Number(($event.target as HTMLInputElement).value))"
          min="1"
          max="50"
          :disabled="!hasSession || isLocked"
          class="w-12 bg-transparent text-sm text-slate-200 outline-none text-center disabled:opacity-50"
        >
      </div>

      <div class="flex items-center space-x-2 bg-slate-950 border border-slate-700 px-3 py-1.5 rounded-lg">
        <span class="text-xs text-slate-400 font-medium">Top-K:</span>
        <input
          type="number"
          :value="topK"
          @input="emit('update:topK', Number(($event.target as HTMLInputElement).value))"
          min="1"
          max="20"
          :disabled="!hasSession || isLocked"
          @change="emit('updateTopK')"
          class="w-12 bg-transparent text-sm text-slate-200 outline-none text-center disabled:opacity-50"
        >
      </div>

      <button
        v-if="!activeJob || activeJob.job_type !== 'AUTO_RUN'"
        @click="emit('auto')"
        :disabled="!hasSession || isLocked || currentStatus === 'IDLE'"
        class="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm"
      >
        Auto Run
      </button>
      <button
        v-else
        @click="emit('stop')"
        class="bg-red-600 hover:bg-red-500 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm"
      >
        Stop ({{ activeJob.progress_current }}/{{ activeJob.progress_total }})
      </button>

      <button
        @click="emit('reset')"
        :disabled="!hasSession || isLocked || currentStatus === 'IDLE'"
        class="bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-slate-300 px-4 py-2 rounded-lg text-sm font-medium transition-colors shadow-sm"
      >
        Reset
      </button>

      <div class="ml-auto text-xs bg-slate-950 px-4 py-2 rounded-lg border border-slate-800 flex items-center space-x-3 shadow-inner">
        <div>
          <span class="text-slate-500">Status:</span>
          <span
            :class="{
              'text-blue-400': currentStatus === 'RUNNING',
              'text-green-400': currentStatus === 'CONVERGED',
              'text-yellow-500': currentStatus === 'IDLE',
              'text-orange-400': currentStatus === 'INITIALIZING'
            }"
            class="font-bold ml-1"
          >
            {{ currentStatus }}
          </span>
        </div>
        <div class="h-3 w-px bg-slate-700"></div>
        <div><span class="text-slate-500">Iter:</span> <span class="text-slate-200 font-mono ml-1">{{ iteration }}</span></div>
      </div>
    </div>
  </section>
</template>
