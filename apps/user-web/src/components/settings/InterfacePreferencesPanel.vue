<script setup lang="ts">
import { computed } from 'vue'
import { t } from '../../composables/i18n'
import {
  chatFontSize,
  messageDensity,
  type ChatFontSize,
  type MessageDensity,
} from '../../composables/usePersonalPreferences'

const props = defineProps<{ sidebarCollapsed: boolean }>()
const emit = defineEmits<{ (e: 'select-sidebar-collapsed', collapsed: boolean): void }>()

const fontOptions = computed<Array<{ value: ChatFontSize; label: string }>>(() => [
  { value: 'small', label: t('prefs.font_size.small') },
  { value: 'medium', label: t('prefs.font_size.medium') },
  { value: 'large', label: t('prefs.font_size.large') },
])

const densityOptions = computed<Array<{ value: MessageDensity; label: string }>>(() => [
  { value: 'comfortable', label: t('prefs.density.comfortable') },
  { value: 'compact', label: t('prefs.density.compact') },
])
</script>

<template>
  <div class="space-y-5">
    <div>
      <div class="mb-2 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('prefs.font_size') }}</div>
      <p class="mb-2 text-xs text-[var(--app-text-muted)]">{{ t('prefs.font_size.desc') }}</p>
      <div class="inline-flex w-full max-w-xs rounded-xl bg-[var(--app-surface-2)] p-1">
        <button
          v-for="option in fontOptions"
          :key="option.value"
          type="button"
          class="h-9 flex-1 rounded-lg text-sm font-medium transition-colors"
          :class="chatFontSize === option.value
            ? 'bg-[var(--app-surface)] font-semibold text-[#2563eb] shadow-sm'
            : 'text-[var(--app-text-secondary)] hover:text-[var(--app-text)]'"
          :aria-pressed="chatFontSize === option.value"
          @click="chatFontSize = option.value"
        >
          {{ option.label }}
        </button>
      </div>
    </div>

    <div>
      <div class="mb-2 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('prefs.density') }}</div>
      <p class="mb-2 text-xs text-[var(--app-text-muted)]">{{ t('prefs.density.desc') }}</p>
      <div class="inline-flex w-full max-w-xs rounded-xl bg-[var(--app-surface-2)] p-1">
        <button
          v-for="option in densityOptions"
          :key="option.value"
          type="button"
          class="h-9 flex-1 rounded-lg text-sm font-medium transition-colors"
          :class="messageDensity === option.value
            ? 'bg-[var(--app-surface)] font-semibold text-[#2563eb] shadow-sm'
            : 'text-[var(--app-text-secondary)] hover:text-[var(--app-text)]'"
          :aria-pressed="messageDensity === option.value"
          @click="messageDensity = option.value"
        >
          {{ option.label }}
        </button>
      </div>
    </div>

    <div class="flex items-center justify-between gap-4 rounded-xl border border-[var(--app-border)] bg-[var(--app-surface)] px-3.5 py-3">
      <div class="min-w-0">
        <div class="text-sm font-medium text-[var(--app-text)]">{{ t('prefs.sidebar_collapse') }}</div>
        <div class="mt-0.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.sidebar_collapse.desc') }}</div>
      </div>
      <button
        type="button"
        role="switch"
        class="relative h-6 w-11 shrink-0 rounded-full transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#2563eb]"
        :class="props.sidebarCollapsed ? 'bg-[#2563eb]' : 'bg-slate-300'"
        :aria-checked="props.sidebarCollapsed"
        @click="emit('select-sidebar-collapsed', !props.sidebarCollapsed)"
      >
        <span
          class="absolute top-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition-transform"
          :class="props.sidebarCollapsed ? 'translate-x-[22px]' : 'translate-x-0.5'"
        />
      </button>
    </div>

    <div class="rounded-xl border border-[var(--app-border)] bg-[var(--app-surface-2)] p-3.5">
      <div class="mb-2 text-[11px] font-medium uppercase tracking-wide text-[var(--app-text-muted)]">{{ t('prefs.preview') }}</div>
      <div class="interface-preview" :class="{ 'is-compact': messageDensity === 'compact' }">
        <div class="interface-preview-user">{{ t('prefs.preview.user') }}</div>
        <div class="interface-preview-assistant">{{ t('prefs.preview.assistant') }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.interface-preview {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.interface-preview.is-compact {
  gap: 8px;
}
.interface-preview-user {
  align-self: flex-end;
  max-width: 80%;
  border-radius: 14px;
  background: #f1f5f9;
  padding: 8px 12px;
  color: #1e293b;
  font-size: var(--movo-user-font-size, 15px);
  line-height: 1.6;
}
.interface-preview-assistant {
  color: var(--app-text);
  font-size: var(--movo-chat-font-size, 16px);
  line-height: var(--movo-chat-line-height, 2);
}
html.theme-dark .interface-preview-user {
  background: rgba(148, 163, 184, 0.18);
  color: #e2e8f0;
}
</style>