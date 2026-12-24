<script setup lang="ts">
import { computed } from 'vue'
import { t } from '../composables/i18n'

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
}>()

const emit = defineEmits<{
  (event: 'action', icon: string): void
  (event: 'account'): void
  (event: 'login'): void
  (event: 'logout'): void
  (event: 'close-mobile-drawer'): void
  (event: 'collapse'): void
  (event: 'avatar-error', value: Event): void
}>()

const primaryActionItems = computed(() => props.items.filter(item => item.icon === 'plus'))
const secondaryActionItems = computed(() => props.items.filter(item => item.icon !== 'plus' && item.icon !== 'search' && item.icon !== 'portal'))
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
    <div v-if="!rail && !desktop" class="sidebar-brand-row flex h-14 items-center justify-between gap-2 px-3.5" aria-label="华数智能平台">
      <div class="flex min-w-0 items-center gap-2.5">
        <img src="/reactor-icon.png" alt="" class="sidebar-brand-icon h-8 w-8 shrink-0 rounded-lg bg-white object-contain p-0.5" />
        <span class="sidebar-brand-name truncate text-sm font-semibold tracking-wide text-slate-800">华数智能平台</span>
      </div>
      <button
        v-if="mobile"
        type="button"
        class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-slate-500 active:bg-slate-200/70"
        :aria-label="t('ui.close')"
        @click="emit('close-mobile-drawer')"
      >
        <svg viewBox="0 0 24 24" class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M18 6 6 18M6 6l12 12" />
        </svg>
      </button>
      <button
        v-else-if="collapsible"
        type="button"
        class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-black/5 hover:text-slate-800"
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
    <div v-if="!rail" class="sidebar-quick-actions flex flex-col gap-2 px-3 pb-3 pt-1.5">
      <button
        v-for="item in primaryActionItems"
        :key="item.label"
        type="button"
        class="sidebar-new-chat-btn group flex h-10 w-full items-center gap-2.5 rounded-xl border px-3 text-left text-sm font-semibold transition-colors"
        :title="item.label"
        @click="emit('action', item.icon)"
      >
        <span class="sidebar-new-chat-icon flex h-5 w-5 items-center justify-center rounded-full">
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
        </span>
        <span class="truncate">{{ item.label }}</span>
      </button>

      <!-- 定时任务与搜索图标同一行：左侧定时任务文字按钮，右侧搜索纯图标按钮 -->
      <div v-if="secondaryActionItems.length || searchActionItem" class="flex items-center gap-1.5">
        <button
          v-for="item in secondaryActionItems"
          :key="item.label"
          type="button"
          class="sidebar-nav-compact group flex h-9 min-w-0 flex-1 items-center justify-center gap-1.5 rounded-lg px-2 text-xs font-medium transition-colors"
          :title="item.label"
          @click="emit('action', item.icon)"
        >
          <svg v-if="item.icon === 'clock'" xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="shrink-0" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v4l2.5 2"/></svg>
          <span class="truncate">{{ item.label }}</span>
        </button>
        <button
          v-if="searchActionItem"
          type="button"
          class="sidebar-nav-compact flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition-colors"
          :class="{ 'is-active': searchOpen }"
          :aria-label="searchActionItem.label"
          :title="searchActionItem.label"
          @click="emit('action', searchActionItem.icon)"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="shrink-0" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        </button>
      </div>

      <button
        v-if="portalItem"
        type="button"
        class="sidebar-portal-btn group flex h-10 w-full items-center gap-2.5 rounded-xl px-3 text-left text-sm font-medium transition-colors"
        :class="{ 'is-active': portalActive }"
        :title="portalItem.label"
        @click="emit('action', 'portal')"
      >
        <span class="sidebar-portal-icon flex h-5 w-5 shrink-0 items-center justify-center">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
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
        v-if="portalItem"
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
      :class="rail ? 'mt-auto flex shrink-0 justify-center border-t py-3' : desktop ? 'desktop-account-menu-host mt-auto' : 'mt-auto border-t p-3'"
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
      </template>

      <template v-else>
        <div v-if="!desktop && mobile && loggedIn" class="flex items-center gap-2.5 p-2 rounded-xl">
          <div class="w-8 h-8 rounded-lg overflow-hidden bg-[#2563eb] flex items-center justify-center text-white text-xs font-bold shrink-0">
            <img v-if="avatarUrl" :src="avatarUrl" alt="" class="w-full h-full object-cover" @error="emit('avatar-error', $event)" />
            <span v-else>{{ avatarText }}</span>
          </div>
          <div class="flex-1 min-w-0">
            <div class="text-xs font-semibold text-gray-900 truncate">{{ displayName }}</div>
          </div>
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
          class="flex items-center gap-3 p-2 rounded-xl cursor-pointer transition-colors hover:bg-black/5"
          @click.stop="emit('account')"
        >
          <div class="w-8 h-8 shrink-0 rounded-lg overflow-hidden bg-[#2563eb] flex items-center justify-center text-white text-xs font-bold">
            <img v-if="avatarUrl" :src="avatarUrl" alt="" class="w-full h-full object-cover" @error="emit('avatar-error', $event)" />
            <span v-else>{{ avatarText }}</span>
          </div>
          <div class="flex-1 min-w-0">
            <div class="text-xs font-semibold text-slate-800 truncate">{{ displayName }}</div>
          </div>
          <svg class="w-3.5 h-3.5 text-gray-400 shrink-0" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>
        </div>
        <div v-else-if="!desktop && (!mobile || !hideMobileLogout)" class="flex items-center gap-3 p-2 rounded-xl cursor-pointer transition-colors hover:bg-black/5" @click="emit('login')">
          <div class="w-8 h-8 rounded-lg bg-gray-200 flex items-center justify-center text-gray-400 font-bold border border-gray-300 border-dashed">?</div>
          <div class="text-sm font-semibold text-gray-700">{{ t('app.sidebar.login_register') }}</div>
        </div>
      </template>
      <slot v-if="!mobile" name="account-menu" />
    </div>
  </aside>
