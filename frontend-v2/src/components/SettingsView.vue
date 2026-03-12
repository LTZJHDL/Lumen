<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { ConfigData, SubagentConfig } from '../types/api'
import { api } from '../api/client'

const SUBAGENTS = ['cls_init', 'attention_sparse', 'attention_detail', 'ffn', 'cls_review', 'synthesis', 'task_format']

type SavedSubagentConfig = {
  base_url: string
  model: string
}

type ConfigUpdateRequest = {
  openai_api_key?: string
  openai_base_url: string
  default_model: string
  global_rpm_limit?: number | null
  subagent_configs?: Record<string, SubagentConfig>
}

const createBlankSubagentConfigs = (): Record<string, SubagentConfig> => (
  Object.fromEntries(SUBAGENTS.map((subagent) => [subagent, { api_key: '', base_url: '', model: '' }])) as Record<string, SubagentConfig>
)

const createBlankSavedSubagentConfigs = (): Record<string, SavedSubagentConfig> => (
  Object.fromEntries(SUBAGENTS.map((subagent) => [subagent, { base_url: '', model: '' }])) as Record<string, SavedSubagentConfig>
)

const createBlankKeyPreviews = (): Record<string, string> => (
  Object.fromEntries(SUBAGENTS.map((subagent) => [subagent, ''])) as Record<string, string>
)

const normalizeSubagentConfig = (config?: SubagentConfig): SubagentConfig => ({
  api_key: '',
  base_url: config?.base_url ?? '',
  model: config?.model ?? '',
})

const parseOptionalRpmLimit = (rawValue: string): number | null => {
  if (!rawValue.trim()) return null
  const parsedValue = Number.parseInt(rawValue, 10)
  return Number.isNaN(parsedValue) ? null : parsedValue
}

const config = ref<ConfigData>({
  OPENAI_API_KEY: '',
  OPENAI_BASE_URL: '',
  DEFAULT_MODEL: '',
  GLOBAL_RPM_LIMIT: null,
  SUBAGENT_CONFIGS: createBlankSubagentConfigs(),
})
const savedSubagentConfigs = ref<Record<string, SavedSubagentConfig>>(createBlankSavedSubagentConfigs())
const savedGlobalRpmLimit = ref<number | null>(null)
const storedGlobalApiKeyPreview = ref('')
const storedSubagentApiKeyPreview = ref<Record<string, string>>(createBlankKeyPreviews())
const promptList = ref<string[]>([])
const activePrompt = ref('')
const promptContent = ref('')
const saveStatus = ref('')
const promptSaveStatus = ref('')

const buildSubagentPatch = (): Record<string, SubagentConfig> => {
  const patch: Record<string, SubagentConfig> = {}
  for (const subagent of SUBAGENTS) {
    const current = config.value.SUBAGENT_CONFIGS[subagent] ?? normalizeSubagentConfig()
    const saved = savedSubagentConfigs.value[subagent] ?? { base_url: '', model: '' }
    const nextPatch: SubagentConfig = {}
    if ((current.base_url ?? '') !== saved.base_url) nextPatch.base_url = current.base_url ?? ''
    if ((current.model ?? '') !== saved.model) nextPatch.model = current.model ?? ''
    if (current.api_key) nextPatch.api_key = current.api_key
    if (Object.keys(nextPatch).length > 0) patch[subagent] = nextPatch
  }
  return patch
}

const loadConfig = async () => {
  try {
    const data = await api.getConfig()
    const nextSubagentConfigs = createBlankSubagentConfigs()
    const nextSavedSubagentConfigs = createBlankSavedSubagentConfigs()
    const nextKeyPreviews = createBlankKeyPreviews()

    for (const subagent of SUBAGENTS) {
      const incoming = data.SUBAGENT_CONFIGS?.[subagent] ?? {}
      nextSubagentConfigs[subagent] = normalizeSubagentConfig(incoming)
      nextSavedSubagentConfigs[subagent] = {
        base_url: incoming.base_url ?? '',
        model: incoming.model ?? '',
      }
      nextKeyPreviews[subagent] = incoming.api_key ?? ''
    }

    config.value = {
      OPENAI_API_KEY: '',
      OPENAI_BASE_URL: data.OPENAI_BASE_URL,
      DEFAULT_MODEL: data.DEFAULT_MODEL,
      GLOBAL_RPM_LIMIT: data.GLOBAL_RPM_LIMIT,
      SUBAGENT_CONFIGS: nextSubagentConfigs,
    }
    savedSubagentConfigs.value = nextSavedSubagentConfigs
    savedGlobalRpmLimit.value = data.GLOBAL_RPM_LIMIT
    storedGlobalApiKeyPreview.value = data.OPENAI_API_KEY || ''
    storedSubagentApiKeyPreview.value = nextKeyPreviews
  } catch (error) {
    console.warn('Could not load config', error)
  }
}

