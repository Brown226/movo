<script setup lang="ts">
import { computed } from 'vue'
import { entryVisible } from '../composables/useEntryVisibility'
import { t } from '../composables/i18n'
import type { AppView } from '../composables/useAppNavigation'

const props = defineProps<{
  currentView: AppView
  canUseSkills: boolean
  canUseTools: boolean
  pendingSkillShareCount: number
  personalKnowledgeUnreadCount: number
  rail?: boolean
}>()
const hasTeamSpaces = computed(() => entryVisible('teamSpaces'))
const hasVisibleEntries = computed(() => (props.canUseSkills && entryVisible('skills')) || entryVisible('plugins') || (props.canUseTools && (entryVisible('tools') || entryVisible('knowledge'))) || hasTeamSpaces.value)
const emit = defineEmits<{ skills: []; plugins: []; tools: []; knowledge: []; teamSpaces: [] }>()

function itemClass(active: boolean) {
  return active ? 'sidebar-feature-row is-active' : 'sidebar-feature-row'
}
</script>

<template>
  <!-- 图标栏（半收起）模式：只显示功能图标 -->
  <div v-if="rail && hasVisibleEntries" class="flex flex-col items-center gap-1.5 px-2 pb-2">
    <div class="my-1 h-px w-7 bg-[var(--app-border)]"></div>
    <button
      v-if="props.canUseSkills && entryVisible('skills')"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': props.currentView === 'skills' }"
      :aria-label="t('app.sidebar.marketplace')"
      :title="t('app.sidebar.marketplace')"
      @click="emit('skills')"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.7 4.8L18.5 9.5l-4.8 1.7L12 16l-1.7-4.8L5.5 9.5l4.8-1.7L12 3z"/><path d="M18.5 15l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z"/></svg>
      <span v-if="props.pendingSkillShareCount > 0" class="rail-badge-dot"></span>
    </button>
    <button
      v-if="entryVisible('plugins')"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': props.currentView === 'plugins' }"
      :aria-label="t('plugins.sidebar')"
      :title="t('plugins.sidebar')"
      @click="emit('plugins')"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 3v4M15 3v4M5 7h14v6a7 7 0 0 1-14 0V7zM12 17v4"/></svg>
    </button>
    <button
      v-if="props.canUseTools && entryVisible('tools')"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': props.currentView === 'tools' }"
      :aria-label="t('app.sidebar.tools')"
      :title="t('app.sidebar.tools')"
      @click="emit('tools')"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4l-2.8 2.8-2.4-2.4 2.2-3.4z"/></svg>
    </button>
    <button
      v-if="props.canUseTools && entryVisible('knowledge')"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': props.currentView === 'knowledge' }"
      :aria-label="t('knowledge.sidebar')"
      :title="t('knowledge.sidebar')"
      @click="emit('knowledge')"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/></svg>
      <span v-if="props.personalKnowledgeUnreadCount > 0" class="rail-badge-dot"></span>
    </button>
    <button
      v-if="hasTeamSpaces"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': props.currentView === 'team-spaces' }"
      :aria-label="t('teamSpaces.sidebar')"
      :title="t('teamSpaces.sidebar')"
      @click="emit('teamSpaces')"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
    </button>
  </div>

  <template v-else-if="!rail && hasVisibleEntries">
  <div class="mt-0.5 mb-2.5 grid grid-cols-2 gap-1.5 px-3">
    <button
      v-if="props.canUseSkills && entryVisible('skills')"
      :class="itemClass(props.currentView === 'skills')"
      @click="emit('skills')"
    >
      <span class="sidebar-feature-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.7 4.8L18.5 9.5l-4.8 1.7L12 16l-1.7-4.8L5.5 9.5l4.8-1.7L12 3z"/></svg>
      </span>
      <span class="truncate">{{ t('app.sidebar.marketplace') }}</span>
      <span
        v-if="props.pendingSkillShareCount > 0"
        class="ml-auto inline-flex min-w-[16px] shrink-0 items-center justify-center rounded-full bg-red-500 px-1 py-0.5 text-[10px] font-bold leading-none text-white"
      >{{ props.pendingSkillShareCount > 99 ? '99+' : props.pendingSkillShareCount }}</span>
    </button>
    <button
      v-if="entryVisible('plugins')"
      :class="itemClass(props.currentView === 'plugins')"
      @click="emit('plugins')"
    >
      <span class="sidebar-feature-icon"><svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M5 7h14v6a7 7 0 0 1-14 0V7zM12 17v4"/></svg></span>
      <span class="truncate">{{ t('plugins.sidebar') }}</span>
    </button>
    <button
      v-if="props.canUseTools && entryVisible('tools')"
      :class="itemClass(props.currentView === 'tools')"
      @click="emit('tools')"
    >
      <span class="sidebar-feature-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4l-2.8 2.8-2.4-2.4 2.2-3.4z"/></svg>
      </span>
      <span class="truncate">{{ t('app.sidebar.tools') }}</span>
    </button>
    <button
      v-if="props.canUseTools && entryVisible('knowledge')"
      :class="itemClass(props.currentView === 'knowledge')"
      @click="emit('knowledge')"
    >
      <span class="sidebar-feature-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/></svg>
      </span>
      <span class="truncate">{{ t('knowledge.sidebar') }}</span>
      <span v-if="props.personalKnowledgeUnreadCount > 0" class="ml-auto inline-flex min-w-[16px] shrink-0 items-center justify-center rounded-full bg-red-500 px-1 py-0.5 text-[10px] font-bold leading-none text-white">{{ props.personalKnowledgeUnreadCount > 99 ? '99+' : props.personalKnowledgeUnreadCount }}</span>
    </button>
    <button
      v-if="hasTeamSpaces"
      :class="itemClass(props.currentView === 'team-spaces')"
      @click="emit('teamSpaces')"
    >
      <span class="sidebar-feature-icon">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
      </span>
      <span class="truncate">{{ t('teamSpaces.sidebar') }}</span>
    </button>
  </div>
  </template>
</template>

<style scoped>
.sidebar-feature-row {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 7px;
  height: 36px;
  padding: 0 10px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--app-text-secondary);
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  transition: background-color 0.15s ease, color 0.15s ease;
}
.sidebar-feature-row:hover {
  background: rgba(15, 23, 42, 0.05);
  color: var(--app-text);
}
.sidebar-feature-row.is-active {
  background: var(--app-primary-soft);
  color: var(--app-primary);
  font-weight: 600;
}
.sidebar-feature-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  color: currentColor;
  opacity: 0.85;
}
html.theme-dark .sidebar-feature-row:hover {
  background: rgba(255, 255, 255, 0.05);
}
.rail-nav-btn {
  border: 0;
  background: transparent;
  color: var(--app-text-secondary);
  transition: background-color 0.15s ease, color 0.15s ease;
}
.rail-nav-btn:hover {
  background: var(--app-surface-2);
  color: var(--app-text);
}
.rail-nav-btn.is-active {
  background: var(--app-primary-soft);
  color: var(--app-primary);
}
.rail-badge-dot {
  position: absolute;
  top: 7px;
  right: 7px;
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: #ef4444;
}
</style>
