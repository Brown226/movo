<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { t } from '../composables/i18n'
import { loadProductBrand, useProductBrand } from '../composables/useProductBrand'

const brandName = useProductBrand()
onMounted(() => { void loadProductBrand() })

const props = defineProps<{
  desktop: boolean
  mobile?: boolean
  mobileDrawerOpen?: boolean
  hideMobileLogout?: boolean
  items: { icon: string; label: string }[]
  searchOpen: boolean
  loggedIn: boolean
  avatarUrl: string
  avatarText: string
  displayName: string
  accountTierLabel: string
  collapsible?: boolean
  rail?: boolean
  portalActive?: boolean
  portalInFeatures?: boolean
}>()

const emit = defineEmits<{
  (event: 'action', icon: string): void
  (event: 'account'): void
  (event: 'personalization'): void
  (event: 'login'): void
  (event: 'logout'): void
  (event: 'close-mobile-drawer'): void
  (event: 'collapse'): void
  (event: 'avatar-error', value: Event): void
}>()

const primaryActionItems = computed(() => props.items.filter(item => item.icon === 'plus'))
const secondaryActionItems = computed(() => props.items.filter(item => item.icon !== 'plus' && item.icon !== 'search' && item.icon !== 'portal' && item.icon !== 'clock'))
const searchActionItem = computed(() => props.items.find(item => item.icon === 'search') || null)
const railActionItems = computed(() => props.items.filter(item => item.icon !== 'portal'))
const portalItem = computed(() => props.items.find(item => item.icon === 'portal') || null)
</script>

