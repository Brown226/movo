<script setup lang="ts">
import { computed } from 'vue'
import { entryVisible } from '../composables/useEntryVisibility'
import { KNOWLEDGE_BASE_VISIBLE } from '../composables/useEnterpriseAccessPolicy'
import { t } from '../composables/i18n'
import type { AppView } from '../composables/useAppNavigation'

const props = defineProps<{
  currentView: AppView
  canUseSkills: boolean
  canUseTools: boolean
  pendingSkillShareCount: number
  personalKnowledgeUnreadCount: number
  rail?: boolean
  portalVisible?: boolean
  portalActive?: boolean
  scheduledVisible?: boolean
  mobile?: boolean
}>()
const emit = defineEmits<{ skills: []; plugins: []; tools: []; knowledge: []; teamSpaces: []; portal: []; scheduled: [] }>()

const hasTeamSpaces = computed(() => !props.mobile && entryVisible('teamSpaces'))
const capabilitiesVisible = computed(() =>
  !props.mobile && ((props.canUseSkills && entryVisible('skills')) || entryVisible('plugins') || (props.canUseTools && entryVisible('tools'))),
)
const knowledgeVisible = computed(() => KNOWLEDGE_BASE_VISIBLE && props.canUseTools && entryVisible('knowledge'))
const artifactsVisible = computed(() => !KNOWLEDGE_BASE_VISIBLE && props.canUseTools && entryVisible('knowledge'))
const knowledgeEntryVisible = computed(() => KNOWLEDGE_BASE_VISIBLE ? knowledgeVisible.value : artifactsVisible.value)
const knowledgeEntryLabel = computed(() => KNOWLEDGE_BASE_VISIBLE ? t('knowledge.sidebar') : t('userSpace.title'))
const knowledgeActive = computed(() => KNOWLEDGE_BASE_VISIBLE ? props.currentView === 'knowledge' : props.currentView === 'artifacts')
const isCapabilitiesActive = computed(() => ['skills', 'plugins', 'tools'].includes(props.currentView))
const hasFeatureEntries = computed(() =>
  Boolean(props.portalVisible) || Boolean(props.scheduledVisible)
  || capabilitiesVisible.value || knowledgeEntryVisible.value || hasTeamSpaces.value,
)

const scheduledSpanClass = computed(() => (props.scheduledVisible && !knowledgeEntryVisible.value ? 'col-span-2' : ''))
const knowledgeSpanClass = computed(() => (knowledgeEntryVisible.value && !props.scheduledVisible ? 'col-span-2' : ''))

function itemClass(active: boolean) {
  return active ? 'sidebar-feature-row is-active' : 'sidebar-feature-row'
}

function openCapabilities() {
  if (isCapabilitiesActive.value) return
  emit('skills')
}
</script>

