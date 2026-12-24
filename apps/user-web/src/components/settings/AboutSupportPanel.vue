<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  capabilities,
  getDesktopUpdateState,
  getSettings,
  hasNativeDesktopAutomation,
} from '../../platform'
import DesktopUpdateCard from '../desktop/DesktopUpdateCard.vue'
import CuaSystemPermissionsCard from './desktop-automation/CuaSystemPermissionsCard.vue'
import { t, useLocale } from '../../composables/i18n'
import { copyTextToClipboard } from '../../utils/copyTextToClipboard'

defineProps<{ mainId: string; userId: string | null }>()
const { locale } = useLocale()

type HealthState = {
  phase: 'checking' | 'online' | 'offline'
  version?: string
  dshHost?: string
  service?: string
  checkedAt?: number
}

const health = ref<HealthState>({ phase: 'checking' })
const desktopVersion = ref('')
const serviceUrl = ref('')
const diagnosticsTip = ref('')
let healthRequest = 0
let tipTimer: ReturnType<typeof setTimeout> | undefined

const nativeAutomation = hasNativeDesktopAutomation()
const feedbackUrl = String(import.meta.env.VITE_FEEDBACK_URL || '').trim()
const feedbackEmail = String(import.meta.env.VITE_FEEDBACK_EMAIL || '').trim()
const feedbackHref = computed(() => {
  if (feedbackUrl) return feedbackUrl
  return feedbackEmail ? `mailto:${feedbackEmail}` : ''
})

const currentVersion = computed(() => desktopVersion.value || health.value.version || '')
const platformLabel = computed(() => capabilities.isDesktop ? t('about.platform_desktop') : t('about.platform_web'))
const serviceLabel = computed(() => {
  if (health.value.phase === 'checking') return t('about.service_checking')
  return health.value.phase === 'online' ? t('about.service_online') : t('about.service_offline')
})
const runtimeLabel = computed(() => {
  if (health.value.phase !== 'online') return t('about.service_runtime_unknown')
  if (health.value.dshHost === 'healthy') return t('about.service_runtime_healthy')
  if (health.value.dshHost === 'degraded') return t('about.service_runtime_degraded')
  return t('about.service_runtime_unknown')
})
const checkedAtLabel = computed(() => {
  if (!health.value.checkedAt) return ''
  try {
    const time = new Date(health.value.checkedAt).toLocaleTimeString(locale.value === 'en' ? 'en-US' : 'zh-CN', {
      hour: '2-digit', minute: '2-digit', second: '2-digit',
    })
    return t('about.service_checked_at', { time })
  } catch { return '' }
})

