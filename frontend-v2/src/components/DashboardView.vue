<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from '../api/client'
import type { SessionSnapshot, SessionState, SessionSummary, TokenEmbedding } from '../types/api'
import ControlPanel from './ControlPanel.vue'
import CopyRawButton from './CopyRawButton.vue'
import HistoryPanel from './HistoryPanel.vue'
import InspectorPanel from './InspectorPanel.vue'
import ManualTaskModal from './ManualTaskModal.vue'
import MarkdownRenderer from './MarkdownRenderer.vue'
import ReferenceModal from './ReferenceModal.vue'
import SessionSidebar from './SessionSidebar.vue'
import TokenGrid from './TokenGrid.vue'

const sessions = ref<SessionSummary[]>([])
const selectedSessionId = ref<string | null>(null)
const selectedSession = ref<SessionState | null>(null)
const historySnapshots = ref<SessionSnapshot[]>([])
const selectedToken = ref<TokenEmbedding | null>(null)
const userGoal = ref('')
const autoRunSteps = ref(5)
const topK = ref(3)
const preserveFinalAnswer = ref(true)
const requestPending = ref<string | null>(null)
const lastError = ref<string | null>(null)
const showRefModal = ref(false)
const showManualTaskModal = ref(false)
const manualTaskModalRef = ref<InstanceType<typeof ManualTaskModal> | null>(null)
const goalDirty = ref(false)
let pollInterval: ReturnType<typeof setInterval> | null = null

const currentJob = computed(() => {
  const job = selectedSession.value?.current_job
  if (!job) return null
  return ['QUEUED', 'RUNNING'].includes(job.status) ? job : null
})

const uiBusy = computed(() => requestPending.value !== null || currentJob.value !== null)
const jobFailureMessage = computed(() => {
  const job = selectedSession.value?.current_job
  if (!job || job.status !== 'FAILED') return null
  return job.last_error ? `${job.job_type} failed: ${job.last_error}` : `${job.job_type} failed.`
})

const workTokens = computed(() => {
  const tokens = selectedSession.value?.tokens ?? {}
  return Object.fromEntries(Object.entries(tokens).filter(([, token]) => !token.is_reference)) as Record<string, TokenEmbedding>
})

const referenceTokens = computed(() => {
  const tokens = selectedSession.value?.tokens ?? {}
  return Object.fromEntries(Object.entries(tokens).filter(([, token]) => token.is_reference)) as Record<string, TokenEmbedding>
})

async function refreshSessions() {
  const data = await api.listSessions()
  sessions.value = data.sessions
  if (!selectedSessionId.value && sessions.value.length > 0) {
    selectedSessionId.value = sessions.value[0]?.session_id ?? null
  }
  if (selectedSessionId.value && !sessions.value.some((session) => session.session_id === selectedSessionId.value)) {
    selectedSessionId.value = sessions.value[0]?.session_id ?? null
    selectedToken.value = null
    goalDirty.value = false
  }
}

async function refreshSelectedSession() {
  if (!selectedSessionId.value) {
    selectedSession.value = null
    historySnapshots.value = []
    userGoal.value = ''
    return
  }
  const state = await api.getSession(selectedSessionId.value)
  selectedSession.value = state
  topK.value = state.top_k
  if (!goalDirty.value) {
    userGoal.value = state.global_goal
  }
  if (selectedToken.value) {
    selectedToken.value = state.tokens[selectedToken.value.token_id] ?? null
  }
}

async function refreshHistory() {
  if (!selectedSessionId.value) {
    historySnapshots.value = []
    return
  }
  historySnapshots.value = (await api.getHistory(selectedSessionId.value)).snapshots
}

async function refreshAll() {
  try {
    await refreshSessions()
    if (selectedSessionId.value) {
      await Promise.all([refreshSelectedSession(), refreshHistory()])
    }
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  }
}

