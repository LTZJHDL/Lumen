<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import type { SystemState, TokenEmbedding } from '../types/api'
import { api } from '../api/client'
import ControlPanel from './ControlPanel.vue'
import TokenGrid from './TokenGrid.vue'
import InspectorPanel from './InspectorPanel.vue'
import ReferenceModal from './ReferenceModal.vue'
import ManualTaskModal from './ManualTaskModal.vue'
import MarkdownRenderer from './MarkdownRenderer.vue'

const userGoal = ref('')
const autoRunSteps = ref(5)
const topK = ref(3)
const autoRunProgress = ref(0)
const preserveFinalAnswer = ref(true)
const showRefModal = ref(false)
const showManualTaskModal = ref(false)
const manualTaskModalRef = ref<InstanceType<typeof ManualTaskModal> | null>(null)
// Tracks which action is running
const activeAction = ref<string | null>(null)
const lastError = ref<string | null>(null)
const systemState = ref<SystemState>({
  iteration: 0,
  global_status: 'IDLE',
  global_goal: '',
  final_answer: null,
  top_k: 3,
  tokens: {}
})
const selectedToken = ref<TokenEmbedding | null>(null)
let pollInterval: ReturnType<typeof setInterval> | null = null

const isBusy = () => activeAction.value !== null

// Computed: split tokens into work tokens and reference tokens
const workTokens = computed(() => {
  return Object.fromEntries(
    Object.entries(systemState.value.tokens).filter(([, t]) => !t.is_reference)
  ) as Record<string, TokenEmbedding>
})

const referenceTokens = computed(() => {
  return Object.fromEntries(
    Object.entries(systemState.value.tokens).filter(([, t]) => t.is_reference)
  ) as Record<string, TokenEmbedding>
})

const fetchState = async () => {
  try {
    systemState.value = await api.getState()
    if (systemState.value.global_goal && !userGoal.value) {
      userGoal.value = systemState.value.global_goal
    }
    if (systemState.value.top_k && topK.value !== systemState.value.top_k) {
      topK.value = systemState.value.top_k
    }
    if (selectedToken.value && systemState.value.tokens[selectedToken.value.token_id]) {
      selectedToken.value = systemState.value.tokens[selectedToken.value.token_id] ?? null
    }
  } catch (e) {
    console.error("Failed to fetch state:", e)
  }
}

const startTask = async () => {
  if (!userGoal.value) return
  activeAction.value = 'init'
  lastError.value = null
  try {
    await api.start({ user_goal: userGoal.value, preserve_final_answer: preserveFinalAnswer.value })
    await fetchState()
  } catch (e: unknown) {
    lastError.value = e instanceof Error ? e.message : String(e)
  } finally {
    activeAction.value = null
  }
}

const runIteration = async () => {
  activeAction.value = 'step'
  lastError.value = null
  try {
    await api.iterate()
    await fetchState()
  } catch (e: unknown) {
    lastError.value = e instanceof Error ? e.message : String(e)
  } finally {
    activeAction.value = null
  }
}

const runAuto = async () => {
  activeAction.value = 'auto'
  autoRunProgress.value = 0
  lastError.value = null
  try {
    for (let i = 0; i < autoRunSteps.value; i++) {
      if (activeAction.value !== 'auto') break
      autoRunProgress.value = i + 1
      const data = await api.iterate()
      await fetchState()
      if (data.is_converged || systemState.value.global_status === 'CONVERGED') break
    }
  } catch (e: unknown) {
    lastError.value = e instanceof Error ? e.message : String(e)
  } finally {
    activeAction.value = null
    autoRunProgress.value = 0
  }
}

const stopAutoRun = () => {
  activeAction.value = null
}

const resetEngine = async () => {
  activeAction.value = 'reset'
  lastError.value = null
  try {
    await api.reset()
    selectedToken.value = null
    userGoal.value = ''
    await fetchState()
  } catch (e) {
    console.error(e)
  } finally {
    activeAction.value = null
  }
}

const updateTopK = async () => {
  const val = Math.max(1, Math.min(topK.value || 3, 20))
  topK.value = val
  try {
    await api.updateEngineConfig({ top_k: val })
  } catch (e) {
    console.error("Failed to update top_k:", e)
  }
}