<template>
  <aside
    class="app-sidebar bg-[#f8fafc] flex shrink-0 flex-col border-r border-slate-200/85"
    :class="[rail ? 'app-sidebar--rail w-[64px]' : desktop ? 'w-[260px]' : 'w-[224px]', { 'is-mobile-drawer-open': mobile && mobileDrawerOpen }]"
  >
    <!-- 品牌栏：展开态 -->
    <div v-if="!rail && !desktop" class="sidebar-brand-row flex h-14 items-center justify-between gap-2 px-4" :aria-label="brandName">
      <div class="flex min-w-0 items-center gap-2.5">
        <img src="/reactor-icon.png" alt="" class="sidebar-brand-icon h-8 w-8 shrink-0 rounded-lg bg-white object-contain p-0.5" />
        <span class="sidebar-brand-name truncate text-[15px] font-semibold tracking-tight text-[var(--app-text)]">{{ brandName }}</span>
      </div>
      <button
        v-if="mobile"
        type="button"
        class="sidebar-icon-btn flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors"
        :aria-label="t('ui.close')"
        @click="emit('close-mobile-drawer')"
      >
        <svg viewBox="0 0 24 24" class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M18 6 6 18M6 6l12 12" />
        </svg>
      </button>
      <button
        v-else-if="collapsible"
        type="button"
        class="sidebar-icon-btn flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors"
        :aria-label="t('app.sidebar.collapse')"
        :title="t('app.sidebar.collapse')"
        @click="emit('collapse')"
      >
        <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="4" width="18" height="16" rx="3" />
          <path d="M9 4v16M15 10l-2 2 2 2" />
        </svg>
      </button>
    </div>

    <!-- 品牌栏：图标栏（半收起）态 -->
    <div v-else-if="rail" class="flex h-14 shrink-0 items-center justify-center border-b border-transparent">
      <button
        type="button"
        class="rail-icon-btn flex h-9 w-9 items-center justify-center rounded-xl"
        :aria-label="t('app.sidebar.expand')"
        :title="t('app.sidebar.expand')"
        @click="emit('collapse')"
      >
        <svg viewBox="0 0 24 24" class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="4" width="18" height="16" rx="3" />
          <path d="M9 4v16M13 10l2 2-2 2" />
        </svg>
      </button>
    </div>

    <!-- 展开态快捷操作 -->
    <div v-if="!rail" class="sidebar-quick-actions flex flex-col gap-1.5 px-4 pb-2 pt-2">
      <div v-if="primaryActionItems.length || searchActionItem" class="flex items-center gap-2">
        <button
          v-for="item in primaryActionItems"
          :key="item.label"
          type="button"
          class="sidebar-new-chat-btn group flex h-11 min-w-0 flex-1 items-center gap-2 rounded-xl border px-3.5 text-left text-sm font-semibold transition-all"
          :title="item.label"
          @click="emit('action', item.icon)"
        >
          <span class="sidebar-new-chat-icon flex h-5 w-5 shrink-0 items-center justify-center">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>
          </span>
          <span class="truncate">{{ item.label }}</span>
        </button>
        <button
          v-if="searchActionItem"
          type="button"
          class="sidebar-nav-compact sidebar-search-btn flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition-colors"
          :class="{ 'is-active': searchOpen }"
          :aria-label="searchActionItem.label"
          :title="searchActionItem.label"
          @click="emit('action', searchActionItem.icon)"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="shrink-0" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        </button>
      </div>

      <button
        v-for="item in secondaryActionItems"
        :key="item.label"
        type="button"
        class="sidebar-nav-compact group flex h-9 w-full min-w-0 items-center gap-1.5 rounded-lg px-2 text-left text-[13px] font-medium transition-colors"
        :title="item.label"
        @click="emit('action', item.icon)"
      >
        <svg v-if="item.icon === 'clock'" xmlns="http://www.w3.org/2000/svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="shrink-0" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v4l2.5 2"/></svg>
        <span class="truncate">{{ item.label }}</span>
      </button>

      <button
        v-if="portalItem && !portalInFeatures"
        type="button"
        class="sidebar-portal-btn group flex h-9 w-full items-center gap-2 rounded-lg px-2.5 text-left text-[13px] font-medium transition-colors"
        :class="{ 'is-active': portalActive }"
        :title="portalItem.label"
        @click="emit('action', 'portal')"
      >
        <span class="sidebar-portal-icon flex h-[18px] w-[18px] shrink-0 items-center justify-center">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
        </span>
        <span class="truncate">{{ portalItem.label }}</span>
      </button>
      <slot name="quick-actions" />
    </div>

    <!-- 图标栏态快捷图标 -->
    <div v-else class="flex flex-col items-center gap-1.5 px-2 pb-2 pt-1.5">
      <button
        v-for="item in railActionItems"
        :key="item.label"
        type="button"
        class="rail-icon-btn flex h-10 w-10 items-center justify-center rounded-xl"
        :class="{ 'is-active': item.icon === 'search' && searchOpen, 'is-primary': item.icon === 'plus' }"
        :aria-label="item.label"
        :title="item.label"
        @click="emit('action', item.icon)"
      >
        <svg v-if="item.icon === 'plus'" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>
        <svg v-else-if="item.icon === 'clock'" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v4l2.5 2"/></svg>
        <svg v-else-if="item.icon === 'search'" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      </button>
      <button
        v-if="portalItem && !portalInFeatures"
        type="button"
        class="rail-icon-btn flex h-10 w-10 items-center justify-center rounded-xl"
        :class="{ 'is-active': portalActive }"
        :aria-label="portalItem.label"
        :title="portalItem.label"
        @click="emit('action', 'portal')"
      >
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
      </button>
    </div>

    <slot name="features" />
    <div v-show="!rail" class="flex min-h-0 flex-1 flex-col">
      <slot name="history" />
    </div>

    <div
      :class="rail ? 'mt-auto flex shrink-0 flex-col items-center gap-2 border-t px-2 py-3' : desktop ? 'desktop-account-menu-host mt-auto' : 'sidebar-footer mt-auto border-t px-2 py-3'"
      class="border-[var(--app-border)]"
      data-user-menu
    >
      <template v-if="rail">
        <button
          v-if="loggedIn"
          type="button"
          class="h-9 w-9 overflow-hidden rounded-lg bg-[#2563eb] text-xs font-semibold text-white"
          :aria-label="displayName"
          :title="displayName"
          @click.stop="emit('account')"
        >
          <img v-if="avatarUrl" :src="avatarUrl" alt="" class="h-full w-full object-cover" @error="emit('avatar-error', $event)" />
          <span v-else>{{ avatarText }}</span>
        </button>
        <button v-else type="button" class="rail-icon-btn flex h-9 w-9 items-center justify-center rounded-lg text-sm font-semibold" :title="t('app.sidebar.login_register')" @click="emit('login')">?</button>
        <button
          v-if="loggedIn"
          type="button"
          class="rail-icon-btn flex h-9 w-9 items-center justify-center rounded-lg"
          :aria-label="t('app.account.settings')"
          :title="t('app.account.settings')"
          @click.stop="emit('personalization')"
        >
          <svg class="h-[18px] w-[18px]" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6V21h-4v-1a1.7 1.7 0 0 0-1-.6 1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1H3v-4h1a1.7 1.7 0 0 0 .6-1 1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6V3h4v1a1.7 1.7 0 0 0 1 .6 1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.18.37.39.7.6 1h1v4h-1a1.7 1.7 0 0 0-.6 1Z" />
          </svg>
        </button>
      </template>

      <template v-else>
        <div v-if="!desktop && mobile && loggedIn" class="sidebar-user-card flex items-center gap-2.5 rounded-xl p-2">
          <div class="h-8 w-8 shrink-0 overflow-hidden rounded-[10px] bg-[#2563eb] flex items-center justify-center text-white text-[11px] font-bold">
            <img v-if="avatarUrl" :src="avatarUrl" alt="" class="w-full h-full object-cover" @error="emit('avatar-error', $event)" />
            <span v-else>{{ avatarText }}</span>
          </div>
          <div class="flex-1 min-w-0">
            <div class="text-[13px] font-semibold leading-5 text-[var(--app-text)] truncate">{{ displayName }}</div>
          </div>
          <button
            type="button"
            class="sidebar-settings-btn flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors"
            :aria-label="t('app.account.settings')"
            :title="t('app.account.settings')"
            @click.stop="emit('personalization')"
          >
            <svg class="h-[18px] w-[18px]" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6V21h-4v-1a1.7 1.7 0 0 0-1-.6 1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1H3v-4h1a1.7 1.7 0 0 0 .6-1 1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6V3h4v1a1.7 1.7 0 0 0 1 .6 1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.18.37.39.7.6 1h1v4h-1a1.7 1.7 0 0 0-.6 1Z" />
            </svg>
          </button>
          <button
            v-if="!hideMobileLogout"
            type="button"
            class="shrink-0 rounded-lg px-2.5 py-1.5 text-xs font-medium text-red-600 transition-colors hover:bg-red-50 active:bg-red-100"
            @click.stop="emit('logout')"
          >
            {{ t('app.account.logout') }}
          </button>
        </div>
        <div
          v-else-if="!desktop && loggedIn"
          class="sidebar-user-card flex items-center gap-2 p-2 rounded-xl cursor-pointer transition-colors"
          @click.stop="emit('account')"
        >
          <div class="h-8 w-8 shrink-0 rounded-[10px] overflow-hidden bg-[#2563eb] flex items-center justify-center text-white text-[11px] font-bold">
            <img v-if="avatarUrl" :src="avatarUrl" alt="" class="w-full h-full object-cover" @error="emit('avatar-error', $event)" />
            <span v-else>{{ avatarText }}</span>
          </div>
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-1">
              <span class="text-[13px] font-semibold leading-5 text-[var(--app-text)] truncate">{{ displayName }}</span>
              <svg class="w-3 h-3 shrink-0 text-[var(--app-text-faint)]" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
            </div>
            <div v-if="accountTierLabel" class="mt-0.5 truncate text-[11px] leading-4 text-[var(--app-text-muted)]">{{ accountTierLabel }}</div>
          </div>
          <button
            type="button"
            class="sidebar-settings-btn flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors"
            :aria-label="t('app.account.settings')"
            :title="t('app.account.settings')"
            @click.stop="emit('personalization')"
          >
            <svg class="h-[18px] w-[18px]" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6V21h-4v-1a1.7 1.7 0 0 0-1-.6 1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1H3v-4h1a1.7 1.7 0 0 0 .6-1 1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6V3h4v1a1.7 1.7 0 0 0 1 .6 1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.18.37.39.7.6 1h1v4h-1a1.7 1.7 0 0 0-.6 1Z" />
            </svg>
          </button>
        </div>
        <div v-else-if="!desktop && (!mobile || !hideMobileLogout)" class="sidebar-user-card flex items-center gap-3 rounded-xl p-2 cursor-pointer transition-colors" @click="emit('login')">
          <div class="h-8 w-8 rounded-[10px] bg-[var(--app-surface-2)] flex items-center justify-center text-[var(--app-text-faint)] font-bold border border-dashed border-[var(--app-border-strong)]">?</div>
          <div class="text-[13px] font-semibold text-[var(--app-text-secondary)]">{{ t('app.sidebar.login_register') }}</div>
        </div>
      </template>
      <slot v-if="!mobile" name="account-menu" />
    </div>
  </aside>
