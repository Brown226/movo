<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { viewEntryVisible } from '../composables/useEntryVisibility'
import { t } from '../composables/i18n'
import productUiExtension from '@movo-product-extension'
import type { SessionSummary } from '../api/sessions'
import type { AppView } from '../composables/useAppNavigation'
import TokenUsagePage from './TokenUsagePage.vue'

const SkillsPage = defineAsyncComponent(() => import('./MySkillsPage.vue'))
const PluginsPage = defineAsyncComponent(() => import('./MyPluginsPage.vue'))
const ToolsPage = defineAsyncComponent(() => import('./MyToolsPage.vue'))
const KnowledgePage = defineAsyncComponent(() => import('./MyKnowledgePage.vue'))
const UserSpacePage = defineAsyncComponent(() => import('./UserSpacePage.vue'))
const SkillConfigPage = defineAsyncComponent(() => import('./MySkillConfigPage.vue'))
const CompositeSkillEditor = defineAsyncComponent(() => import('./CompositeSkillEditor.vue'))
const ScheduledTaskPage = defineAsyncComponent(() => import('./scheduled-tasks/ScheduledTaskPage.vue'))
const PortalCenterPage = defineAsyncComponent(() => import('./portal/PortalCenterPage.vue'))

const props = defineProps<{
  currentView: AppView
  userId: string | null
  mainId: string
  authToken: string
  selectedSkill: any
  pendingSkillShareActionCount: number
  pendingSkillFeedbackCount: number
  personalKnowledgeShareCount: number
  personalKnowledgeUnreadCount: number
  sessions: SessionSummary[]
  currentSessionId: string | null
  scheduledTaskInitialSessionId: string | null
  scheduledTaskInitialPrompt: string
  scheduledTaskCreateRequestKey: number
  timezoneValue: string
}>()
const emit = defineEmits<{
  configure: [skill: any]
  login: []
  shareCountChange: []
  knowledgeViewed: []
  skillBack: []
  skillSaved: [skill: any]
  compositeSaved: [skill: any]
  removeSkill: [skill: any]
  scheduledBack: []
  openSession: [id: string]
  usageBack: []
  capabilityTab: [view: 'skills' | 'plugins' | 'tools']
}>()
const isCapabilityView = computed(() => props.currentView === 'skills' || props.currentView === 'plugins' || props.currentView === 'tools')
</script>

<template>
  <template v-if="viewEntryVisible(currentView)">
  <div v-if="isCapabilityView" class="capability-hub">
    <div class="capability-hub-top">
      <div class="capability-hub-tabs" role="tablist" :aria-label="t('app.sidebar.capabilities_tabs_aria')">
        <button
          type="button"
          role="tab"
          class="capability-hub-tab"
          :class="{ 'is-active': currentView === 'skills' }"
          :aria-selected="currentView === 'skills'"
          @click="emit('capabilityTab', 'skills')"
        >
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.7 4.8L18.5 9.5l-4.8 1.7L12 16l-1.7-4.8L5.5 9.5l4.8-1.7L12 3z"/><path d="M18.5 15l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z"/></svg>
          <span>{{ t('resource.skills.title') }}</span>
        </button>
        <button
          type="button"
          role="tab"
          class="capability-hub-tab"
          :class="{ 'is-active': currentView === 'plugins' }"
          :aria-selected="currentView === 'plugins'"
          @click="emit('capabilityTab', 'plugins')"
        >
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 3v4M15 3v4M5 7h14v6a7 7 0 0 1-14 0V7zM12 17v4"/></svg>
          <span>{{ t('resource.plugins.title') }}</span>
        </button>
        <button
          type="button"
          role="tab"
          class="capability-hub-tab"
          :class="{ 'is-active': currentView === 'tools' }"
          :aria-selected="currentView === 'tools'"
          @click="emit('capabilityTab', 'tools')"
        >
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4l-2.8 2.8-2.4-2.4 2.2-3.4z"/></svg>
          <span>{{ t('resource.tools.title') }}</span>
        </button>
      </div>
    </div>
    <div class="capability-hub-body">
      <div v-if="currentView === 'skills'" class="capability-hub-pane">
        <SkillsPage
          embedded
          :userId="userId"
          :mainId="mainId"
          :pendingShareCount="pendingSkillShareActionCount"
          :pendingFeedbackCount="pendingSkillFeedbackCount"
          @configure="emit('configure', $event)"
          @login="emit('login')"
          @share-count-change="emit('shareCountChange')"
        />
      </div>
      <div v-else-if="currentView === 'plugins'" class="capability-hub-pane">
        <PluginsPage embedded :user-id="userId" :main-id="mainId" @open-session="emit('openSession', $event)" />
      </div>
      <div v-else class="capability-hub-pane">
        <ToolsPage embedded :userId="userId" :mainId="mainId" />
      </div>
    </div>
  </div>
  <div v-else-if="currentView === 'artifacts'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <UserSpacePage
      :shared-unread-count="personalKnowledgeShareCount"
      :unread-count="personalKnowledgeUnreadCount"
      @viewed="emit('knowledgeViewed')"
    />
  </div>
  <div v-else-if="currentView === 'knowledge'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <KnowledgePage
      :shared-unread-count="personalKnowledgeShareCount"
      :unread-count="personalKnowledgeUnreadCount"
      @viewed="emit('knowledgeViewed')"
    />
  </div>
  <div v-else-if="currentView === 'team-spaces' && productUiExtension.teamSpacesPage" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <component
      :is="productUiExtension.teamSpacesPage"
      :user-id="userId || ''"
      :main-id="mainId"
    />
  </div>
  <div v-else-if="currentView === 'skill-config'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <SkillConfigPage
      :skill="selectedSkill" :userId="userId" :mainId="mainId"
      @back="emit('skillBack')" @saved="emit('skillSaved', $event)"
    />
  </div>
  <div v-else-if="currentView === 'composite-editor'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <CompositeSkillEditor
      :skill="selectedSkill" :userId="userId"
      @back="emit('skillBack')" @saved="emit('compositeSaved', $event)"
      @remove="emit('removeSkill', $event)"
    />
  </div>
  <div v-else-if="currentView === 'scheduled-tasks'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <ScheduledTaskPage
      :token="authToken" :sessions="sessions"
      :current-session-id="scheduledTaskInitialSessionId || currentSessionId"
      :timezone="timezoneValue" :initial-prompt="scheduledTaskInitialPrompt"
      :create-request-key="scheduledTaskCreateRequestKey"
      @back="emit('scheduledBack')" @open-session="emit('openSession', $event)"
    />
  </div>
  <div v-else-if="currentView === 'portal'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <PortalCenterPage />
  </div>
  <div v-else-if="currentView === 'token-usage'" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <TokenUsagePage
      :user-id="userId" :main-id="mainId" :token="authToken"
      @back="emit('usageBack')"
    />
  </div>
  <div v-else-if="currentView === 'inbox' && productUiExtension.inboxPage" class="flex-1 min-w-0 min-h-0 overflow-hidden">
    <component
      :is="productUiExtension.inboxPage"
      :user-id="userId || ''"
      :main-id="mainId"
      :logged-in="Boolean(userId)"
      :open-conversation="(id: string) => emit('openSession', id)"
    />
  </div>
  </template>
