<script setup lang="ts">
import MemoryIcon from './settings/MemoryIcon.vue'
import { ref, watch } from 'vue'
import { NSelect } from 'naive-ui'
import { AppsOutline, SettingsOutline } from '@vicons/ionicons5'
import MemoryPanel from './settings/MemoryPanel.vue'
import NoticeCenterPanel from './settings/NoticeCenterPanel.vue'
import { labels } from '../locales/memory'
import ShortcutPreferencesPanel from './settings/ShortcutPreferencesPanel.vue'
import InterfacePreferencesPanel from './settings/InterfacePreferencesPanel.vue'
import ModelPreferencesPanel from './settings/ModelPreferencesPanel.vue'
import AccountSecurityPanel from './settings/AccountSecurityPanel.vue'
import AboutSupportPanel from './settings/AboutSupportPanel.vue'
import KeyboardShortcutsPanel from './settings/KeyboardShortcutsPanel.vue'
import { t, type Locale } from '../composables/i18n'
import { appLanguageOptions } from '../locales/legacyIdentityValues'
import type { ThemeMode } from '../composables/useAppPreferences'
import type { UserProfile } from '../api/auth'

type SettingsSection = 'account' | 'general' | 'interface' | 'models' | 'shortcuts' | 'memory' | 'keyboard' | 'about' | 'notifications'

const props = defineProps<{
  open: boolean
  locale: Locale
  languageSaving: boolean
  timezoneValue: string
  timezoneOptions: { label: string; value: string }[]
  timezoneSaving: boolean
  themeMode: ThemeMode
  themeOptions: { value: ThemeMode; langKey: string; icon: string }[]
  userId: string | null
  mainId: string
  token: string
  profile: UserProfile | null
  sidebarCollapsed: boolean
}>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'select-language', language: Locale): void
  (e: 'select-timezone', timezone: string): void
  (e: 'select-theme', mode: ThemeMode): void
  (e: 'profile-updated', profile: UserProfile): void
  (e: 'select-sidebar-collapsed', collapsed: boolean): void
}>()
const section = ref<SettingsSection>('general')
const languageOptions = appLanguageOptions
watch(() => props.open, (open) => {
  if (open) section.value = 'general'
})

