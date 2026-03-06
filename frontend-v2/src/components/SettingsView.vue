<script setup lang="ts">
import { ref, onMounted } from 'vue'
import type { ConfigData, SubagentConfig } from '../types/api'
import { api } from '../api/client'

// Subagent identifiers match backend keys
const SUBAGENTS = ['cls_init', 'attention_sparse', 'attention_detail', 'ffn', 'cls_review', 'synthesis', 'task_format']

const config = ref<ConfigData>({
  OPENAI_API_KEY: '',
  OPENAI_BASE_URL: '',
  DEFAULT_MODEL: '',
  SUBAGENT_CONFIGS: Object.fromEntries(
    SUBAGENTS.map(sa => [sa, { api_key: '', base_url: '', model: '' }])
  ) as Record<string, SubagentConfig>
})

const promptList = ref<string[]>([])
const activePrompt = ref('')
const promptContent = ref('')
const saveStatus = ref('')
const promptSaveStatus = ref('')

const loadConfig = async () => {
  try {
    const data = await api.getConfig()
    config.value = {
      ...data,
      SUBAGENT_CONFIGS: data.SUBAGENT_CONFIGS || {}
    }
    // Initialize empty configs for any missing subagents
    SUBAGENTS.forEach(sa => {
      if (!config.value.SUBAGENT_CONFIGS[sa]) {
        config.value.SUBAGENT_CONFIGS[sa] = { api_key: '', base_url: '', model: '' }
      }
    })
  } catch (e) {
    console.warn("Could not load config", e)
  }
}

const saveConfig = async () => {
  saveStatus.value = 'Saving...'
  try {
    // Clean up empty override values before saving to avoid polluting env
    const cleanedConfigs = {} as Record<string, SubagentConfig>
    for (const [sa, conf] of Object.entries(config.value.SUBAGENT_CONFIGS)) {
       if (conf.api_key || conf.base_url || conf.model) {
          cleanedConfigs[sa] = {
             ...(conf.api_key && {api_key: conf.api_key}),
             ...(conf.base_url && {base_url: conf.base_url}),
             ...(conf.model && {model: conf.model}),
          }
       }
    }

    await api.updateConfig({
      openai_api_key: config.value.OPENAI_API_KEY,
      openai_base_url: config.value.OPENAI_BASE_URL,
      default_model: config.value.DEFAULT_MODEL,
      subagent_configs: cleanedConfigs
    })
    saveStatus.value = 'Saved Successfully!'
    setTimeout(() => saveStatus.value = '', 3000)
  } catch (e) {
    saveStatus.value = 'Error Saving'
  }
}

const loadPromptList = async () => {
  try {
    promptList.value = await api.listPrompts()
    if (promptList.value.length > 0) {
      const first = promptList.value[0]
      if (first) loadPrompt(first)
    }
  } catch (e) {
    console.warn("Could not load prompts list", e)
  }
}

const loadPrompt = async (name: string) => {
  try {
    activePrompt.value = name
    promptSaveStatus.value = ''
    const data = await api.getPrompt(name)
    promptContent.value = data.content
  } catch (e) {
    console.error(e)
  }
}

const savePrompt = async () => {
  promptSaveStatus.value = 'Saving...'
  try {
    await api.updatePrompt(activePrompt.value, promptContent.value)
    promptSaveStatus.value = "Saved successfully!"
    setTimeout(() => { promptSaveStatus.value = '' }, 3000)
  } catch (e) {
    promptSaveStatus.value = "Error saving"
  }
}

onMounted(() => {
  loadConfig()
  loadPromptList()
})
</script>

<template>
  <div class="h-full flex gap-6 animate-fade-in overflow-hidden">

    <!-- API Configurations -->
    <section class="w-1/3 flex flex-col bg-slate-900 rounded-xl border border-slate-800 shadow-sm overflow-hidden min-w-[340px]">
      <div class="p-4 border-b border-slate-800 bg-slate-950 flex justify-between items-center z-10 shrink-0">
        <h2 class="text-sm font-semibold text-slate-100 uppercase tracking-wider">System Settings</h2>
        <button @click="saveConfig" class="bg-blue-600 hover:bg-blue-500 text-white px-4 py-1.5 rounded text-xs font-medium transition-colors">
          {{ saveStatus || 'Save' }}
        </button>
      </div>

      <div class="flex-1 overflow-y-auto custom-scrollbar p-5 space-y-6 bg-slate-900">
        <!-- Global Settings -->
        <div>
           <h3 class="text-xs font-bold text-slate-400 mb-3 border-b border-slate-800/50 pb-1">Global Default API</h3>
           <div class="space-y-3">
              <div>
                <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">Base URL</label>
                <input type="text" v-model="config.OPENAI_BASE_URL" placeholder="https://api.openai.com/v1" class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
              </div>
              <div>
                <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">API Key</label>
                <input type="password" v-model="config.OPENAI_API_KEY" class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
              </div>
              <div>
                <label class="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">Default Model</label>
                <input type="text" v-model="config.DEFAULT_MODEL" placeholder="gpt-4o" class="w-full bg-slate-950 border border-slate-700/50 rounded p-2 text-xs focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
              </div>
           </div>
        </div>

        <!-- Subagent Overrides -->
        <div>
           <h3 class="text-xs font-bold text-slate-400 mb-3 border-b border-slate-800/50 pb-1 flex justify-between items-center">
             Subagent Overrides
             <span class="text-[9px] font-normal text-slate-500 normal-case">(Optional overrides)</span>
           </h3>
           <div class="space-y-4">
              <div v-for="sa in SUBAGENTS" :key="sa" class="bg-slate-950/50 border border-slate-800 rounded p-3 relative group focus-within:ring-1 focus-within:border-blue-500/50">
                 <h4 class="text-[11px] font-mono text-blue-400 mb-2 font-bold">{{ sa }}</h4>
                 <div class="grid grid-cols-2 gap-2 mb-2">
                   <div>
                     <input type="text" :value="config.SUBAGENT_CONFIGS[sa]?.base_url ?? ''" @input="config.SUBAGENT_CONFIGS[sa] = { ...config.SUBAGENT_CONFIGS[sa], base_url: ($event.target as HTMLInputElement).value }" placeholder="Override Base URL" class="w-full bg-slate-900 border border-slate-700/50 rounded p-1.5 text-[10px] placeholder-slate-600 focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
                   </div>
                   <div>
                     <input type="text" :value="config.SUBAGENT_CONFIGS[sa]?.model ?? ''" @input="config.SUBAGENT_CONFIGS[sa] = { ...config.SUBAGENT_CONFIGS[sa], model: ($event.target as HTMLInputElement).value }" placeholder="Override Model" class="w-full bg-slate-900 border border-slate-700/50 rounded p-1.5 text-[10px] placeholder-slate-600 focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
                   </div>
                 </div>
                 <div>
                   <input type="password" :value="config.SUBAGENT_CONFIGS[sa]?.api_key ?? ''" @input="config.SUBAGENT_CONFIGS[sa] = { ...config.SUBAGENT_CONFIGS[sa], api_key: ($event.target as HTMLInputElement).value }" placeholder="Override API Key" class="w-full bg-slate-900 border border-slate-700/50 rounded p-1.5 text-[10px] placeholder-slate-600 focus:ring-1 focus:ring-blue-500 outline-none text-slate-300">
                 </div>
              </div>
           </div>
        </div>
      </div>
    </section>

    <!-- Prompts Editor -->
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
