<script setup lang="ts">
import type { TokenEmbedding, TokenFilter } from '../types/api'
import { ref, computed } from 'vue'

const props = defineProps<{
  workTokens: Record<string, TokenEmbedding>
  referenceTokens: Record<string, TokenEmbedding>
  selectedTokenId: string | null
  activeAction: string | null
}>()

const emit = defineEmits<{
  selectToken: [token: TokenEmbedding]
  addReference: []
  addManualTask: []
}>()

const filter = ref<TokenFilter>('all')

const filteredTokens = computed(() => {
  if (filter.value === 'work') return props.workTokens
  if (filter.value === 'ref') return props.referenceTokens
  return { ...props.workTokens, ...props.referenceTokens }
})

const totalCount = computed(() => Object.keys(props.workTokens).length + Object.keys(props.referenceTokens).length)
const workCount = computed(() => Object.keys(props.workTokens).length)
const refCount = computed(() => Object.keys(props.referenceTokens).length)

const iterationFromTitle = (title: string): string | null => {
  const match = title.match(/Previous Answer \(Iter (\d+)\)/)
  return match ? match[1] ?? null : null
}
</script>

<template>
  <section class="flex-1 flex flex-col min-w-0 bg-slate-900/50 rounded-xl border border-slate-800 p-4">
    <!-- Header with filter buttons and action buttons -->
    <div class="flex items-center justify-between mb-4 border-b border-slate-800 pb-2 shrink-0">
      <div class="flex items-center space-x-2">
        <h2 class="text-sm font-semibold text-slate-100">Tokens</h2>

        <!-- Filter buttons -->
        <div class="flex bg-slate-950 rounded-lg border border-slate-800 p-0.5 ml-2">
          <button @click="filter = 'all'"
            :class="filter === 'all' ? 'bg-slate-700 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'"
            class="px-2.5 py-0.5 rounded text-[10px] font-medium transition-colors">
            All <span class="opacity-60">{{ totalCount }}</span>
          </button>
          <button @click="filter = 'work'"
            :class="filter === 'work' ? 'bg-slate-700 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'"
            class="px-2.5 py-0.5 rounded text-[10px] font-medium transition-colors">
            Work <span class="opacity-60">{{ workCount }}</span>
          </button>
          <button @click="filter = 'ref'"
            :class="filter === 'ref' ? 'bg-amber-900/50 text-amber-200 shadow-sm' : 'text-slate-400 hover:text-slate-200'"
            class="px-2.5 py-0.5 rounded text-[10px] font-medium transition-colors">
            Ref <span class="opacity-60">{{ refCount }}</span>
          </button>
        </div>
      </div>

      <div class="flex items-center space-x-2">
        <button @click="emit('addReference')"
          class="bg-amber-600/80 hover:bg-amber-500 text-white px-3 py-1.5 rounded-lg text-[11px] font-medium transition-colors shadow-sm flex items-center">
          <svg class="w-3.5 h-3.5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/></svg>
          Add Reference
        </button>
        <button @click="emit('addManualTask')"
          class="bg-cyan-600/80 hover:bg-cyan-500 text-white px-3 py-1.5 rounded-lg text-[11px] font-medium transition-colors shadow-sm flex items-center">
          <svg class="w-3.5 h-3.5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
          Add Task
        </button>
      </div>
    </div>

    <div class="flex-1 overflow-y-auto custom-scrollbar pr-2 space-y-3">
      <div v-if="Object.keys(filteredTokens).length === 0" class="flex items-center justify-center h-full text-sm text-slate-500 italic border-2 border-dashed border-slate-800 rounded-xl">
        {{ filter === 'all' ? 'No tokens initialized.' : filter === 'work' ? 'No work tokens.' : 'No reference tokens.' }}
      </div>

      <div v-for="(token, id) in filteredTokens" :key="id"
           class="bg-slate-900 border rounded-xl overflow-hidden cursor-pointer transition-all hover:shadow-md relative group flex flex-col"
           :class="{
             'border-blue-900/50 hover:border-blue-500 shadow-blue-500/10': selectedTokenId === token.token_id,
             'border-amber-800/30 hover:border-amber-600/50': selectedTokenId !== token.token_id && token.is_reference,
             'border-slate-800 hover:border-slate-600': selectedTokenId !== token.token_id && !token.is_reference
           }"
           @click="emit('selectToken', token)">
        <!-- Left border color indicator -->
        <div class="absolute inset-y-0 left-0 w-1 transition-colors"
             :class="{
               'bg-amber-500': token.is_reference,
               'bg-green-500': !token.is_reference && token.status==='CACHED',
               'bg-blue-500': !token.is_reference && token.status==='ACTIVE',
               'bg-yellow-500': !token.is_reference && token.status==='VERIFYING',
               'bg-red-500': !token.is_reference && token.status==='FAILED'
             }"></div>
        <!-- Reference token subtle background -->
        <div class="p-3 pl-4" :class="{'bg-amber-950/10': token.is_reference}">
          <div class="flex justify-between items-start mb-1 h-5">
            <h3 class="font-semibold text-xs truncate pr-3" :class="token.is_reference ? 'text-amber-200' : 'text-slate-200'" :title="token.core.task_definition">{{ token.core.task_definition }}</h3>
            <div class="flex items-center space-x-1.5 shrink-0">
              <!-- Iteration badge for "Previous Answer" tokens -->
              <span v-if="iterationFromTitle(token.core.task_definition)"
                class="text-[8px] font-mono font-bold px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/20">
                Iter {{ iterationFromTitle(token.core.task_definition) }}
              </span>
              <!-- REF badge -->
              <span v-if="token.is_reference"
                class="text-[9px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400">
                REF
              </span>
              <!-- Status badge (work tokens only) -->
              <span v-else class="text-[9px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded"
                    :class="{'bg-green-500/10 text-green-400': token.status==='CACHED', 'bg-blue-500/10 text-blue-400': token.status==='ACTIVE', 'bg-yellow-500/10 text-yellow-500': token.status==='VERIFYING'}">
                {{ token.status }}
              </span>
            </div>
          </div>
          <p class="text-[11px] text-slate-400 line-clamp-2 leading-snug">{{ token.core.current_summary }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
