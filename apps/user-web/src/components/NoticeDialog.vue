<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getActiveNotices, getNoticeReceipts, markNoticeAck, markNoticeSeen, type GlobalNotice } from '../api/notifications'
import { t } from '../composables/i18n'

const STORAGE_KEY = 'movo.seen_notices'
const visible = ref(false)
const notices = ref<GlobalNotice[]>([])

function isLoggedIn(): boolean {
  return typeof window !== 'undefined' && Boolean(window.localStorage.getItem('auth_token'))
}

function loadSeen(): Set<string> {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    return new Set(raw ? (JSON.parse(raw) as string[]) : [])
  } catch {
    return new Set()
  }
}

function kindLabel(kind: string): string {
  return t(`notice.kind.${kind}`)
}

function formatTime(value?: string | null): string {
  return value ? new Date(value).toLocaleString() : ''
}

async function refresh() {
  try {
    const payload = await getActiveNotices()
    const loggedIn = isLoggedIn()
    let ackIds = new Set<string>()
    if (loggedIn) {
      try {
        const receipts = await getNoticeReceipts()
        ackIds = new Set(receipts.ackIds || [])
      } catch {
        // fall back to showing notices when receipts cannot be loaded
      }
    }
    const localSeen = loggedIn ? new Set<string>() : loadSeen()
    const pending = (payload.items || []).filter(item => !ackIds.has(item.id) && !localSeen.has(item.id))
    if (pending.length) {
      notices.value = pending
      visible.value = true
      if (loggedIn) {
        for (const item of pending) void markNoticeSeen(item.id).catch(() => {})
      }
    }
  } catch {
    // ignore transient failures
  }
}

async function acknowledge() {
  const items = notices.value
  visible.value = false
  if (isLoggedIn()) {
    await Promise.allSettled(items.map(item => markNoticeAck(item.id)))
    return
  }
  const seen = loadSeen()
  for (const item of items) seen.add(item.id)
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify([...seen]))
  } catch {
    // ignore storage failures
  }
}

onMounted(() => { void refresh() })
</script>

<template>
  <div v-if="visible" class="notice-dialog-mask">
    <div class="notice-dialog" role="dialog" aria-modal="true">
      <div class="notice-dialog-header">
        <span>{{ t('notice.dialog_title') }}</span>
        <button type="button" class="notice-dialog-close" :aria-label="t('notice.dismiss')" @click="acknowledge">×</button>
      </div>
      <div class="notice-dialog-body">
        <div v-for="item in notices" :key="item.id" class="notice-dialog-item">
          <div class="notice-dialog-meta">
            <span class="notice-kind">{{ kindLabel(item.kind) }}</span>
            <span v-if="item.version" class="notice-version">{{ item.version }}</span>
            <span v-if="item.createdAt" class="notice-date">{{ formatTime(item.createdAt) }}</span>
          </div>
          <h3 class="notice-dialog-title">{{ item.title }}</h3>
          <p class="notice-dialog-text">{{ item.body }}</p>
        </div>
      </div>
      <div class="notice-dialog-footer">
        <button type="button" class="notice-dialog-button" @click="acknowledge">{{ t('notice.acknowledge') }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.notice-dialog-mask {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.45);
}

.notice-dialog {
  width: 520px;
  max-width: 100%;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  color: #1f2937;
  font-size: 13px;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.16);
}

html.dark .notice-dialog {
  background: #1c2230;
  border-color: #334155;
  color: #e5e7eb;
}

.notice-dialog-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  border-bottom: 1px solid #e5e7eb;
  font-weight: 600;
  font-size: 14px;
}

html.dark .notice-dialog-header {
  border-color: #334155;
}

.notice-dialog-close {
  border: 0;
  background: transparent;
  color: inherit;
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
  opacity: 0.6;
}

.notice-dialog-close:hover {
  opacity: 1;
}

.notice-dialog-body {
  max-height: 60vh;
  overflow-y: auto;
  padding: 4px 18px;
}

.notice-dialog-item {
  padding: 14px 0;
  border-bottom: 1px solid #f1f5f9;
}

.notice-dialog-item:last-child {
  border-bottom: 0;
}

html.dark .notice-dialog-item {
  border-color: #2b3445;
}

.notice-dialog-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #6b7280;
  font-size: 12px;
}

.notice-kind {
  padding: 1px 6px;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  color: #374151;
  font-weight: 500;
}

html.dark .notice-kind {
  border-color: #475569;
  color: #cbd5e1;
}

.notice-version,
.notice-date {
  opacity: 0.8;
}

.notice-dialog-title {
  margin: 8px 0 6px;
  font-size: 14px;
  font-weight: 600;
}

.notice-dialog-text {
  margin: 0;
  color: #4b5563;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

html.dark .notice-dialog-text {
  color: #9ca3af;
}

.notice-dialog-footer {
  display: flex;
  justify-content: flex-end;
  padding: 12px 18px;
  border-top: 1px solid #e5e7eb;
}

html.dark .notice-dialog-footer {
  border-color: #334155;
}

.notice-dialog-button {
  padding: 5px 16px;
  border: 1px solid #1f5eff;
  border-radius: 5px;
  background: #1f5eff;
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}

.notice-dialog-button:hover {
  background: #1a4fd6;
}
</style>
