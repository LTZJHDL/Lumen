<script setup lang="ts">
import { ref } from 'vue'
import DashboardView from './components/DashboardView.vue'
import SettingsView from './components/SettingsView.vue'

const currentTab = ref('dashboard')
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-200 font-sans selection:bg-blue-600 selection:text-white flex flex-col">
    <!-- Header -->
    <header class="bg-slate-900 border-b border-slate-800 sticky top-0 z-50">
      <div class="container mx-auto px-4 py-3 flex justify-between items-center">
        <div class="flex items-center space-x-3">
          <div class="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 to-purple-600 flex items-center justify-center font-bold text-white shadow-lg">L</div>
          <h1 class="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-400">
            Lumen
          </h1>
        </div>
        <nav class="flex space-x-6 text-sm">
          <button @click="currentTab = 'dashboard'" :class="{'text-blue-400 border-b-2 border-blue-500': currentTab === 'dashboard', 'text-slate-400 hover:text-slate-200': currentTab !== 'dashboard'}" class="pb-1 font-medium transition-colors">Dashboard</button>
          <button @click="currentTab = 'settings'" :class="{'text-blue-400 border-b-2 border-blue-500': currentTab === 'settings', 'text-slate-400 hover:text-slate-200': currentTab !== 'settings'}" class="pb-1 font-medium transition-colors">Settings & Prompts</button>
        </nav>
      </div>
    </header>

    <!-- Main Content -->
    <main class="flex-1 container mx-auto px-4 py-6 overflow-hidden flex flex-col">
      <DashboardView v-if="currentTab === 'dashboard'" />
      <SettingsView v-if="currentTab === 'settings'" />
    </main>
  </div>
</template>