const saveConfig = async () => {
  saveStatus.value = 'Saving...'
  try {
    const subagentPatch = buildSubagentPatch()
    const updateRequest: ConfigUpdateRequest = {
      openai_base_url: config.value.OPENAI_BASE_URL,
      default_model: config.value.DEFAULT_MODEL,
    }
    if (config.value.OPENAI_API_KEY) updateRequest.openai_api_key = config.value.OPENAI_API_KEY
    if (config.value.GLOBAL_RPM_LIMIT !== savedGlobalRpmLimit.value) updateRequest.global_rpm_limit = config.value.GLOBAL_RPM_LIMIT
    if (Object.keys(subagentPatch).length > 0) updateRequest.subagent_configs = subagentPatch
    await api.updateConfig(updateRequest)
    await loadConfig()
    saveStatus.value = 'Saved Successfully!'
    setTimeout(() => { saveStatus.value = '' }, 3000)
  } catch (error) {
    console.error(error)
    saveStatus.value = 'Error Saving'
  }
}

const loadPromptList = async () => {
  try {
    promptList.value = await api.listPrompts()
    if (promptList.value.length > 0) {
      const firstPrompt = promptList.value[0]
      if (firstPrompt) {
        await loadPrompt(firstPrompt)
      }
    }
  } catch (error) {
    console.warn('Could not load prompts list', error)
  }
}

const loadPrompt = async (name: string) => {
  try {
    activePrompt.value = name
    promptSaveStatus.value = ''
    const data = await api.getPrompt(name)
    promptContent.value = data.content
  } catch (error) {
    console.error(error)
  }
}

const savePrompt = async () => {
  promptSaveStatus.value = 'Saving...'
  try {
    await api.updatePrompt(activePrompt.value, promptContent.value)
    promptSaveStatus.value = 'Saved successfully!'
    setTimeout(() => { promptSaveStatus.value = '' }, 3000)
  } catch (error) {
    console.error(error)
    promptSaveStatus.value = 'Error saving'
  }
}

onMounted(() => {
  void loadConfig()
  void loadPromptList()
})
</script>