async function refreshHealth(): Promise<void> {
  const request = ++healthRequest
  health.value = { ...health.value, phase: 'checking' }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 8000)
  try {
    const response = await fetch('/askai-api/health', {
      method: 'GET',
      headers: { Accept: 'application/json' },
      cache: 'no-store',
      signal: controller.signal,
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json().catch(() => ({}))
    if (request !== healthRequest) return
    health.value = {
      phase: data?.status === 'ok' ? 'online' : 'offline',
      version: typeof data?.version === 'string' ? data.version : '',
      dshHost: typeof data?.dsh_host === 'string' ? data.dsh_host : '',
      service: typeof data?.service === 'string' ? data.service : '',
      checkedAt: Date.now(),
    }
  } catch {
    if (request !== healthRequest) return
    health.value = { phase: 'offline', checkedAt: Date.now() }
  } finally {
    clearTimeout(timer)
  }
}

function clearTip(): void {
  if (tipTimer) clearTimeout(tipTimer)
  tipTimer = undefined
  diagnosticsTip.value = ''
}

function buildDiagnostics(): string {
  return [
    'MOVO 诊断信息',
    `时间: ${new Date().toISOString()}`,
    `版本: ${currentVersion.value || 'unknown'}`,
    `运行环境: ${capabilities.isDesktop ? 'desktop' : 'web'}`,
    `服务状态: ${health.value.phase}${health.value.version ? ` v${health.value.version}` : ''}`,
    `智能体内核: ${health.value.dshHost || 'unknown'}`,
    `界面语言: ${locale.value}`,
    `当前页面: ${typeof location !== 'undefined' ? location.pathname : ''}`,
    `浏览器: ${typeof navigator !== 'undefined' ? navigator.userAgent : ''}`,
  ].join('\n')
}

async function copyDiagnostics(): Promise<void> {
  clearTip()
  try {
    await copyTextToClipboard(buildDiagnostics())
    diagnosticsTip.value = t('about.feedback_copied')
  } catch {
    diagnosticsTip.value = t('about.feedback_copy_failed')
  }
  tipTimer = setTimeout(clearTip, 3500)
}

onMounted(async () => {
  void refreshHealth()
  if (capabilities.isDesktop) {
    try {
      const state = await getDesktopUpdateState()
      desktopVersion.value = state.current_version || ''
    } catch { /* Non-fatal: version falls back to the server version. */ }
    try {
      const settings = await getSettings()
      serviceUrl.value = settings.service_url || ''
    } catch { /* Non-fatal. */ }
  }
})

onBeforeUnmount(() => {
  healthRequest++
  clearTip()
})
</script>

<template>
  <div class="space-y-4">
    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="mb-3">
        <div class="text-sm font-semibold text-[var(--app-text)]">{{ t('about.version_title') }}</div>
        <div class="mt-0.5 text-xs text-[var(--app-text-muted)]">{{ t('about.version_desc') }}</div>
      </div>
      <div class="grid gap-2.5 sm:grid-cols-3">
        <div class="rounded-xl bg-[var(--app-surface-2)] px-3.5 py-3">
          <div class="text-[11px] text-[var(--app-text-muted)]">{{ t('about.version_label') }}</div>
          <div class="mt-1 text-sm font-semibold tabular-nums text-[var(--app-text)]">
            {{ currentVersion ? `v${currentVersion}` : t('about.version_unknown') }}
          </div>
        </div>
        <div class="rounded-xl bg-[var(--app-surface-2)] px-3.5 py-3">
          <div class="text-[11px] text-[var(--app-text-muted)]">{{ t('about.environment') }}</div>
          <div class="mt-1 text-sm font-semibold text-[var(--app-text)]">{{ platformLabel }}</div>
        </div>
        <div class="rounded-xl bg-[var(--app-surface-2)] px-3.5 py-3">
          <div class="text-[11px] text-[var(--app-text-muted)]">{{ t('about.service_server_version') }}</div>
          <div class="mt-1 text-sm font-semibold tabular-nums text-[var(--app-text)]">
            {{ health.version ? `v${health.version}` : '—' }}
          </div>
        </div>
      </div>
      <p v-if="serviceUrl" class="mt-2 truncate text-[11px] text-[var(--app-text-muted)]">{{ serviceUrl }}</p>
    </section>

    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="flex items-start justify-between gap-3">
        <div>
          <div class="text-sm font-semibold text-[var(--app-text)]">{{ t('about.service_title') }}</div>
          <div class="mt-2 flex items-center gap-2 text-sm">
            <span
              class="h-2 w-2 shrink-0 rounded-full"
              :class="health.phase === 'online' ? 'bg-emerald-500' : health.phase === 'checking' ? 'animate-pulse bg-amber-400' : 'bg-rose-500'"
            />
            <span
              class="font-medium"
              :class="health.phase === 'online' ? 'text-emerald-700' : health.phase === 'checking' ? 'text-amber-700' : 'text-rose-700'"
            >{{ serviceLabel }}</span>
          </div>
        </div>
        <button
          type="button"
          class="shrink-0 rounded-xl border border-[var(--app-border-strong)] bg-[var(--app-surface)] px-3 py-1.5 text-xs font-medium text-[var(--app-text-secondary)] transition-colors hover:border-[#2563eb]/50 hover:text-[#2563eb] disabled:cursor-wait disabled:opacity-60"
          :disabled="health.phase === 'checking'"
          @click="refreshHealth"
        >
          {{ t('about.service_recheck') }}
        </button>
      </div>
      <div class="mt-3 grid gap-2 text-xs text-[var(--app-text-secondary)] sm:grid-cols-2">
        <div class="rounded-xl bg-[var(--app-surface-2)] px-3 py-2.5">
          <span class="text-[var(--app-text-muted)]">{{ t('about.service_runtime') }}：</span>
          <span class="font-medium text-[var(--app-text)]">{{ runtimeLabel }}</span>
        </div>
        <div v-if="checkedAtLabel" class="rounded-xl bg-[var(--app-surface-2)] px-3 py-2.5 text-[var(--app-text-muted)]">
          {{ checkedAtLabel }}
        </div>
      </div>
    </section>

    <template v-if="capabilities.desktopUpdates">
      <DesktopUpdateCard />
    </template>

    <template v-if="nativeAutomation">
      <CuaSystemPermissionsCard />
    </template>

    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="text-sm font-semibold text-[var(--app-text)]">{{ t('about.feedback_title') }}</div>
      <p class="mt-1 text-xs leading-relaxed text-[var(--app-text-muted)]">{{ t('about.feedback_desc') }}</p>
      <div class="mt-3 flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="h-9 rounded-xl border border-[var(--app-border-strong)] bg-[var(--app-surface)] px-3.5 text-xs font-medium text-[var(--app-text-secondary)] transition-colors hover:border-[#2563eb]/50 hover:text-[#2563eb]"
          @click="copyDiagnostics"
        >
          {{ t('about.feedback_copy') }}
        </button>
        <a
          v-if="feedbackHref"
          :href="feedbackHref"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex h-9 items-center rounded-xl bg-[#2563eb] px-3.5 text-xs font-semibold text-white transition-colors hover:bg-[#1d4ed8]"
        >
          {{ t('about.feedback_contact') }}
        </a>
        <span v-if="diagnosticsTip" class="text-xs text-emerald-600">{{ diagnosticsTip }}</span>
        <span v-else-if="!feedbackHref" class="text-xs text-[var(--app-text-muted)]">{{ t('about.feedback_no_channel') }}</span>
      </div>
    </section>

    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="flex items-center justify-between gap-3">
        <span class="text-sm font-semibold text-[var(--app-text)]">{{ t('about.developer_title') }}</span>
        <span class="text-sm font-medium text-[var(--app-text-secondary)]">{{ t('about.developer_name') }}</span>
      </div>
    </section>
  </div>
</template>