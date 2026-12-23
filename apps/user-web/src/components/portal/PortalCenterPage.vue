<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { fetchVisiblePortalCatalog, type PortalCatalog, type PortalVisibleApp } from '../../api/appPortal'
import { t } from '../../composables/i18n'
import { filterPortalCatalog } from './portalCatalog'
import { PortalUsageTracker } from './portalTelemetry'

const catalog = ref<PortalCatalog>({ categories: [], totalApps: 0 })
const loading = ref(false)
const errorText = ref('')
const keyword = ref('')

const activeApp = ref<PortalVisibleApp | null>(null)
const iframeKey = ref(0)
const hintVisible = ref(true)

const tracker = new PortalUsageTracker()
const currentFromSearch = ref(false)
let loadTimer: ReturnType<typeof setTimeout> | null = null
let heartbeatTimer: ReturnType<typeof setInterval> | null = null

const filtered = computed(() => filterPortalCatalog(catalog.value, keyword.value))

function clearLoadTimer() {
  if (loadTimer !== null) {
    clearTimeout(loadTimer)
    loadTimer = null
  }
}

function startLoadWatch() {
  clearLoadTimer()
  loadTimer = setTimeout(() => {
    tracker.trackLoadTimeout()
    loadTimer = null
  }, 15000)
}

function onIframeLoaded() {
  clearLoadTimer()
}

function openExternal(url: string) {
  if (!url) return
  window.open(url, '_blank', 'noopener,noreferrer')
}

function openApp(app: PortalVisibleApp) {
  const fromSearch = keyword.value.trim().length > 0
  if (app.openMode === 'window') {
    tracker.trackOpenWindow(app.id, fromSearch, 'card')
    openExternal(app.url)
    return
  }
  tracker.trackOpenIframe(app.id, fromSearch)
  currentFromSearch.value = fromSearch
  activeApp.value = app
  iframeKey.value += 1
  hintVisible.value = true
  startLoadWatch()
}

function openCardInNewWindow(app: PortalVisibleApp) {
  tracker.trackOpenWindow(app.id, keyword.value.trim().length > 0, 'card_new_window')
  openExternal(app.url)
}

function refreshIframe() {
  iframeKey.value += 1
  startLoadWatch()
}

function jumpOutToWindow() {
  if (!activeApp.value) return
  tracker.trackJumpOutWindow(currentFromSearch.value)
  openExternal(activeApp.value.url)
}

function closeActiveApp() {
  clearLoadTimer()
  tracker.close('back')
  activeApp.value = null
}

function onPageHide() {
  clearLoadTimer()
  tracker.close('unload')
}

function findAppInCatalog(appId: string): PortalVisibleApp | null {
  for (const category of catalog.value.categories) {
    const found = category.apps.find(app => app.id === appId)
    if (found) return found
  }
  return null
}

async function loadCatalog() {
  loading.value = true
  errorText.value = ''
  try {
    const next = await fetchVisiblePortalCatalog()
    catalog.value = next
    if (activeApp.value) {
      activeApp.value = findAppInCatalog(activeApp.value.id)
    }
  } catch (err: any) {
    errorText.value = err?.response?.data?.detail || err?.message || t('portal.loadFailed')
  } finally {
    loading.value = false
  }
}

function initialOf(name: string): string {
  return String(name || '').trim().slice(0, 1) || 'A'
}

onMounted(() => {
  heartbeatTimer = setInterval(() => {
    tracker.sendHeartbeat(typeof document === 'undefined' || document.visibilityState === 'visible')
  }, 30000)
  window.addEventListener('pagehide', onPageHide)
  void loadCatalog()
})

onBeforeUnmount(() => {
  clearLoadTimer()
  if (heartbeatTimer !== null) {
    clearInterval(heartbeatTimer)
    heartbeatTimer = null
  }
  window.removeEventListener('pagehide', onPageHide)
  tracker.close('switch')
})
</script>