<template>
  <div class="h-full flex gap-6 animate-fade-in overflow-hidden">
    <section class="w-1/3 flex flex-col bg-slate-900 rounded-xl border border-slate-800 shadow-sm overflow-hidden min-w-[340px]">
      <div class="p-4 border-b border-slate-800 bg-slate-950 flex justify-between items-center z-10 shrink-0">
        <h2 class="text-sm font-semibold text-slate-100 uppercase tracking-wider">System Settings</h2>
        <button @click="saveConfig" class="bg-blue-600 hover:bg-blue-500 text-white px-4 py-1.5 rounded text-xs font-medium transition-colors">
          {{ saveStatus || 'Save' }}
        </button>
      </div>

      <div class="flex-1 overflow-y-auto custom-scrollbar p-5 space-y-6 bg-slate-900">
        <div>
          <h3 class="text-xs font-bold text-slate-400 mb-3 border-b border-slate-800/50 pb-1">Global Default API</h3>
          <div class="space-y-3">
            <div>
              <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">Base URL</label>
              <input type="text" v-model="config.OPENAI_BASE_URL" placeholder="https://api.openai.com/v1" class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
            </div>
            <div>
              <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">API Key</label>
              <input type="password" v-model="config.OPENAI_API_KEY" placeholder="Enter a new key to replace the stored key" class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
              <p class="mt-1 text-[10px] text-slate-500">
                <span v-if="storedGlobalApiKeyPreview">Stored key: {{ storedGlobalApiKeyPreview }}. Leave this blank to keep it.</span>
                <span v-else>No API key saved yet.</span>
              </p>
            </div>
            <div>
              <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">Default Model</label>
              <input type="text" v-model="config.DEFAULT_MODEL" placeholder="gpt-4o" class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
            </div>
            <div>
              <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">Global RPM Limit</label>
              <input
                type="number"
                :value="config.GLOBAL_RPM_LIMIT ?? ''"
                @input="config.GLOBAL_RPM_LIMIT = parseOptionalRpmLimit(($event.target as HTMLInputElement).value)"
                min="1"
                placeholder="Blank means unlimited"
                class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300"
              >
              <p class="mt-1 text-[10px] text-slate-500">
                <span v-if="savedGlobalRpmLimit !== null">Current limit: {{ savedGlobalRpmLimit }} requests/minute.</span>
                <span v-else>No global RPM limit. Leave blank to keep it unlimited.</span>
              </p>
            </div>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold text-slate-400 mb-3 border-b border-slate-800/50 pb-1 flex justify-between items-center">
            Subagent Overrides
            <span class="text-[9px] font-normal text-slate-500 normal-case">(Optional overrides)</span>
          </h3>
          <div class="space-y-4">
            <div v-for="subagent in SUBAGENTS" :key="subagent" class="bg-slate-950/50 border border-slate-800 rounded p-3 relative group focus-within:ring-1 focus-within:border-blue-500/50">
              <h4 class="text-[11px] font-mono text-blue-400 mb-2 font-bold">{{ subagent }}</h4>
              <div class="grid grid-cols-2 gap-2 mb-2">
                <div>
                  <input
                    type="text"
                    :value="config.SUBAGENT_CONFIGS[subagent]?.base_url ?? ''"
                    @input="config.SUBAGENT_CONFIGS[subagent] = { ...config.SUBAGENT_CONFIGS[subagent], base_url: ($event.target as HTMLInputElement).value }"
                    placeholder="Override Base URL"
                    class="w-full bg-slate-900 border border-slate-700/50 rounded p-1.5 text-[10px] placeholder-slate-600 focus:ring-1 focus:ring-blue-500 outline-none text-slate-300"
                  >
                </div>
                <div>
                  <input
                    type="text"
                    :value="config.SUBAGENT_CONFIGS[subagent]?.model ?? ''"
                    @input="config.SUBAGENT_CONFIGS[subagent] = { ...config.SUBAGENT_CONFIGS[subagent], model: ($event.target as HTMLInputElement).value }"
                    placeholder="Override Model"
                    class="w-full bg-slate-900 border border-slate-700/50 rounded p-1.5 text-[10px] placeholder-slate-600 focus:ring-1 focus:ring-blue-500 outline-none text-slate-300"
                  >
                </div>
              </div>
              <div>
                <input
                  type="password"
                  :value="config.SUBAGENT_CONFIGS[subagent]?.api_key ?? ''"
                  @input="config.SUBAGENT_CONFIGS[subagent] = { ...config.SUBAGENT_CONFIGS[subagent], api_key: ($event.target as HTMLInputElement).value }"
                  placeholder="Enter a new key to replace the stored override"
                  class="w-full bg-slate-900 border border-slate-700/50 rounded p-1.5 text-[10px] placeholder-slate-600 focus:ring-1 focus:ring-blue-500 outline-none text-slate-300"
                >
                <p class="mt-1 text-[10px] text-slate-500">
                  <span v-if="storedSubagentApiKeyPreview[subagent]">Stored key: {{ storedSubagentApiKeyPreview[subagent] }}. Leave blank to keep it.</span>
                  <span v-else>No override key saved.</span>
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="flex-1 flex flex-col bg-slate-900 rounded-xl border border-slate-800 shadow-sm overflow-hidden">
      <div class="p-4 border-b border-slate-800 bg-slate-950 flex flex-col shrink-0 gap-3">
        <div class="flex justify-between items-center">
          <h2 class="text-sm font-semibold text-slate-100 uppercase tracking-wider">Prompt Lab</h2>
          <div class="flex items-center space-x-3">
            <span v-if="promptSaveStatus" class="text-[11px] text-green-400">{{ promptSaveStatus }}</span>
            <button @click="savePrompt" class="bg-purple-600 hover:bg-purple-500 text-white px-5 py-1.5 rounded text-xs font-medium transition-colors shadow-sm">
              Save Template
            </button>
          </div>
        </div>

        <div class="flex space-x-2 overflow-x-auto pb-1 custom-scrollbar">
          <button v-for="name in promptList" :key="name"
            @click="loadPrompt(name)"
            :class="{'bg-slate-700 text-white shadow-inner border-slate-600': activePrompt === name, 'bg-slate-950 text-slate-400 hover:bg-slate-800 border-slate-800': activePrompt !== name}"
            class="px-3 py-1.5 rounded text-[11px] font-mono whitespace-nowrap transition-colors border">
            {{ name }}.md
          </button>
        </div>
      </div>

      <div class="flex-1 p-0 relative">
        <textarea
          v-model="promptContent"
          class="absolute inset-0 w-full h-full bg-slate-950 border-none p-5 text-[13px] font-mono text-slate-300 focus:ring-0 outline-none resize-none custom-scrollbar leading-relaxed"
          spellcheck="false"
        ></textarea>
      </div>
    </section>
  </div>
</template>
