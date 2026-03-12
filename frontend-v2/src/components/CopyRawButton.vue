<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'

const props = defineProps<{
  content: string
  disabled?: boolean
}>()

const status = ref<'idle' | 'success' | 'error'>('idle')
let resetTimer: ReturnType<typeof setTimeout> | null = null

const label = computed(() => {
  if (status.value === 'success') return 'Copied'
  if (status.value === 'error') return 'Copy failed'
  return 'Copy Raw'
})

async function copyRaw() {
  if (props.disabled) return
  try {
    await navigator.clipboard.writeText(props.content)
    status.value = 'success'
  } catch {
    status.value = 'error'
  }
  if (resetTimer) clearTimeout(resetTimer)
  resetTimer = setTimeout(() => {
    status.value = 'idle'
    resetTimer = null
  }, 1500)
}

onUnmounted(() => {
  if (resetTimer) clearTimeout(resetTimer)
})
</script>

<template>
  <button
    @click="copyRaw"
    :disabled="disabled"
    class="text-[10px] px-2.5 py-1 rounded-lg border border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-500 hover:text-white disabled:opacity-40 transition-colors"
  >
    {{ label }}
  </button>
</template>
