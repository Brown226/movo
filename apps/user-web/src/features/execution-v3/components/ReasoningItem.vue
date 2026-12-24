<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { ExecutionItemV3 } from '../domain/model'
import { t } from '../../../composables/i18n'

const props = withDefaults(defineProps<{ item: ExecutionItemV3; active?: boolean }>(), { active: true })
const running = computed(() => props.item.status === 'running' && props.active)
const expanded = ref(running.value)

watch(running, (value, previous) => {
  if (previous && !value) expanded.value = false
  else if (value) expanded.value = true
})
</script>

<template>
  <div class="reasoning-item" :class="{ 'is-running': running }">
    <button type="button" class="reasoning-toggle" :aria-expanded="expanded" @click="expanded = !expanded">
      <span class="reasoning-dot" :class="{ 'is-running': running }" />
      <span>{{ t('pa.reasoning.title') }}</span>
      <svg viewBox="0 0 24 24" :style="{ transform: expanded ? 'rotate(90deg)' : 'none' }" fill="none" stroke="currentColor" stroke-width="2"><path d="m9 18 6-6-6-6"/></svg>
    </button>
    <div v-show="expanded" class="reasoning-body">{{ String(item.payload?.text || '') }}</div>
  </div>
</template>

<style scoped>
.reasoning-item { margin: 2px 0; border-left: 2px solid var(--app-border, #e2e8f0); padding-left: 10px; }
.reasoning-toggle { display: inline-flex; align-items: center; gap: 6px; border: 0; background: transparent; padding: 2px 0; font-size: 12px; font-weight: 600; color: var(--app-text-muted, #64748b); cursor: pointer; }
.reasoning-toggle svg { width: 12px; height: 12px; transition: transform .15s ease; }
.reasoning-dot { width: 6px; height: 6px; border-radius: 999px; background: #94a3b8; }
.reasoning-dot.is-running { background: #2563eb; animation: reasoning-pulse 1.4s ease-in-out infinite; }
.reasoning-body { margin-top: 4px; max-height: 240px; overflow-y: auto; font-size: 12.5px; line-height: 1.65; color: var(--app-text-secondary, #64748b); white-space: pre-wrap; overflow-wrap: anywhere; }
html.theme-dark .reasoning-item { border-left-color: #334155; }
html.theme-dark .reasoning-body { color: #94a3b8; }
@keyframes reasoning-pulse { 0%, 100% { opacity: .4; } 50% { opacity: 1; } }
</style>
