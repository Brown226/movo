<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getNoticeHistory, type GlobalNotice, type NoticeKind } from '../../api/notifications'
import { t } from '../../composables/i18n'

const PER_KIND_LIMIT = 5
const records = ref<GlobalNotice[]>([])

const groupedRecords = computed(() => {
  const byKind = new Map<NoticeKind, GlobalNotice[]>()
  for (const item of records.value) {
    const list = byKind.get(item.kind) ?? []
    list.push(item)
    byKind.set(item.kind, list)
  }
  const selected: GlobalNotice[] = []
  for (const list of byKind.values()) {
    selected.push(...list.slice(0, PER_KIND_LIMIT))
  }
  return selected.sort((a, b) => (b.createdAt || '').localeCompare(a.createdAt || ''))
})

function kindLabel(kind: NoticeKind): string {
  return t(`notice.kind.${kind}`)
}

function formatTime(value?: string | null): string {
  return value ? new Date(value).toLocaleString() : ''
}

async function load() {
  try {
    records.value = await getNoticeHistory()
  } catch {
    records.value = []
  }
}

onMounted(load)
</script>

<template>
  <div class="notice-center">
    <div class="notice-center-head">
      <h3>{{ t('notice.center_title') }}</h3>
      <span class="notice-center-hint">{{ t('notice.center_hint') }}</span>
    </div>
    <div v-if="!groupedRecords.length" class="notice-center-empty">{{ t('notice.center_empty') }}</div>
    <ul v-else class="notice-center-list">
      <li v-for="item in groupedRecords" :key="item.id" class="notice-center-row">
        <div class="notice-center-row-top">
          <span class="notice-kind">{{ kindLabel(item.kind) }}</span>
          <span class="notice-center-title">{{ item.title }}</span>
          <span v-if="item.version" class="notice-center-version">{{ item.version }}</span>
          <span class="notice-center-time">{{ formatTime(item.createdAt) }}</span>
        </div>
        <p class="notice-center-body">{{ item.body }}</p>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.notice-center {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fff;
  overflow: hidden;
}

html.dark .notice-center {
  border-color: #334155;
  background: #1c2230;
}

.notice-center-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid #e5e7eb;
}

html.dark .notice-center-head {
  border-color: #334155;
}

.notice-center-head h3 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}

.notice-center-hint {
  color: #6b7280;
  font-size: 12px;
}

.notice-center-empty {
  padding: 28px 16px;
  text-align: center;
  color: #6b7280;
  font-size: 13px;
}

.notice-center-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.notice-center-row {
  padding: 12px 16px;
  border-bottom: 1px solid #f1f5f9;
}

.notice-center-row:last-child {
  border-bottom: 0;
}

html.dark .notice-center-row {
  border-color: #2b3445;
}

.notice-center-row-top {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.notice-kind {
  flex: none;
  padding: 1px 6px;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  color: #374151;
  font-size: 12px;
}

html.dark .notice-kind {
  border-color: #475569;
  color: #cbd5e1;
}

.notice-center-title {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.notice-center-version {
  flex: none;
  color: #6b7280;
  font-size: 12px;
}

.notice-center-time {
  flex: none;
  margin-left: auto;
  color: #6b7280;
  font-size: 12px;
}

.notice-center-body {
  margin: 6px 0 0;
  color: #4b5563;
  font-size: 12.5px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}

html.dark .notice-center-body,
html.dark .notice-center-time,
html.dark .notice-center-version,
html.dark .notice-center-hint {
  color: #9ca3af;
}
</style>