<template>
  <!-- 图标栏（半收起）模式：只显示功能图标 -->
  <div v-if="rail && hasFeatureEntries" class="flex flex-col items-center gap-1.5 px-2 pb-2">
    <div class="my-1 h-px w-7 bg-[var(--app-border)]"></div>
    <button
      v-if="capabilitiesVisible"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': isCapabilitiesActive }"
      :aria-label="t('app.sidebar.capabilities')"
      :title="t('app.sidebar.capabilities')"
      @click="openCapabilities"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.7 4.8L18.5 9.5l-4.8 1.7L12 16l-1.7-4.8L5.5 9.5l4.8-1.7L12 3z"/><path d="M18.5 15l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z"/></svg>
      <span v-if="props.pendingSkillShareCount > 0" class="rail-badge-dot"></span>
    </button>
    <button
      v-if="portalVisible"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': props.portalActive }"
      :aria-label="t('app.sidebar.portal')"
      :title="t('app.sidebar.portal')"
      @click="emit('portal')"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
    </button>
    <button
      v-if="knowledgeEntryVisible"
      type="button"
      class="rail-nav-btn relative flex h-10 w-10 items-center justify-center rounded-xl"
      :class="{ 'is-active': knowledgeActive }"
      :aria-label="knowledgeEntryLabel"
      :title="knowledgeEntryLabel"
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

  <template v-else-if="!rail && hasFeatureEntries">
    <div class="sidebar-features-grid">
      <button
        v-if="scheduledVisible"
        type="button"
        :class="[itemClass(props.currentView === 'scheduled-tasks'), scheduledSpanClass]"
        :title="t('app.scheduledTasks')"
        @click="emit('scheduled')"
      >
        <span class="sidebar-feature-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 8v4l2.5 2"/></svg>
        </span>
        <span class="truncate">{{ t('app.scheduledTasks') }}</span>
      </button>
      <button
        v-if="knowledgeEntryVisible"
        type="button"
        :class="[itemClass(knowledgeActive), knowledgeSpanClass]"
        :title="knowledgeEntryLabel"
        @click="emit('knowledge')"
      >
        <span class="sidebar-feature-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/></svg>
        </span>
        <span class="truncate">{{ knowledgeEntryLabel }}</span>
        <span v-if="props.personalKnowledgeUnreadCount > 0" class="sidebar-feature-badge">{{ props.personalKnowledgeUnreadCount > 99 ? '99+' : props.personalKnowledgeUnreadCount }}</span>
      </button>
      <button
        v-if="capabilitiesVisible"
        type="button"
        class="sidebar-feature-row sidebar-feature-row--merged col-span-2"
        :class="{ 'is-active': isCapabilitiesActive }"
        :title="t('app.sidebar.capabilities')"
        @click="openCapabilities"
      >
        <span class="sidebar-feature-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.7 4.8L18.5 9.5l-4.8 1.7L12 16l-1.7-4.8L5.5 9.5l4.8-1.7L12 3z"/><path d="M18.5 15l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z"/></svg>
        </span>
        <span class="truncate">{{ t('app.sidebar.capabilities') }}</span>
        <span v-if="props.pendingSkillShareCount > 0" class="sidebar-feature-badge">{{ props.pendingSkillShareCount > 99 ? '99+' : props.pendingSkillShareCount }}</span>
      </button>
      <button
        v-if="portalVisible"
        type="button"
        class="sidebar-feature-row sidebar-feature-row--portal col-span-2"
        :class="itemClass(Boolean(props.portalActive))"
        :title="t('app.sidebar.portal')"
        @click="emit('portal')"
      >
        <span class="sidebar-feature-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
        </span>
        <span class="truncate">{{ t('app.sidebar.portal') }}</span>
      </button>
      <button
        v-if="hasTeamSpaces"
        type="button"
        :class="[itemClass(props.currentView === 'team-spaces'), 'col-span-2']"
        :title="t('teamSpaces.sidebar')"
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
.sidebar-features-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  margin: 0 16px 8px;
  padding: 0 0 10px;
  border-bottom: 1px solid var(--app-border, rgba(15, 23, 42, 0.08));
}

.sidebar-feature-row {
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 6px;
  height: 40px;
  padding: 0 8px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--app-text-secondary, #475569);
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  box-shadow: none;
  transition: background-color 0.15s ease, color 0.15s ease;
}
.sidebar-feature-row:hover {
  background: var(--sidebar-hover, rgba(15, 23, 42, 0.055));
  color: var(--app-text, #0f172a);
}
.sidebar-feature-row:focus-visible {
  outline: 2px solid var(--app-primary, #2563eb);
  outline-offset: 1px;
}
.sidebar-feature-row.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.08));
  color: var(--app-primary, #2563eb);
  font-weight: 600;
}
.sidebar-feature-row--portal {
  height: 44px;
  padding: 0 10px;
  font-size: 14px;
  font-weight: 600;
  border: 1px solid var(--app-border, rgba(15, 23, 42, 0.08));
  background: var(--app-surface-2, rgba(255, 255, 255, 0.6));
}
.sidebar-feature-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  color: currentColor;
  opacity: 1;
}
.sidebar-feature-icon svg {
  width: 16px;
  height: 16px;
}
.sidebar-feature-badge {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  margin-left: auto;
  min-width: 17px;
  height: 17px;
  padding: 0 5px;
  border-radius: 999px;
  background: #ef4444;
  color: #ffffff;
  font-size: 10px;
  font-weight: 700;
  line-height: 1;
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