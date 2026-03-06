<script setup lang="ts">
import type { TokenEmbedding } from '../types/api'
import MarkdownRenderer from './MarkdownRenderer.vue'

defineProps<{
  selectedToken: TokenEmbedding | null
}>()

const formatTime = (ts: string) => {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    return d.toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }) + '.' + String(d.getMilliseconds()).padStart(3, '0')
  } catch {
    return ts
  }
}

const iterationFromTitle = (title: string): string | null => {
  const match = title.match(/Previous Answer \(Iter (\d+)\)/)
  return match ? match[1] ?? null : null
}
</script>

<template>
  <section class="w-96 flex flex-col bg-slate-900 rounded-xl border border-slate-800 overflow-hidden shrink-0">
    <div class="p-3 bg-slate-950 border-b border-slate-800 shrink-0 shadow-sm z-10">
      <h2 class="text-sm font-semibold text-slate-100 flex items-center">
        <svg class="w-4 h-4 mr-2 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
        Inspector
      </h2>
    </div>

    <div v-if="!selectedToken" class="flex-1 flex items-center justify-center p-6 text-center text-xs text-slate-500 opacity-60">
      Select a token to inspect its CoT, result, and history.
    </div>

    <div v-else class="flex-1 overflow-y-auto p-4 custom-scrollbar bg-slate-900 relative">
      <div class="mb-5">
        <div class="flex items-center space-x-2 mb-1">
          <div class="text-[9px] text-blue-400 font-mono bg-blue-950/30 inline-block px-1.5 py-0.5 rounded">ID: {{ selectedToken.token_id }}</div>
          <span v-if="selectedToken.is_reference"
            class="text-[9px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400">REF</span>
          <span v-if="iterationFromTitle(selectedToken.core.task_definition)"
            class="text-[8px] font-mono font-bold px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/20">
            Iter {{ iterationFromTitle(selectedToken.core.task_definition) }}
          </span>
        </div>
        <h3 class="text-sm font-bold text-slate-200 leading-snug mb-2">{{ selectedToken.core.task_definition }}</h3>

        <!-- Previous Answer note -->
        <div v-if="iterationFromTitle(selectedToken.core.task_definition)"
          class="text-[10px] text-purple-300/70 bg-purple-950/20 border border-purple-900/30 rounded px-2 py-1.5 mb-2">
          This is a snapshot of the system's final answer from a previous iteration, preserved as a reference token for context.
        </div>

        <p class="text-xs text-slate-400 bg-slate-950 rounded border border-slate-800/60 p-2.5 leading-relaxed">{{ selectedToken.detail.full_task_description }}</p>
      </div>

      <div v-if="selectedToken.detail.current_result" class="mb-5">
        <div class="text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-2">Current Result</div>
        <div class="bg-emerald-950/40 border border-emerald-900/50 rounded-lg p-3 shadow-inner">
          <MarkdownRenderer :content="selectedToken.detail.current_result" />
        </div>
      </div>

      <div>
        <div class="text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-3">Commit Tree</div>
        <div class="relative pl-3 border-l-2 border-slate-800/80 space-y-5 pb-2">
          <div v-for="commit in selectedToken.detail.commit_history" :key="commit.commit_id" class="relative group">
            <div class="absolute -left-[17px] top-1 w-2.5 h-2.5 rounded-full bg-slate-600 ring-4 ring-slate-900 transition-colors group-hover:bg-blue-400"></div>
            <div class="flex items-center space-x-2 mb-1">
              <span class="text-[9px] font-mono text-slate-500">{{ formatTime(commit.timestamp) }}</span>
              <span class="text-[9px] uppercase tracking-wider font-bold px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">{{ commit.action }}</span>
              <span class="text-[9px] text-slate-600">{{ commit.author }}</span>
            </div>
            <p class="text-[11px] text-slate-200 font-semibold mb-1">{{ commit.summary }}</p>
            <p class="text-[10px] text-slate-400 leading-relaxed whitespace-pre-wrap font-mono bg-slate-950 p-2 rounded border border-slate-800/50">{{ commit.diff_details }}</p>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
