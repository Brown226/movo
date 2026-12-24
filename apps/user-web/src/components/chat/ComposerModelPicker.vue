<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useLocale } from '../../composables/i18n'
import { reasoningMessages } from '../../locales/reasoningMessages'
import ComposerReasoningPanel from './ComposerReasoningPanel.vue'
import type { ChatModelOption } from '../../api/models'
const props = defineProps<{
  level?: string
  models: ChatModelOption[]
  selectedModelId: string
  modelSelectorLabel: string
  modelLoadError?: string
  running: boolean
  blocked?: boolean
  open: boolean
}>()
const emit = defineEmits<{
  (e: 'effort', level: string): void
  (e: 'toggle'): void
  (e: 'select', modelId: string): void
}>()
const root = ref<HTMLElement | null>(null)
const { locale } = useLocale()
const policy = computed(() => props.models.find(m => m.id === props.selectedModelId)?.reasoning)
const effort = computed(() => policy.value?.labels?.[props.level || policy.value.defaultLevel] || reasoningMessages[props.level || policy.value?.defaultLevel || 'default']?.[locale.value])
const list = ref(false)
const trigger = ref<HTMLButtonElement>()
const disabled = computed(() => props.blocked || (props.running && !policy.value))
watch(() => props.open, () => { list.value = false })
watch(() => props.running, () => { if (props.open) emit('toggle') })
function escape() {
  if (!props.open) return
  emit('toggle')
  trigger.value?.focus()
}
function showModels() {
  if (props.running) return
  list.value = true
  nextTick(() => root.value?.querySelector<HTMLButtonElement>('[data-model]')?.focus())
}
defineExpose({ root })
</script>

<template>
<div ref="root" class="relative min-w-0" @keydown.esc.stop="escape">
  <button
    ref="trigger" :aria-expanded="open"
    type="button"
    class="composer-model-trigger group flex h-8 max-w-[220px] items-center gap-1 px-2 transition-colors focus:outline-none"
    :class="[disabled ? 'cursor-not-allowed opacity-70' : 'cursor-pointer', { 'effort-pill': policy }]"
    :title="modelLoadError || modelSelectorLabel"
    :disabled="disabled"
    @click="emit('toggle')"
  >
    <span class="truncate text-left">{{ modelSelectorLabel }}</span>
    <span v-if="policy" class="shrink-0 text-slate-500">{{ effort }}</span>
    <svg v-else class="h-3 w-3 shrink-0 text-slate-400" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <path d="M6 12l4-4 4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
  </button>
  <ComposerReasoningPanel v-if="open && policy && !list" :model="modelSelectorLabel" :running="running"
    :labels="policy.labels" :levels="policy.levels" :default-level="policy.defaultLevel" :level="level || ''"
    @change="emit('effort', $event)" @models="showModels" />
  <div
    v-else-if="open && !running"
    class="composer-model-menu absolute bottom-9 right-0 z-40 w-[300px] max-w-[calc(100vw-80px)] max-h-[min(340px,50vh)] overflow-y-auto border py-1.5"
  >
    <button v-if="models.length === 0" type="button" class="flex w-full items-center gap-3 px-3.5 py-2.5 text-left" @click="emit('select', '')">
      <span class="min-w-0 flex-1"><span class="block truncate text-sm font-medium text-slate-800">{{ modelSelectorLabel }}</span></span>
    </button>
    <button
      v-for="model in models" data-model
      :key="model.id"
      type="button"
      class="composer-model-option flex w-full items-center gap-3 px-3.5 py-2.5 text-left transition-colors"
      :class="{ 'is-selected': model.id === selectedModelId }"
      @click="emit('select', model.id)"
    >
      <span class="min-w-0 flex-1">
        <span class="flex min-w-0 items-center gap-2">
          <span class="truncate text-sm font-medium text-slate-900">{{ model.displayName || model.modelName }}</span>
        </span>
        <span class="block truncate text-xs text-slate-500">{{ model.providerName }}</span>
      </span>
      <svg v-if="model.id === selectedModelId" class="h-4 w-4 shrink-0 text-blue-600" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M5 10.5l3 3L15 6.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
    </button>
  </div>
</div>
</template>

<style scoped>
.composer-model-trigger {
  color: var(--app-text-secondary);
  background: transparent;
}
.effort-pill {
  border-radius: 8px;
  background: transparent;
  color: var(--app-text-secondary);
  font-size: 12.5px;
}
.effort-pill:hover, .effort-pill[aria-expanded=true], .composer-model-trigger:hover {
  background: var(--app-surface-2);
  color: var(--app-text);
}
html.theme-dark .composer-model-option .text-slate-900 { color: var(--app-text); }
html.theme-dark .composer-model-option .text-slate-500 { color: var(--app-text-muted); }
.composer-model-option:hover { background: var(--app-surface-2); }
.composer-model-option.is-selected { background: var(--app-primary-soft); }
</style>