</template>

<style scoped>
.sidebar-new-chat-btn {
  border-color: rgba(37, 99, 235, 0.22);
  background: var(--app-surface, #ffffff);
  color: var(--app-primary, #2563eb);
}
.sidebar-new-chat-btn:hover {
  border-color: rgba(37, 99, 235, 0.35);
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.06));
}
.sidebar-new-chat-icon {
  background: rgba(37, 99, 235, 0.1);
  color: var(--app-primary, #2563eb);
}

.sidebar-nav-compact {
  border: 0;
  background: rgba(15, 23, 42, 0.04);
  color: var(--app-text-secondary, #475569);
}
.sidebar-nav-compact:hover {
  background: rgba(15, 23, 42, 0.07);
  color: var(--app-text, #0f172a);
}
.sidebar-nav-compact.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.09));
  color: var(--app-primary, #1d4ed8);
}

.rail-icon-btn {
  border: 0;
  background: transparent;
  color: var(--app-text-secondary, #475569);
  transition: background-color 0.15s ease, color 0.15s ease;
}
.rail-icon-btn:hover {
  background: rgba(15, 23, 42, 0.06);
  color: var(--app-text, #0f172a);
}
.rail-icon-btn.is-primary {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.1));
  color: var(--app-primary, #2563eb);
}
.rail-icon-btn.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.12));
  color: var(--app-primary, #2563eb);
}

.sidebar-portal-btn {
  border: 0;
  background: transparent;
  color: var(--app-text-secondary, #334155);
}
.sidebar-portal-btn:hover {
  background: rgba(15, 23, 42, 0.05);
  color: var(--app-text, #0f172a);
}
.sidebar-portal-btn.is-active {
  background: var(--app-primary-soft, rgba(37, 99, 235, 0.09));
  color: var(--app-primary, #1d4ed8);
}
.sidebar-portal-icon {
  color: var(--app-text-muted, #475569);
}
.sidebar-portal-btn:hover .sidebar-portal-icon,
.sidebar-portal-btn.is-active .sidebar-portal-icon {
  color: currentColor;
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
