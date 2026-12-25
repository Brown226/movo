<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { NButton, NCheckbox, NDatePicker, NInput, NModal, NSelect, NSpace, useMessage } from 'naive-ui';
import { createNotice, deleteNotice, getNoticeRecipients, listNotices, updateNotice, type GlobalNotice, type NoticeAudience, type NoticeKind, type NoticePayload, type NoticeRecipients } from '@/api/notifications';
import { t } from '@/composables/i18n';

type NoticeStatus = 'active' | 'disabled' | 'scheduled' | 'expired';

const message = useMessage();
const loading = ref(false);
const saving = ref(false);
const notices = ref<GlobalNotice[]>([]);
const modalOpen = ref(false);
const editingId = ref<string | null>(null);
const form = ref<NoticePayload>(emptyForm());
const recipientsOpen = ref(false);
const recipientsLoading = ref(false);
const recipients = ref<NoticeRecipients | null>(null);
const recipientsTitle = ref('');

const kindOptions: Array<{ value: NoticeKind; label: string }> = [
  { label: 'info', value: 'info' },
  { label: 'warning', value: 'warning' },
  { label: 'maintenance', value: 'maintenance' },
  { label: 'release', value: 'release' },
];
const audienceOptions: Array<{ value: NoticeAudience; label: string }> = [
  { label: 'all', value: 'all' },
  { label: 'users', value: 'users' },
  { label: 'admins', value: 'admins' },
];

function emptyForm(): NoticePayload {
  return {
    title: '',
    body: '',
    kind: 'info',
    audience: 'all',
    version: '',
    startsAt: null,
    endsAt: null,
    enabled: true,
    pinned: false,
  };
}

function toTimestamp(value?: string | null): number | null {
  if (!value) return null;
  const ts = new Date(value).getTime();
  return Number.isFinite(ts) ? ts : null;
}

function toIso(value: number | null): string | null {
  return value ? new Date(value).toISOString() : null;
}

const startsAtTs = computed({
  get: () => toTimestamp(form.value.startsAt),
  set: (value: number | null) => { form.value.startsAt = toIso(value); },
});
const endsAtTs = computed({
  get: () => toTimestamp(form.value.endsAt),
  set: (value: number | null) => { form.value.endsAt = toIso(value); },
});

function statusOf(item: GlobalNotice): NoticeStatus {
  if (!item.enabled) return 'disabled';
  const now = Date.now();
  if (item.startsAt && toTimestamp(item.startsAt)! > now) return 'scheduled';
  if (item.endsAt && toTimestamp(item.endsAt)! < now) return 'expired';
  return 'active';
}

function windowText(item: GlobalNotice): string {
  const start = item.startsAt ? new Date(item.startsAt).toLocaleString() : '';
  const end = item.endsAt ? new Date(item.endsAt).toLocaleString() : '';
  if (start && end) return `${start} ~ ${end}`;
  return start || end || t('notices.no_window');
}

function kindLabel(kind: NoticeKind): string {
  return t(`notice.kind.${kind}`);
}

function audienceLabel(audience: NoticeAudience): string {
  return t(`notices.audience.${audience}`);
}

