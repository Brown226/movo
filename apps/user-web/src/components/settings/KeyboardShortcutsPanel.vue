<script setup lang="ts">
import { computed } from 'vue'
import { t } from '../../composables/i18n'
import { sendKeyMode } from '../../composables/usePersonalPreferences'

const shortcutRows = computed(() => {
  const sendKeys = sendKeyMode.value === 'ctrl-enter' ? ['Ctrl / ⌘', 'Enter'] : ['Enter']
  return [
    { keys: sendKeys, label: t('about.shortcut_send') },
    { keys: ['Shift', 'Enter'], label: t('about.shortcut_newline') },
    { keys: ['@'], label: t('about.shortcut_knowledge') },
    { keys: ['/'], label: t('about.shortcut_skills') },
    { keys: ['Esc'], label: t('about.shortcut_esc') },
  ]
})
</script>

<template>
  <div class="space-y-4">
    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="mb-3 text-sm font-semibold text-[var(--app-text)]">{{ t('about.shortcuts_title') }}</div>
      <ul class="space-y-2">
        <li v-for="row in shortcutRows" :key="row.label" class="flex items-center justify-between gap-4 text-sm">
          <span class="min-w-0 text-[var(--app-text-secondary)]">{{ row.label }}</span>
          <span class="flex shrink-0 items-center gap-1">
            <template v-for="(key, index) in row.keys" :key="key + index">
              <span v-if="index > 0" class="text-[10px] text-[var(--app-text-faint)]">+</span>
              <kbd class="rounded-md border border-[var(--app-border-strong)] bg-[var(--app-surface-2)] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[var(--app-text-secondary)]">{{ key }}</kbd>
            </template>
          </span>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
kbd {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
</style>