async function createSession() {
  requestPending.value = 'createSession'
  lastError.value = null
  try {
    const state = await api.createSession({})
    selectedSessionId.value = state.session_id
    goalDirty.value = false
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function deleteSession(sessionId: string) {
  if (!window.confirm('Delete this session and its history?')) return
  requestPending.value = 'deleteSession'
  lastError.value = null
  try {
    await api.deleteSession(sessionId)
    if (selectedSessionId.value === sessionId) {
      selectedSessionId.value = null
      selectedSession.value = null
      selectedToken.value = null
      goalDirty.value = false
    }
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function selectSession(sessionId: string) {
  selectedSessionId.value = sessionId
  selectedToken.value = null
  goalDirty.value = false
  await refreshAll()
}

async function startTask() {
  if (!selectedSessionId.value || !userGoal.value) return
  requestPending.value = 'start'
  lastError.value = null
  try {
    goalDirty.value = false
    await api.startSession(selectedSessionId.value, {
      user_goal: userGoal.value,
      preserve_final_answer: preserveFinalAnswer.value,
    })
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function runIteration() {
  if (!selectedSessionId.value) return
  requestPending.value = 'step'
  lastError.value = null
  try {
    await api.iterateSession(selectedSessionId.value)
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function runAuto() {
  if (!selectedSessionId.value) return
  requestPending.value = 'auto'
  lastError.value = null
  try {
    await api.autoRunSession(selectedSessionId.value, { max_steps: autoRunSteps.value })
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function stopAutoRun() {
  if (!selectedSessionId.value) return
  requestPending.value = 'stop'
  try {
    await api.stopSession(selectedSessionId.value)
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function resetSession() {
  if (!selectedSessionId.value) return
  requestPending.value = 'reset'
  lastError.value = null
  try {
    await api.resetSession(selectedSessionId.value)
    selectedToken.value = null
    goalDirty.value = false
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function updateTopK() {
  if (!selectedSessionId.value) return
  const value = Math.max(1, Math.min(topK.value || 3, 20))
  topK.value = value
  try {
    await api.updateEngineConfig(selectedSessionId.value, { top_k: value })
    await refreshSelectedSession()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  }
}

async function restoreSnapshot(snapshotId: string) {
  if (!selectedSessionId.value) return
  requestPending.value = 'restore'
  lastError.value = null
  try {
    goalDirty.value = false
    await api.restoreSnapshot(selectedSessionId.value, snapshotId)
    selectedToken.value = null
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function addReferenceToken(title: string, content: string) {
  if (!selectedSessionId.value) return
  requestPending.value = 'addReference'
  lastError.value = null
  try {
    await api.addReferenceToken(selectedSessionId.value, { title, content })
    showRefModal.value = false
    await refreshAll()
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

async function createManualTask(rawInput: string) {
  if (!selectedSessionId.value) return
  requestPending.value = 'manualTask'
  lastError.value = null
  try {
    const data = await api.createManualTask(selectedSessionId.value, { raw_input: rawInput })
    if (manualTaskModalRef.value) {
      manualTaskModalRef.value.manualTaskStatus = `Task created: ${data.core_task_definition}`
    }
    await refreshAll()
    setTimeout(() => {
      showManualTaskModal.value = false
      if (manualTaskModalRef.value) {
        manualTaskModalRef.value.manualTaskStatus = null
      }
    }, 1500)
  } catch (error: unknown) {
    lastError.value = error instanceof Error ? error.message : String(error)
  } finally {
    requestPending.value = null
  }
}

function selectToken(token: TokenEmbedding) {
  selectedToken.value = token
}

function updateGoal(value: string) {
  userGoal.value = value
  goalDirty.value = true
}

onMounted(async () => {
  await refreshAll()
  pollInterval = setInterval(() => {
    void refreshAll()
  }, 3000)
})

onUnmounted(() => {
  if (pollInterval) clearInterval(pollInterval)
})
</script>

<template>
  <div class="h-full flex gap-4 min-h-0 animate-fade-in relative">
    <div class="w-80 shrink-0 flex flex-col gap-4 min-h-0">
      <SessionSidebar
        :sessions="sessions"
        :selectedSessionId="selectedSessionId"
        :pendingAction="requestPending"
        @create="createSession"
        @select="selectSession"
        @delete="deleteSession"
      />
      <HistoryPanel :snapshots="historySnapshots" :disabled="uiBusy" @restore="restoreSnapshot" />
    </div>

    <div class="flex-1 min-w-0 flex flex-col gap-4">
      <div v-if="lastError" class="bg-red-950/50 border border-red-900/50 rounded-xl px-4 py-3 text-sm text-red-300 flex items-center justify-between shrink-0">
        <span>{{ lastError }}</span>
        <button @click="lastError = null" class="text-red-400 hover:text-red-200 ml-4 text-xs font-bold">DISMISS</button>
      </div>

      <div v-if="jobFailureMessage" class="bg-amber-950/40 border border-amber-900/60 rounded-xl px-4 py-3 text-sm text-amber-200 shrink-0">
        {{ jobFailureMessage }}
      </div>

      <ControlPanel
        :userGoal="userGoal"
        :sessionState="selectedSession"
        :requestPending="requestPending"
        :autoRunSteps="autoRunSteps"
        :topK="topK"
        :preserveFinalAnswer="preserveFinalAnswer"
        @update:userGoal="updateGoal"
        @update:autoRunSteps="autoRunSteps = $event"
        @update:topK="topK = $event"
        @update:preserveFinalAnswer="preserveFinalAnswer = $event"
        @start="startTask"
        @step="runIteration"
        @auto="runAuto"
        @stop="stopAutoRun"
        @reset="resetSession"
        @updateTopK="updateTopK"
      />

      <section v-if="selectedSession?.final_answer" class="bg-emerald-950/30 border border-emerald-900/50 rounded-xl p-5 shadow-sm shrink-0">
        <div class="flex items-center justify-between gap-3 mb-2">
          <h2 class="text-xs font-bold text-emerald-400 uppercase tracking-wider">System Converged - Final Answer</h2>
          <CopyRawButton :content="selectedSession.final_answer" />
        </div>
        <MarkdownRenderer :content="selectedSession.final_answer" />
      </section>

      <div class="flex-1 flex gap-4 min-h-0 overflow-hidden">
        <TokenGrid
          :workTokens="workTokens"
          :referenceTokens="referenceTokens"
          :selectedTokenId="selectedToken?.token_id ?? null"
          :disabled="!selectedSession || uiBusy"
          @selectToken="selectToken"
          @addReference="showRefModal = true"
          @addManualTask="showManualTaskModal = true"
        />
        <InspectorPanel :selectedToken="selectedToken" />
      </div>
    </div>

    <ReferenceModal
      v-if="showRefModal"
      :activeAction="requestPending"
      @submit="addReferenceToken"
      @close="showRefModal = false"
    />

    <ManualTaskModal
      v-if="showManualTaskModal"
      ref="manualTaskModalRef"
      :activeAction="requestPending"
      @submit="createManualTask"
      @close="showManualTaskModal = false"
    />
  </div>
</template>


