<script setup lang="ts">
import MarkdownIt from 'markdown-it'

const props = defineProps<{
  content: string
}>()

const md = new MarkdownIt({
  html: false,
  linkify: true,
  typographer: true,
  breaks: true,
})
</script>

<template>
  <div class="markdown-body prose prose-invert prose-sm max-w-none" v-html="md.render(props.content)"></div>
</template>

<style scoped>
.markdown-body :deep(h1) { @apply text-lg font-bold text-slate-100 mt-4 mb-2; }
.markdown-body :deep(h2) { @apply text-base font-bold text-slate-200 mt-3 mb-2; }
.markdown-body :deep(h3) { @apply text-sm font-semibold text-slate-200 mt-2 mb-1; }
.markdown-body :deep(p) { @apply text-sm text-slate-300 leading-relaxed mb-2; }
.markdown-body :deep(ul) { @apply list-disc list-inside text-sm text-slate-300 mb-2 space-y-1; }
.markdown-body :deep(ol) { @apply list-decimal list-inside text-sm text-slate-300 mb-2 space-y-1; }
.markdown-body :deep(li) { @apply text-sm text-slate-300; }
.markdown-body :deep(code) { @apply bg-slate-800 text-emerald-300 px-1.5 py-0.5 rounded text-xs font-mono; }
.markdown-body :deep(pre) { @apply bg-slate-950 border border-slate-800 rounded-lg p-3 mb-3 overflow-x-auto; }
.markdown-body :deep(pre code) { @apply bg-transparent p-0 text-slate-300; }
.markdown-body :deep(blockquote) { @apply border-l-2 border-slate-600 pl-3 text-slate-400 italic my-2; }
.markdown-body :deep(table) { @apply w-full text-sm border-collapse mb-3; }
.markdown-body :deep(th) { @apply bg-slate-800 text-slate-200 px-3 py-1.5 text-left border border-slate-700; }
.markdown-body :deep(td) { @apply px-3 py-1.5 border border-slate-800 text-slate-300; }
.markdown-body :deep(a) { @apply text-blue-400 underline hover:text-blue-300; }
.markdown-body :deep(hr) { @apply border-slate-700 my-3; }
</style>