</template>

<style scoped>
.app-sidebar {
  --sidebar-hover: rgba(15, 23, 42, 0.055);
  border-right-color: var(--app-border, rgba(15, 23, 42, 0.08));
  color: var(--app-text, #0f172a);
}
:global(html.theme-dark) .app-sidebar {
  --sidebar-hover: rgba(255, 255, 255, 0.07);
}

.sidebar-icon-btn {
  color: var(--app-text-muted, #64748b);
}
.sidebar-icon-btn:hover {
  background: var(--sidebar-hover);
  color: var(--app-text, #0f172a);
}

.sidebar-new-chat-btn {
  border-color: transparent;
  background: #2563eb;
  color: #ffffff;
  box-shadow: 0 1px 2px rgba(37, 99, 235, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.12);
}
.sidebar-new-chat-btn:hover {
  border-color: transparent;
  background: #1d4ed8;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.12);
}
.sidebar-new-chat-btn:active {
  background: #1e40af;
}
.sidebar-new-chat-icon {
  color: currentColor;
}

.sidebar-nav-compact {
  border: 0;
  background: transparent;
  color: var(--app-text-secondary, #475569);
  box-shadow: none;
}
.sidebar-nav-compact:hover {
  background: var(--sidebar-hover);
  color: var(--app-text, #0f172a);
}
.sidebar-nav-compact.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.08));
  color: var(--app-primary, #2563eb);
}

.sidebar-search-btn {
  border: 1px solid var(--app-border, rgba(15, 23, 42, 0.08));
  background: var(--app-surface, #ffffff);
  color: var(--app-text-secondary, #475569);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}
.sidebar-search-btn:hover {
  border-color: var(--app-border-strong, rgba(15, 23, 42, 0.14));
  background: var(--app-surface, #ffffff);
  color: var(--app-text, #0f172a);
}
.sidebar-search-btn.is-active {
  border-color: var(--app-primary-border, rgba(37, 99, 235, 0.24));
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.08));
  color: var(--app-primary, #2563eb);
}

.sidebar-icon-btn:focus-visible,
.sidebar-new-chat-btn:focus-visible,
.sidebar-nav-compact:focus-visible,
.sidebar-portal-btn:focus-visible,
.sidebar-settings-btn:focus-visible {
  outline: 2px solid var(--app-primary, #2563eb);
  outline-offset: 1px;
}

.rail-icon-btn {
  border: 0;
  background: transparent;
  color: var(--app-text-muted, #64748b);
  transition: background-color 0.15s ease, color 0.15s ease;
}
.rail-icon-btn:hover {
  background: var(--sidebar-hover);
  color: var(--app-text, #0f172a);
}
.rail-icon-btn.is-primary {
  background: #2563eb;
  color: #ffffff;
  box-shadow: 0 1px 2px rgba(37, 99, 235, 0.24);
}
.rail-icon-btn.is-primary:hover {
  background: #1d4ed8;
  color: #ffffff;
}
.rail-icon-btn.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.12));
  color: var(--app-primary, #2563eb);
}

.sidebar-portal-btn {
  border: 0;
  background: transparent;
  color: var(--app-text-secondary, #475569);
  box-shadow: none;
}
.sidebar-portal-btn:hover {
  background: var(--sidebar-hover);
  color: var(--app-text, #0f172a);
}
.sidebar-portal-btn.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.08));
  color: var(--app-primary, #2563eb);
}
.sidebar-portal-icon {
  color: currentColor;
  opacity: 1;
}

.sidebar-user-card {
  transition: background-color 0.15s ease;
}
.sidebar-user-card:hover {
  background: var(--sidebar-hover);
}
.sidebar-settings-btn {
  color: var(--app-text-muted, #64748b);
  transition: background-color 0.15s ease, color 0.15s ease;
}
.sidebar-settings-btn:hover {
  background: var(--sidebar-hover);
  color: var(--app-text, #0f172a);
}
.sidebar-footer {
  background: transparent;
}

.app-sidebar--rail .plugin-shortcuts {
  display: none;
}

.sidebar-quick-actions :deep(.enterprise-inbox-icon-btn) {
  width: 32px;
  height: 36px;
  border-radius: 10px;
}
</style>
