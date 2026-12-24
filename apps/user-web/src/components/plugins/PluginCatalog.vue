<template>
  <n-card class="list-card" :bordered="false" size="large">
    <div class="list-filter-row">
      <div class="filter-toolbar">
        <n-space align="center" :size="10" class="filter-left">
          <n-input v-model:value="keyword" clearable :placeholder="t('plugins.search')" class="keyword-input" />
          <n-select v-model:value="scope" :options="scopeOptions" class="scope-select" />
        </n-space>
        <n-space :size="10" class="filter-right">
          <n-button quaternary circle :title="t('ui.refresh')" :aria-label="t('ui.refresh')" @click="emit('reload')">
            <template #icon><svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8M3 3v5h5M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16M16 16h5v5" /></svg></template>
          </n-button>
        </n-space>
      </div>
    </div>
    <div class="list-body">
      <n-spin :show="loading">
        <div v-if="filtered.length" class="resource-list">
          <article v-for="plugin in filtered" :key="plugin.id" class="resource-row" :class="{ 'is-disabled': !plugin.enabled }">
            <div class="resource-row-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24"><path d="M9 3v4M15 3v4M5 7h14v6a7 7 0 0 1-14 0V7z" /><path d="M12 17v4M9 21h6" /></svg>
            </div>
            <div class="resource-row-main">
              <div class="resource-row-title">
                <span class="truncate">{{ plugin.name }}</span>
                <span class="resource-row-kind">v{{ plugin.version }}</span>
                <span class="resource-row-kind">{{ t(plugin.scope === 'organization' ? 'plugins.enterprise' : 'plugins.mine') }}</span>
              </div>
              <div class="resource-row-desc" :title="plugin.description || plugin.spec">{{ plugin.description || plugin.spec }}</div>
            </div>
            <div class="resource-row-meta" @click.stop>
              <PluginAvailability :availability="plugin.availability" :busy="verifyBusyId === plugin.id" :can-verify="plugin.scope === 'personal' && executionAllowed" :card-status="pluginCardStatus(plugin, executionAllowed)" :conversation-available="plugin.enabled && executionAllowed && pluginConversationAvailable(plugin)" :execution-allowed="executionAllowed" @verify="emit('verify', plugin)" />
            </div>
            <div class="resource-row-actions" @click.stop>
              <n-button v-if="canOpenUi(plugin)" size="small" secondary type="primary" :loading="uiOpeningId === plugin.id" :disabled="Boolean(verifyBusyId || toggleBusyId || uiOpeningId)" @click="emit('openUi', plugin)">
                <template #icon><n-icon :component="DesktopOutline" /></template>
                {{ t('plugins.openUi') }}
              </n-button>
              <n-switch v-if="plugin.scope === 'personal'" size="small" :value="plugin.enabled" :loading="toggleBusyId === plugin.id" :aria-label="t(plugin.enabled ? 'plugins.enabled' : 'plugins.disabled')" :disabled="Boolean(verifyBusyId || toggleBusyId) || (!executionAllowed && !plugin.enabled) || (!plugin.enabled && !['session_exposed', 'runtime_active', 'verified'].includes(plugin.availability?.status || ''))" @update:value="enabled => emit('toggle', plugin, enabled)" />
              <n-dropdown v-if="pluginMenu(plugin).length" trigger="click" placement="bottom-end" :options="pluginMenu(plugin)" @select="(key: string) => onPluginMenu(key, plugin)">
                <n-button size="small" quaternary circle class="resource-more-btn" :title="t('plugins.moreActions')" :aria-label="t('plugins.moreActions')">
                  <n-icon :component="EllipsisHorizontal" />
                </n-button>
              </n-dropdown>
            </div>
          </article>
        </div>
        <div v-else class="empty-shell">
          <div class="empty-icon">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M9 3v4M15 3v4M5 7h14v6a7 7 0 0 1-14 0V7z" />
              <path d="M12 17v4M9 21h6" />
            </svg>
          </div>
          <div class="empty-title">{{ t(plugins.length ? 'plugins.noMatches' : 'plugins.empty') }}</div>
          <div class="empty-desc">{{ t(plugins.length ? 'plugins.adjustFilters' : 'plugins.emptyHint') }}</div>
        </div>
      </n-spin>
    </div>
  </n-card>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { NButton, NCard, NDropdown, NIcon, NInput, NSelect, NSpace, NSpin, NSwitch, NTooltip, useDialog } from 'naive-ui'