<template>
  <div class="portal-center flex h-full min-h-0 w-full flex-1 flex-col overflow-hidden">
    <!-- Embedded iframe workspace -->
    <div v-if="activeApp" class="portal-workspace flex h-full min-h-0 w-full flex-1 flex-col">
      <div class="portal-toolbar flex flex-wrap items-center gap-2 border-b border-slate-200 px-3 py-2.5 sm:px-5">
        <button
          type="button"
          class="portal-tool-btn inline-flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium transition-colors"
          @click="closeActiveApp"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg>
          <span>{{ t('portal.back') }}</span>
        </button>
        <span class="min-w-[110px] flex-1 truncate text-sm font-semibold">{{ activeApp.name }}</span>
        <button
          type="button"
          class="portal-tool-btn inline-flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm transition-colors"
          :title="t('portal.refresh')"
          @click="refreshIframe"
        >
          <svg viewBox="0 0 24 24" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36M21 3v6h-6" /></svg>
          <span class="hidden sm:inline">{{ t('portal.refresh') }}</span>
        </button>
        <button
          type="button"
          class="portal-primary-btn inline-flex h-9 items-center gap-1.5 rounded-lg px-3 text-sm font-medium transition-colors"
          @click="jumpOutToWindow"
        >
          <span class="hidden sm:inline">{{ t('portal.openExternal') }}</span>
          <span class="sm:hidden">{{ t('portal.openExternalShort') }}</span>
        </button>
      </div>

      <div v-if="hintVisible" class="flex items-start gap-2 border-b border-amber-200/70 bg-amber-50 px-4 py-2 text-xs text-amber-800">
        <span class="flex-1">{{ t('portal.iframeHint') }}</span>
        <button
          type="button"
          class="rounded px-1.5 text-amber-700 hover:bg-amber-100"
          :aria-label="t('portal.dismissHint')"
          @click="hintVisible = false"
        >
          ✕
        </button>
      </div>

      <div class="relative min-h-0 w-full flex-1 bg-white">
        <iframe
          :key="`${activeApp.id}:${iframeKey}`"
          :src="activeApp.url"
          :title="activeApp.name"
          class="h-full w-full border-0 bg-white"
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-downloads allow-modals"
          referrerpolicy="no-referrer"
          @load="onIframeLoaded"
        />
      </div>
    </div>

    <!-- Catalog overview -->
    <div v-else class="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6">
      <div class="portal-header mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 class="portal-title text-xl font-bold tracking-tight sm:text-2xl">{{ t('portal.title') }}</h1>
          <p class="portal-subtitle mt-1 text-sm">{{ t('portal.subtitle') }}</p>
        </div>
        <div class="flex w-full items-center gap-2 sm:w-auto">
          <div class="relative min-w-0 flex-1 sm:w-64 sm:flex-none">
            <svg viewBox="0 0 24 24" class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
            <input
              v-model="keyword"
              type="text"
              class="portal-search h-10 w-full rounded-xl border pl-9 pr-8 text-sm outline-none transition-colors focus:border-blue-500"
              :placeholder="t('portal.searchPlaceholder')"
            />
            <button
              v-if="keyword"
              type="button"
              class="absolute right-2 top-1/2 -translate-y-1/2 rounded px-1 text-slate-400 hover:text-slate-700"
              :aria-label="t('portal.clearSearch')"
              @click="keyword = ''"
            >✕</button>
          </div>
          <button
            type="button"
            class="portal-tool-btn inline-flex h-10 shrink-0 items-center justify-center rounded-xl border px-3 text-sm transition-colors"
            :title="t('portal.refresh')"
            @click="loadCatalog"
          >
            <svg viewBox="0 0 24 24" class="h-4 w-4" :class="{ 'animate-spin': loading }" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36M21 3v6h-6" /></svg>
          </button>
        </div>
      </div>

      <div v-if="loading && !catalog.totalApps" class="flex items-center justify-center py-20">
        <div class="h-8 w-8 animate-spin rounded-full border-4 border-blue-200 border-t-blue-600" role="status" :aria-label="t('portal.loading')"></div>
      </div>

      <div v-else-if="errorText" class="portal-card rounded-2xl border p-6 text-center">
        <p class="portal-card-desc mb-4 text-sm">{{ errorText }}</p>
        <button type="button" class="portal-primary-btn rounded-xl px-4 py-2 text-sm font-medium" @click="loadCatalog">
          {{ t('portal.retry') }}
        </button>
      </div>

      <div v-else-if="!filtered.categories.length" class="portal-card rounded-2xl border px-6 py-14 text-center">
        <div class="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-500">
          <svg viewBox="0 0 24 24" class="h-7 w-7" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
        </div>
        <p class="portal-title mb-2 text-base font-semibold">{{ keyword.trim() ? t('portal.noMatch') : t('portal.empty') }}</p>
        <button
          v-if="keyword.trim()"
          type="button"
          class="portal-primary-btn mt-3 rounded-xl px-4 py-2 text-sm font-medium"
          @click="keyword = ''"
        >
          {{ t('portal.clearSearch') }}
        </button>
      </div>

      <section v-for="category in filtered.categories" :key="category.id" class="mb-7 last:mb-0">
        <div class="mb-3 flex flex-wrap items-baseline gap-2">
          <h2 class="portal-title text-base font-semibold">{{ category.name }}</h2>
          <span class="portal-muted text-xs">{{ category.apps.length }}</span>
        </div>
        <p v-if="category.description" class="portal-subtitle -mt-1.5 mb-3 text-xs">{{ category.description }}</p>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          <article
            v-for="app in category.apps"
            :key="app.id"
            class="portal-card group flex cursor-pointer flex-col rounded-2xl border p-4 transition-all hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md"
            role="button"
            tabindex="0"
            @click="openApp(app)"
            @keydown.enter="openApp(app)"
          >
            <div class="mb-3 flex items-start gap-3">
              <div
                class="flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-xl text-base font-bold"
                :style="{ backgroundColor: `${app.iconColor || '#2563eb'}16`, color: app.iconColor || '#2563eb' }"
              >
                <img v-if="app.iconUrl" :src="app.iconUrl" :alt="app.name" class="h-full w-full object-cover" />
                <span v-else>{{ initialOf(app.name) }}</span>
              </div>
              <div class="min-w-0 flex-1">
                <div class="portal-title truncate text-sm font-semibold" :title="app.name">{{ app.name }}</div>
                <span class="mt-1 inline-block rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-500 dark:bg-slate-700 dark:text-slate-300">
                  {{ app.openMode === 'window' ? t('portal.modeWindow') : t('portal.modeIframe') }}
                </span>
              </div>
            </div>

            <p class="portal-card-desc mb-3 line-clamp-2 min-h-[2.5rem] text-xs leading-relaxed">
              {{ app.description || t('portal.noDescription') }}
            </p>

            <div v-if="app.tags?.length" class="mb-3 flex flex-wrap gap-1">
              <span
                v-for="tag in app.tags.slice(0, 3)"
                :key="tag"
                class="portal-tag rounded-md px-1.5 py-0.5 text-[11px]"
              >{{ tag }}</span>
            </div>

            <div class="mt-auto flex items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-700/60" @click.stop>
              <button
                type="button"
                class="portal-open-btn text-xs font-semibold transition-colors"
                @click="openApp(app)"
              >
                {{ app.openMode === 'window' ? t('portal.openExternal') : t('portal.openInline') }}
              </button>
              <button
                v-if="app.openMode !== 'window'"
                type="button"
                class="portal-tool-btn inline-flex h-7 items-center gap-1 rounded-lg px-2 text-xs transition-colors"
                :title="t('portal.openExternal')"
                @click="openCardInNewWindow(app)"
              >
                <svg viewBox="0 0 24 24" class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 4h6v6M20 4 10 14M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" /></svg>
                <span class="hidden sm:inline">{{ t('portal.openExternalShort') }}</span>
              </button>
            </div>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.portal-center {
  background: var(--app-bg, #f8fafc);
  color: var(--app-text, #0f172a);
}
.portal-title {
  color: var(--app-text, #0f172a);
}
.portal-subtitle,
.portal-muted {
  color: var(--app-text-secondary, #64748b);
}
.portal-card {
  background: #ffffff;
  border-color: rgba(226, 232, 240, 0.9);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}
.portal-card-desc {
  color: #64748b;
}
.portal-tag {
  background: #f1f5f9;
  color: #475569;
}
.portal-search {
  background: #ffffff;
  border-color: #dbe3ee;
  color: #0f172a;
}
.portal-tool-btn {
  background: transparent;
  color: #475569;
  border-color: transparent;
}
.portal-toolbar .portal-tool-btn {
  border-color: #e2e8f0;
}
.portal-tool-btn:hover {
  background: rgba(37, 99, 235, 0.07);
  color: #1d4ed8;
}
.portal-primary-btn {
  background: #2563eb;
  color: #ffffff;
}
.portal-primary-btn:hover {
  background: #1d4ed8;
}
.portal-open-btn {
  color: #2563eb;
}
.portal-open-btn:hover {
  color: #1d4ed8;
}
.portal-workspace .portal-toolbar {
  background: #ffffff;
  color: #0f172a;
}

:global(html.theme-dark .portal-center) {
  background: #0b1220;
  color: #e2e8f0;
}
:global(html.theme-dark .portal-title) {
  color: #f1f5f9;
}
:global(html.theme-dark .portal-subtitle),
:global(html.theme-dark .portal-muted),
:global(html.theme-dark .portal-card-desc) {
  color: #94a3b8;
}
:global(html.theme-dark .portal-card) {
  background: #111c30;
  border-color: rgba(51, 65, 85, 0.75);
  box-shadow: none;
}
:global(html.theme-dark .portal-tag) {
  background: rgba(51, 65, 85, 0.55);
  color: #cbd5e1;
}
:global(html.theme-dark .portal-search) {
  background: #111c30;
  border-color: #29384f;
  color: #e2e8f0;
}
:global(html.theme-dark .portal-tool-btn) {
  color: #cbd5e1;
}
:global(html.theme-dark .portal-toolbar .portal-tool-btn) {
  border-color: #29384f;
}
:global(html.theme-dark .portal-workspace .portal-toolbar) {
  background: #111c30;
  color: #f1f5f9;
  border-color: #29384f;
}
</style>
