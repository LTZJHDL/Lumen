<script setup lang="ts">
import { computed } from 'vue'
import type { SessionJob, SessionSummary } from '../types/api'

const props = defineProps<{
  sessions: SessionSummary[]
  selectedSessionId: string | null
  pendingAction: string | null
}>()

const emit = defineEmits<{
  create: []
  select: [sessionId: string]
  delete: [sessionId: string]
}>()

const formatTime = (value: string) => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
}

const isRunningJob = (job: SessionJob | null) => job !== null && ['QUEUED', 'RUNNING'].includes(job.status)

const activeCount = computed(() => props.sessions.filter((session) => isRunningJob(session.current_job)).length)
const createDisabled = computed(() => props.pendingAction !== null)

const isDeleteDisabled = (session: SessionSummary) => createDisabled.value || isRunningJob(session.current_job)
const selectSession = (sessionId: string) => emit('select', sessionId)
</script>

<template>
  <section class="w-80 shrink-0 bg-slate-900 rounded-xl border border-slate-800 overflow-hidden flex flex-col">
    <div class="p-4 border-b border-slate-800 bg-slate-950">
      <div class="flex items-center justify-between mb-3 gap-3">
        <div>
          <h2 class="text-sm font-semibold text-slate-100">Sessions</h2>
          <p class="text-[11px] text-slate-500 mt-1">{{ sessions.length }} total · {{ activeCount }} active</p>
        </div>
        <button
          @click="emit('create')"
          :disabled="createDisabled"
          class="inline-flex items-center justify-center min-w-[6.5rem] bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white px-3 py-1.5 rounded-lg text-[11px] font-medium"
        >
          New Session
        </button>
      </div>
    </div>

    <div class="flex-1 overflow-y-auto custom-scrollbar p-3 space-y-2">
      <div v-if="sessions.length === 0" class="text-xs text-slate-500 border border-dashed border-slate-800 rounded-xl p-4 text-center">
        No sessions yet.
      </div>

      <div
        v-for="session in sessions"
        :key="session.session_id"
        class="w-full rounded-xl border p-3 transition-colors cursor-pointer"
        :class="session.session_id === selectedSessionId ? 'border-blue-500 bg-blue-950/30' : 'border-slate-800 bg-slate-900 hover:border-slate-600'"
        role="button"
        tabindex="0"
        @click="selectSession(session.session_id)"
        @keydown.enter.prevent="selectSession(session.session_id)"
        @keydown.space.prevent="selectSession(session.session_id)"
      >
        <div class="flex items-start justify-between gap-2 mb-2">
          <div class="min-w-0">
            <div class="text-sm font-semibold text-slate-100 truncate">{{ session.title }}</div>
            <div class="text-[10px] text-slate-500 mt-1 truncate">{{ session.session_id }}</div>
          </div>
          <button
            @click.stop="emit('delete', session.session_id)"
            :disabled="isDeleteDisabled(session)"
            class="inline-flex items-center justify-center rounded-md border border-red-900/50 bg-red-950/30 px-2 py-1 text-[10px] font-medium text-red-300 hover:bg-red-950/50 disabled:opacity-40 disabled:hover:bg-red-950/30"
          >
            Delete
          </button>
        </div>

        <div class="flex items-center gap-2 mb-2 text-[10px] flex-wrap">
          <span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 font-semibold">{{ session.global_status }}</span>
          <span v-if="session.current_job" class="px-1.5 py-0.5 rounded bg-emerald-950/40 text-emerald-300 font-semibold">
            {{ session.current_job.job_type }} · {{ session.current_job.status }}
          </span>
        </div>

        <div class="text-[11px] text-slate-400 line-clamp-2 leading-relaxed mb-2">
          {{ session.global_goal || 'No goal yet.' }}
        </div>

        <div class="flex items-center justify-between text-[10px] text-slate-500">
          <span>Iter {{ session.iteration }}</span>
          <span>{{ formatTime(session.updated_at) }}</span>
        </div>
      </div>
    </div>
  </section>
</template>