import { DesktopOutline, EllipsisHorizontal } from '@vicons/ionicons5'
import type { DshPlugin } from '../../api/dshPlugins'
import { t } from '../../composables/i18n'

import PluginAvailability from './PluginAvailability.vue'
import { pluginCardStatus, pluginConversationAvailable } from './pluginCardState'
import { hasStandalonePluginUi } from './pluginUiSurface'

const props = defineProps<{ plugins: DshPlugin[]; loading: boolean; verifyBusyId: string; toggleBusyId: string; uiOpeningId: string; executionAllowed: boolean; shortcutIds: string[] }>()
const emit = defineEmits<{ reload: []; add: []; toggle: [plugin: DshPlugin, enabled: boolean]; remove: [plugin: DshPlugin]; verify: [plugin: DshPlugin]; openUi: [plugin: DshPlugin]; toggleShortcut: [plugin: DshPlugin] }>()
function canOpenUi(plugin: DshPlugin): boolean {
  return props.executionAllowed && plugin.enabled &&
    ['verified', 'session_exposed', 'runtime_active'].includes(plugin.availability?.status || '') &&
    hasStandalonePluginUi(plugin)
}

const dialog = useDialog()

function pluginMenu(plugin: DshPlugin): Array<{ label: string; key: string; disabled?: boolean; props?: Record<string, string> }> {
  const items: Array<{ label: string; key: string; disabled?: boolean; props?: Record<string, string> }> = []
  if (canOpenUi(plugin)) {
    items.push({ label: t('plugins.openUi'), key: 'open' })
    items.push({ label: t(props.shortcutIds.includes(plugin.id) ? 'plugins.removeShortcut' : 'plugins.addShortcut'), key: 'shortcut' })
  }
  items.push({ label: t('plugins.verify'), key: 'verify', disabled: Boolean(props.verifyBusyId) || !props.executionAllowed })
  if (plugin.scope === 'personal') {
    items.push({ label: t('plugins.remove'), key: 'remove', props: { style: 'color: #dc2626' } })
  }
  return items
}

function onPluginMenu(key: string, plugin: DshPlugin) {
  if (key === 'open') emit('openUi', plugin)
  else if (key === 'shortcut') emit('toggleShortcut', plugin)
  else if (key === 'verify') emit('verify', plugin)
  else if (key === 'remove') {
    dialog.warning({
      title: t('plugins.remove'),
      content: t('plugins.confirmRemove'),
      positiveText: t('plugins.remove'),
      negativeText: t('ui.cancel'),
      onPositiveClick: () => emit('remove', plugin),
    })
  }
}
const keyword = ref('')
const scope = ref('all')
const scopeOptions = computed(() => [
  { label: t('plugins.allScopes'), value: 'all' },
  { label: t('plugins.mine'), value: 'personal' },
  { label: t('plugins.enterprise'), value: 'organization' },
])
const filtered = computed(() => {
  const query = keyword.value.trim().toLocaleLowerCase()
  return props.plugins.filter(plugin =>
    (scope.value === 'all' || plugin.scope === scope.value) &&
    (!query || `${plugin.name} ${plugin.description} ${plugin.spec}`.toLocaleLowerCase().includes(query)),
  )
})
</script>

<style scoped>
.list-card{width:100%;margin:0;flex:1;min-height:0;overflow:hidden;border:1px solid #e6ebf5;border-radius:8px;background:#fff;box-shadow:0 6px 20px rgba(16,38,84,.05)}
.list-card :deep(.n-card-content){height:100%;display:flex;flex-direction:column}
.list-filter-row{padding:0 44px 12px;margin:0 -44px 12px;border-bottom:1px solid #edf1f7}
.filter-toolbar{display:flex;align-items:center;justify-content:space-between;gap:14px}.filter-left,.filter-right{flex-wrap:wrap}
.keyword-input{width:360px}.scope-select{width:160px}
.filter-toolbar svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.list-body{flex:1;min-height:0;overflow:auto}
@media(max-width:768px){.filter-toolbar{flex-direction:column;align-items:stretch}.keyword-input{width:100%}.list-filter-row{padding:0 16px 12px;margin:0 -16px 12px}}

</style>