const addReferenceToken = async (title: string, content: string) => {
  activeAction.value = 'addRef'
  lastError.value = null
  try {
    await api.addReferenceToken({ title, content })
    showRefModal.value = false
    await fetchState()
  } catch (e: unknown) {
    lastError.value = e instanceof Error ? e.message : String(e)
  } finally {
    activeAction.value = null
  }
}

const createManualTask = async (rawInput: string) => {
  activeAction.value = 'manualTask'
  lastError.value = null
  try {
    const data = await api.createManualTask({ raw_input: rawInput })
    if (manualTaskModalRef.value) {
      manualTaskModalRef.value.manualTaskStatus = `Task created: ${data.core_task_definition}`
    }
    await fetchState()
    setTimeout(() => {
      showManualTaskModal.value = false
      if (manualTaskModalRef.value) {
        manualTaskModalRef.value.manualTaskStatus = null
      }
    }, 1500)
  } catch (e: unknown) {
    lastError.value = e instanceof Error ? e.message : String(e)
  } finally {
    activeAction.value = null
  }
}

const selectToken = (token: TokenEmbedding) => {
  selectedToken.value = token
}

onMounted(() => {
  fetchState()
  pollInterval = setInterval(() => {
    if (['RUNNING', 'INITIALIZING'].includes(systemState.value.global_status) && !isBusy()) {
      fetchState()
    }
  }, 3000)
})

onUnmounted(() => {
  if (pollInterval) clearInterval(pollInterval)
})
</script>

<template>
  <div class="h-full flex flex-col space-y-4 animate-fade-in relative">

    <!-- Error Banner -->
    <div v-if="lastError" class="bg-red-950/50 border border-red-900/50 rounded-xl px-4 py-3 text-sm text-red-300 flex items-center justify-between shrink-0">
      <span>{{ lastError }}</span>
      <button @click="lastError = null" class="text-red-400 hover:text-red-200 ml-4 text-xs font-bold">DISMISS</button>
    </div>

    <!-- Controls Section -->
    <ControlPanel
      :userGoal="userGoal"
      :systemState="systemState"
      :activeAction="activeAction"
      :autoRunSteps="autoRunSteps"
      :topK="topK"
      :autoRunProgress="autoRunProgress"
      :preserveFinalAnswer="preserveFinalAnswer"
      @update:userGoal="userGoal = $event"
      @update:autoRunSteps="autoRunSteps = $event"
      @update:topK="topK = $event"
      @update:preserveFinalAnswer="preserveFinalAnswer = $event"
      @start="startTask"
      @step="runIteration"
      @auto="runAuto"
      @stop="stopAutoRun"
      @reset="resetEngine"
      @updateTopK="updateTopK"
    />

    <!-- Final Answer Highlight -->
    <section v-if="systemState.final_answer" class="bg-emerald-950/30 border border-emerald-900/50 rounded-xl p-5 shadow-sm shrink-0">
       <h2 class="text-xs font-bold text-emerald-400 uppercase tracking-wider mb-2 flex items-center">
         <svg class="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
         System Converged - Final Answer
       </h2>
       <MarkdownRenderer :content="systemState.final_answer" />
    </section>

    <!-- Lower Split -->
    <div class="flex-1 flex gap-4 min-h-0 overflow-hidden">

      <!-- Tokens Grid -->
      <TokenGrid
        :workTokens="workTokens"
        :referenceTokens="referenceTokens"
        :selectedTokenId="selectedToken?.token_id ?? null"
        :activeAction="activeAction"
        @selectToken="selectToken"
        @addReference="showRefModal = true"
        @addManualTask="showManualTaskModal = true"
      />

      <!-- Inspector Panel -->
      <InspectorPanel :selectedToken="selectedToken" />
    </div>

    <!-- Reference Modal -->
    <ReferenceModal
      v-if="showRefModal"
      :activeAction="activeAction"
      @submit="addReferenceToken"
      @close="showRefModal = false"
    />

    <!-- Manual Task Modal -->
    <ManualTaskModal
      v-if="showManualTaskModal"
      ref="manualTaskModalRef"
      :activeAction="activeAction"
      @submit="createManualTask"
      @close="showManualTaskModal = false"
    />
  </div>
</template>