const navItems: Array<{ key: SettingsSection; labelKey?: string }> = [
  { key: 'account', labelKey: 'prefs.nav.account' },
  { key: 'general', labelKey: 'prefs.nav.general' },
  { key: 'interface', labelKey: 'prefs.nav.interface' },
  { key: 'models', labelKey: 'prefs.nav.models' },
  { key: 'shortcuts', labelKey: 'prefs.nav.shortcuts' },
  { key: 'memory' },
  { key: 'keyboard', labelKey: 'prefs.nav.keyboard' },
  { key: 'notifications', labelKey: 'notice.center_title' },
  { key: 'about', labelKey: 'prefs.nav.about' },
]
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[90] flex items-center justify-center bg-slate-900/30 px-4 backdrop-blur-[2px]"
    @click.self="emit('close')"
  >
    <div class="personalization-dialog flex max-h-[calc(100vh-48px)] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] shadow-[0_24px_80px_rgba(15,23,42,0.18)]">
      <div class="flex shrink-0 items-start justify-between gap-4 px-5 pb-4 pt-5">
        <div>
          <div class="text-lg font-semibold text-[var(--app-text)]">{{ t('ui.settings') }}</div>
          <div class="mt-1 text-sm text-[var(--app-text-muted)]">{{ t('prefs.dialog_desc') }}</div>
        </div>
        <button
          type="button"
          class="flex h-9 w-9 items-center justify-center rounded-lg text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-700"
          :aria-label="t('ui.close')"
          @click="emit('close')"
        >
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path d="M18 6 6 18M6 6l12 12"/>
          </svg>
        </button>
      </div>

      <div class="personalization-layout">
        <nav class="personalization-nav" :aria-label="t('shortcuts.personalization_menu')">
          <button
            v-for="item in navItems"
            :key="item.key"
            type="button"
            class="personalization-nav-item"
            :class="{ active: section === item.key }"
            :aria-current="section === item.key ? 'page' : undefined"
            @click="section = item.key"
          >
            <SettingsOutline v-if="item.key === 'general'" class="personalization-nav-icon" aria-hidden="true" />
            <AppsOutline v-else-if="item.key === 'shortcuts'" class="personalization-nav-icon" aria-hidden="true" />
            <MemoryIcon v-else-if="item.key === 'memory'" class="personalization-nav-icon" aria-hidden="true" />
            <svg v-else-if="item.key === 'account'" class="personalization-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="12" cy="8" r="4" />
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
            </svg>
            <svg v-else-if="item.key === 'interface'" class="personalization-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect x="3" y="4" width="18" height="13" rx="2" />
              <path d="M8 21h8M12 17v4" />
            </svg>
            <svg v-else-if="item.key === 'models'" class="personalization-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              <path d="M8 9h8M8 13h5" />
            </svg>
            <svg v-else-if="item.key === 'keyboard'" class="personalization-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect x="2" y="5" width="20" height="14" rx="2" />
              <path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M8 13h8" />
            </svg>
            <span v-else-if="item.key === 'notifications'" class="personalization-nav-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M18 8A6 6 0 0 0 6 8c0 7-3 7-3 9h18c0-2-3-2-3-9" />
                <path d="M10 21a2 2 0 0 0 4 0" />
              </svg>
            </span>
            <svg v-else class="personalization-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 16v-4M12 8h.01" />
            </svg>
            <span>{{ item.key === 'memory' ? labels[locale].title : t(item.labelKey ?? '') }}</span>
          </button>
        </nav>

        <main class="personalization-content">
          <div v-show="section === 'general'">
            <div class="mb-5">
              <div class="mb-2 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('settings.language') }}</div>
              <div class="inline-flex w-full max-w-xs rounded-xl bg-[var(--app-surface-2)] p-1">
                <button
                  v-for="option in languageOptions"
                  :key="option.value"
                  type="button"
                  class="h-9 flex-1 rounded-lg text-sm font-medium transition-colors disabled:cursor-wait disabled:opacity-60"
                  :class="locale === option.value
                    ? 'bg-[var(--app-surface)] text-[#2563eb] font-semibold shadow-sm'
                    : 'text-[var(--app-text-secondary)] hover:text-[var(--app-text)]'"
                  :aria-pressed="locale === option.value"
                  :disabled="languageSaving"
                  @click="emit('select-language', option.value)"
                >
                  {{ option.label }}
                </button>
              </div>
            </div>

            <div class="mb-5">
              <div class="mb-2 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('settings.timezone') }}</div>
              <n-select
                :value="timezoneValue"
                :options="timezoneOptions"
                filterable
                :disabled="timezoneSaving"
                @update:value="value => emit('select-timezone', value)"
              />
            </div>

            <div class="mb-2 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('ui.appearance') }}</div>
            <div class="grid max-w-lg grid-cols-3 gap-3">
              <button
                v-for="option in themeOptions"
                :key="option.value"
                type="button"
                class="flex h-16 items-center gap-2.5 rounded-xl border px-3 text-sm font-medium transition-colors"
                :class="themeMode === option.value
                  ? 'border-[#2563eb] bg-[#2563eb]/[0.06] text-[#2563eb]'
                  : 'border-[var(--app-border)] bg-[var(--app-surface)] text-[var(--app-text-secondary)] hover:border-[var(--app-border-strong)]'"
                :aria-pressed="themeMode === option.value"
                @click="emit('select-theme', option.value)"
              >
                <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-500/10">
                  <svg v-if="option.icon === 'sun'" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <circle cx="12" cy="12" r="4"/>
                    <path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.42-1.42M17.66 6.34l1.41-1.41"/>
                  </svg>
                  <svg v-else-if="option.icon === 'moon'" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z"/>
                  </svg>
                  <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <rect x="3" y="4" width="18" height="13" rx="2"/>
                    <path d="M8 21h8M12 17v4"/>
                  </svg>
                </span>
                <span>{{ t(option.langKey) }}</span>
              </button>
            </div>
          </div>

          <InterfacePreferencesPanel
            v-if="section === 'interface'"
            :sidebar-collapsed="sidebarCollapsed"
            @select-sidebar-collapsed="collapsed => emit('select-sidebar-collapsed', collapsed)"
          />
          <ModelPreferencesPanel v-if="section === 'models'" :main-id="mainId" :user-id="userId" />
          <AccountSecurityPanel
            v-if="section === 'account'"
            :token="token"
            :profile="profile"
            @updated="profile => emit('profile-updated', profile)"
          />
          <ShortcutPreferencesPanel v-if="section === 'shortcuts'" :user-id="userId" :main-id="mainId" />
          <MemoryPanel v-if="section === 'memory'" :key="mainId + ':' + userId" />
          <KeyboardShortcutsPanel v-if="section === 'keyboard'" />
          <NoticeCenterPanel v-if="section === 'notifications'" :key="mainId + ':' + userId" />
          <AboutSupportPanel v-if="section === 'about'" :main-id="mainId" :user-id="userId" />
        </main>
      </div>
    </div>
  </div>
</template>