async function load() {
  loading.value = true;
  try {
    notices.value = await listNotices();
  } catch {
    message.error(t('notices.failed'));
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  form.value = emptyForm();
  modalOpen.value = true;
}

function openEdit(item: GlobalNotice) {
  editingId.value = item.id;
  form.value = {
    title: item.title,
    body: item.body,
    kind: item.kind,
    audience: item.audience,
    version: item.version || '',
    startsAt: item.startsAt || null,
    endsAt: item.endsAt || null,
    enabled: item.enabled,
    pinned: item.pinned,
  };
  modalOpen.value = true;
}

async function save() {
  if (!form.value.title.trim() || !form.value.body.trim()) {
    message.warning(t('notices.required'));
    return;
  }
  saving.value = true;
  try {
    const payload: NoticePayload = {
      ...form.value,
      title: form.value.title.trim(),
      body: form.value.body.trim(),
      version: form.value.version.trim(),
    };
    if (editingId.value) {
      await updateNotice(editingId.value, payload);
    } else {
      await createNotice(payload);
    }
    message.success(t('notices.saved'));
    modalOpen.value = false;
    await load();
  } catch (error: any) {
    message.error(error?.response?.data?.detail || t('notices.failed'));
  } finally {
    saving.value = false;
  }
}

async function remove(item: GlobalNotice) {
  try {
    await deleteNotice(item.id);
    message.success(t('notices.deleted'));
    await load();
  } catch {
    message.error(t('notices.failed'));
  }
}

async function openRecipients(item: GlobalNotice) {
  recipientsTitle.value = item.title;
  recipients.value = null;
  recipientsOpen.value = true;
  recipientsLoading.value = true;
  try {
    recipients.value = await getNoticeRecipients(item.id);
  } catch {
    message.error(t('notices.failed'));
    recipientsOpen.value = false;
  } finally {
    recipientsLoading.value = false;
  }
}

function formatTime(value?: string | null): string {
  return value ? new Date(value).toLocaleString() : '';
}

onMounted(() => { void load(); });
</script>

<template>
  <div class="notices-page">
    <div class="notices-toolbar">
      <span class="notices-subtitle">{{ t('notices.subtitle') }}</span>
      <n-button type="primary" size="small" @click="openCreate">{{ t('notices.create') }}</n-button>
    </div>

    <div class="notices-table">
      <div class="notices-table-head">
        <span>{{ t('notices.kind_field') }}</span>
        <span>{{ t('notices.title_field') }}</span>
        <span>{{ t('notices.audience_field') }}</span>
        <span>{{ t('notices.status_label') }}</span>
        <span>{{ t('notices.window_label') }}</span>
        <span>{{ t('notices.col_read') }}</span>
        <span class="col-actions">{{ t('notices.actions') }}</span>
      </div>

      <div v-if="loading" class="notices-empty">{{ t('notices.empty') }}</div>
      <div v-else-if="!notices.length" class="notices-empty">{{ t('notices.empty') }}</div>

      <div v-for="item in notices" :key="item.id" class="notices-table-row">
        <span class="cell-kind">{{ kindLabel(item.kind) }}</span>
        <div class="cell-content">
          <div class="cell-title">
            <strong>{{ item.title }}</strong>
            <span v-if="item.version" class="cell-version">{{ item.version }}</span>
            <span v-if="item.pinned" class="cell-pinned">{{ t('notices.pinned') }}</span>
          </div>
          <p class="cell-body">{{ item.body }}</p>
        </div>
        <span class="cell-muted">{{ audienceLabel(item.audience) }}</span>
        <span class="cell-status" :class="`cell-status--${statusOf(item)}`">{{ t(`notices.status_${statusOf(item)}`) }}</span>
        <span class="cell-muted cell-window">{{ windowText(item) }}</span>
        <span v-if="item.stats" class="cell-muted">
          {{ t('notices.read_summary', { ack: item.stats.ackCount, seen: item.stats.seenCount, total: item.stats.totalUsers }) }}
        </span>
        <span v-else class="cell-muted">-</span>
        <div class="cell-actions">
          <n-button text type="primary" size="small" @click="openRecipients(item)">{{ t('notices.detail') }}</n-button>
          <n-button text type="primary" size="small" @click="openEdit(item)">{{ t('notices.edit') }}</n-button>
          <n-button text type="error" size="small" @click="remove(item)">{{ t('notices.delete') }}</n-button>
        </div>
      </div>
    </div>

    <n-modal v-model:show="modalOpen" preset="card" :title="editingId ? t('notices.edit') : t('notices.create')" style="width: 600px">
      <div class="notice-form">
        <div class="notice-form-group">
          <label>{{ t('notices.title_field') }}</label>
          <n-input v-model:value="form.title" maxlength="120" />
        </div>
        <div class="notice-form-group">
          <label>{{ t('notices.body_field') }}</label>
          <n-input v-model:value="form.body" type="textarea" :autosize="{ minRows: 3, maxRows: 8 }" maxlength="2000" />
        </div>
        <div class="notice-form-grid">
          <div class="notice-form-group">
            <label>{{ t('notices.kind_field') }}</label>
            <n-select v-model:value="form.kind" :options="kindOptions.map(o => ({ label: kindLabel(o.value), value: o.value }))" />
          </div>
          <div class="notice-form-group">
            <label>{{ t('notices.audience_field') }}</label>
            <n-select v-model:value="form.audience" :options="audienceOptions.map(o => ({ label: audienceLabel(o.value), value: o.value }))" />
          </div>
        </div>
        <div class="notice-form-group">
          <label>{{ t('notices.version_field') }}</label>
          <n-input v-model:value="form.version" maxlength="40" />
        </div>
        <div class="notice-form-grid">
          <div class="notice-form-group">
            <label>{{ t('notices.starts_at') }}</label>
            <n-date-picker v-model:value="startsAtTs" type="datetime" clearable style="width: 100%" />
          </div>
          <div class="notice-form-group">
            <label>{{ t('notices.ends_at') }}</label>
            <n-date-picker v-model:value="endsAtTs" type="datetime" clearable style="width: 100%" />
          </div>
        </div>
        <n-space :size="24">
          <n-checkbox v-model:checked="form.enabled">{{ t('notices.enabled') }}</n-checkbox>
          <n-checkbox v-model:checked="form.pinned">{{ t('notices.pinned') }}</n-checkbox>
        </n-space>
      </div>
      <template #footer>
        <n-space justify="end">
          <n-button size="small" @click="modalOpen = false">{{ t('notices.cancel') }}</n-button>
          <n-button type="primary" size="small" :loading="saving" @click="save">{{ t('notices.save') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal v-model:show="recipientsOpen" preset="card" :title="`${t('notices.col_read')} · ${recipientsTitle}`" style="width: 620px">
      <div v-if="recipientsLoading" class="recipients-loading">...</div>
      <div v-else-if="recipients" class="recipients-panel">
        <p class="recipients-summary">
          {{ t('notices.recipients_summary', {
            total: recipients.stats.totalUsers,
            ack: recipients.stats.ackCount,
            seen: recipients.stats.seenCount,
            unseen: recipients.stats.unseenCount,
          }) }}
        </p>
        <section class="recipients-section">
          <h4>{{ t('notices.recipients_ack', { count: recipients.acknowledged.length }) }}</h4>
          <ul v-if="recipients.acknowledged.length" class="recipients-list">
            <li v-for="person in recipients.acknowledged" :key="person.userId">
              <span>{{ person.name || person.username }}</span>
              <span class="recipients-username">{{ person.username }}</span>
              <span class="recipients-time">{{ formatTime(person.acknowledgedAt) }}</span>
            </li>
          </ul>
          <p v-else class="recipients-empty">{{ t('notices.recipients_empty') }}</p>
        </section>
        <section class="recipients-section">
          <h4>{{ t('notices.recipients_seen', { count: recipients.seen.length }) }}</h4>
          <ul v-if="recipients.seen.length" class="recipients-list">
            <li v-for="person in recipients.seen" :key="person.userId">
              <span>{{ person.name || person.username }}</span>
              <span class="recipients-username">{{ person.username }}</span>
              <span class="recipients-time">{{ formatTime(person.seenAt) }}</span>
            </li>
          </ul>
          <p v-else class="recipients-empty">{{ t('notices.recipients_empty') }}</p>
        </section>
        <section class="recipients-section">
          <h4>{{ t('notices.recipients_unseen', { count: recipients.unseen.length }) }}</h4>
          <ul v-if="recipients.unseen.length" class="recipients-list">
            <li v-for="person in recipients.unseen" :key="person.userId">
              <span>{{ person.name || person.username }}</span>
              <span class="recipients-username">{{ person.username }}</span>
            </li>
          </ul>
          <p v-else class="recipients-empty">{{ t('notices.recipients_empty') }}</p>
        </section>
      </div>
    </n-modal>
  </div>
</template>

<style scoped>
.notices-page {
  padding: 20px 24px;
}

.notices-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.notices-subtitle {
  color: #6b7280;
  font-size: 13px;
}

.notices-table {
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  background: #fff;
  overflow: hidden;
}

.notices-table-head,
.notices-table-row {
  display: grid;
  grid-template-columns: 84px minmax(200px, 1fr) 100px 70px 170px 170px 150px;
  gap: 12px;
  align-items: start;
  padding: 10px 16px;
}

.notices-table-head {
  border-bottom: 1px solid #e5e7eb;
  background: #f9fafb;
  color: #6b7280;
  font-size: 12px;
  font-weight: 600;
}

.notices-table-row {
  border-bottom: 1px solid #f1f5f9;
  font-size: 13px;
}

.notices-table-row:last-child {
  border-bottom: 0;
}

.notices-table-row:hover {
  background: #f9fafb;
}

.cell-kind {
  display: inline-block;
  width: fit-content;
  padding: 1px 6px;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  color: #374151;
  font-size: 12px;
}

.cell-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.cell-title strong {
  font-weight: 600;
}

.cell-version,
.cell-pinned {
  color: #6b7280;
  font-size: 11px;
}

.cell-body {
  margin: 4px 0 0;
  color: #6b7280;
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}

.cell-muted {
  color: #6b7280;
  font-size: 12px;
  line-height: 1.5;
}

.cell-status {
  font-size: 12px;
  line-height: 1.6;
}

.cell-status--active {
  color: #15803d;
}

.cell-status--scheduled {
  color: #1d4ed8;
}

.cell-status--expired,
.cell-status--disabled {
  color: #6b7280;
}

.cell-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

.col-actions {
  text-align: right;
}

.notices-empty {
  padding: 40px 16px;
  text-align: center;
  color: #6b7280;
  font-size: 13px;
}

.notice-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.notice-form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.notice-form-group label {
  color: #374151;
  font-size: 13px;
  font-weight: 600;
}

.notice-form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

html.dark .notices-subtitle,
html.dark .cell-muted,
html.dark .cell-body,
html.dark .notice-form-group label {
  color: #9ca3af;
}

html.dark .notices-table {
  border-color: #334155;
  background: #1c2230;
}

html.dark .notices-table-head {
  border-color: #334155;
  background: #151b2b;
}

html.dark .notices-table-row {
  border-color: #2b3445;
}

html.dark .notices-table-row:hover {
  background: #222a3a;
}

html.dark .cell-kind {
  border-color: #475569;
  color: #cbd5e1;
}

html.dark .cell-status--active {
  color: #4ade80;
}

html.dark .cell-status--scheduled {
  color: #60a5fa;
}

.recipients-loading {
  padding: 24px 0;
  text-align: center;
  color: #6b7280;
}

.recipients-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  font-size: 13px;
}

.recipients-summary {
  margin: 0;
  padding: 8px 10px;
  border-radius: 6px;
  background: #f5f7fb;
  color: #374151;
}

html.dark .recipients-summary {
  background: #151b2b;
  color: #cbd5e1;
}

.recipients-section h4 {
  margin: 0 0 6px;
  color: #374151;
  font-size: 13px;
  font-weight: 600;
}

html.dark .recipients-section h4 {
  color: #cbd5e1;
}

.recipients-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  max-height: 180px;
  overflow-y: auto;
}

html.dark .recipients-list {
  border-color: #334155;
}

.recipients-list li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  border-bottom: 1px solid #f1f5f9;
}

.recipients-list li:last-child {
  border-bottom: 0;
}

html.dark .recipients-list li {
  border-color: #2b3445;
}

.recipients-username {
  color: #6b7280;
  font-size: 12px;
}

.recipients-time {
  margin-left: auto;
  color: #6b7280;
  font-size: 12px;
}

.recipients-empty {
  margin: 0;
  color: #6b7280;
  font-size: 12px;
}
</style>