</template>

<style scoped>
.capability-hub {
  position: relative;
  box-sizing: border-box;
  flex: 1 1 0%;
  min-width: 0;
  min-height: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px 28px 18px;
  overflow: hidden;
  background: var(--app-bg, #f6f7f9);
  color: var(--app-text, #0f172a);
}

.capability-hub-top {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  min-height: 44px;
  border-bottom: 1px solid var(--app-border, rgba(15, 23, 42, 0.08));
}

.capability-hub-tabs {
  display: flex;
  align-items: center;
  gap: 28px;
  min-width: 0;
}

.capability-hub-tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 2px 11px;
  border: 0;
  background: transparent;
  color: var(--app-text-muted, #64748b);
  font-size: 16px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition: color 0.15s ease;
}

.capability-hub-tab svg {
  width: 18px;
  height: 18px;
  flex: none;
}

.capability-hub-tab:hover {
  color: var(--app-text, #0f172a);
}

.capability-hub-tab.is-active {
  color: var(--app-text, #0f172a);
  font-weight: 700;
}

.capability-hub-tab.is-active svg {
  color: var(--app-primary, #2563eb);
}

.capability-hub-tab.is-active::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2.5px;
  border-radius: 2px;
  background: var(--app-primary, #2563eb);
}

.capability-hub-body {
  flex: 1 1 0%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.capability-hub-pane {
  flex: 1 1 0%;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.capability-hub :deep(.resource-page.is-embedded) {
  height: 100% !important;
  padding: 0 !important;
  gap: 16px !important;
  background: transparent !important;
}

.capability-hub :deep(.resource-page.is-embedded > .resource-header) {
  position: absolute;
  top: 20px;
  right: 28px;
  z-index: 2;
  min-height: 44px;
  margin: 0 !important;
  padding: 0 !important;
  align-items: center !important;
  justify-content: flex-end !important;
}

@media (max-width: 900px) {
  .capability-hub {
    padding: 14px 14px 12px;
    gap: 10px;
  }
  .capability-hub-top {
    border-bottom: 0;
    min-height: 0;
  }
  .capability-hub-tabs {
    gap: 18px;
    overflow-x: auto;
  }
  .capability-hub-tab {
    font-size: 15px;
    padding-bottom: 8px;
  }
  .capability-hub :deep(.resource-page.is-embedded > .resource-header) {
    position: static;
    min-height: 0;
  }
}
</style>