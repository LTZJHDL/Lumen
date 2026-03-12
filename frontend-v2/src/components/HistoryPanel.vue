<script setup lang="ts">
import type { SessionSnapshot } from '../types/api'

defineProps<{
  snapshots: SessionSnapshot[]
  disabled: boolean
}>()

const emit = defineEmits<{
  restore: [snapshotId: string]
}>()

const formatTime = (value: string) => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString([], { hour12: false, month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <section class="bg-slate-900 rounded-xl border border-slate-800 overflow-hidden flex flex-col min-h-0">
    <div class="px-4 py-3 border-b border-slate-800 bg-slate-950">
      <h2 class="text-sm font-semibold text-slate-100">History</h2>
    </div>

    <div class="flex-1 overflow-y-auto custom-scrollbar p-3 space-y-2">
      <div v-if="snapshots.length === 0" class="text-xs text-slate-500 border border-dashed border-slate-800 rounded-xl p-4 text-center">
        No snapshots yet.
      </div>

      <div v-for="snapshot in snapshots" :key="snapshot.snapshot_id" class="border border-slate-800 rounded-xl p-3 bg-slate-900">
        <div class="flex items-center justify-between gap-3 mb-2">
          <div class="text-[11px] font-semibold text-slate-200">Iteration {{ snapshot.iteration }}</div>
          <button
            @click="emit('restore', snapshot.snapshot_id)"
            :disabled="disabled"
            class="text-[10px] bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-200 px-2 py-1 rounded"
          >
            Restore
          </button>
        </div>
        <div class="flex items-center gap-2 text-[10px] mb-2">
          <span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">{{ snapshot.global_status }}</span>
          <span class="text-slate-500">{{ formatTime(snapshot.created_at) }}</span>
        </div>
        <div class="text-[11px] text-slate-400 line-clamp-2">
          {{ snapshot.final_answer || 'No final answer recorded.' }}
        </div>
      </div>
    </div>
  </section>
</template>
