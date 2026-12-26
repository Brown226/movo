<template>
  <div class="us-page">
    <header class="us-header">
      <div class="us-heading">
        <h1>{{ t('userSpace.title') }}</h1>
        <p v-if="overview" class="us-summary">
          {{ t('userSpace.quota_used', { used: formatBytes(overview.usedBytes), limit: formatBytes(overview.limitBytes) }) }}
          <span v-if="overview.overQuota" class="us-summary-over">· {{ t('userSpace.over_quota_title') }}</span>
          <span v-else>· {{ t('userSpace.remaining', { size: formatBytes(overview.remainingBytes) }) }}</span>
        </p>
      </div>
      <n-button secondary circle :loading="busy" :title="t('userSpace.refresh')" :aria-label="t('userSpace.refresh')" @click="refreshAll">
        <template #icon>
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>
        </template>
      </n-button>
    </header>

    <n-spin :show="loadingOverview && !overview">
      <section v-if="overview" class="us-quota-card" :class="{ 'is-over': overview.overQuota }">
        <n-alert v-if="overview.overQuota" type="error" :title="t('userSpace.over_quota_title')" :show-icon="false" class="us-alert">
          {{ t('userSpace.over_quota_desc') }}
        </n-alert>
        <n-alert v-else-if="nearQuota" type="warning" :title="t('userSpace.near_quota_title')" :show-icon="false" class="us-alert">
          {{ t('userSpace.near_quota_desc') }}
        </n-alert>
        <div class="us-quota-top">
          <strong>{{ t('userSpace.quota_used', { used: formatBytes(overview.usedBytes), limit: formatBytes(overview.limitBytes) }) }}</strong>
          <span :class="{ 'is-danger': overview.overQuota, 'is-warn': nearQuota }">{{ t('userSpace.quota_percent', { percent: percent(overview.percentUsed) }) }}</span>
        </div>
        <div class="us-quota-bar" :class="{ 'is-over': overview.overQuota, 'is-warn': nearQuota }">
          <i :style="{ width: `${Math.min(100, Math.max(0, overview.percentUsed * 100))}%` }"></i>
        </div>
        <div class="us-cat-grid">
          <button
            v-for="cat in overview.categories"
            :key="cat.key"
            type="button"
            class="us-cat-card"
            :class="{ 'is-active': activeTab === cat.key, 'is-over-target': cat.overTarget }"
            @click="activeTab = cat.key"
          >
            <div class="us-cat-head">
              <span class="us-cat-dot" :style="{ background: CATEGORY_META[cat.key].color }"></span>
              <span class="us-cat-name">{{ t(CATEGORY_META[cat.key].labelKey) }}</span>
              <strong class="us-cat-size">{{ formatBytes(cat.bytes) }}</strong>
            </div>
            <div class="us-cat-bar">
              <i :style="{ width: `${Math.min(100, cat.percentOfLimit * 100)}%`, background: CATEGORY_META[cat.key].color }"></i>
              <em :style="{ left: `${Math.min(100, cat.targetRatio * 100)}%` }" :title="t('userSpace.target_hint', { target: Math.round(cat.targetRatio * 100) })"></em>
            </div>
            <div class="us-cat-meta">
              <span>{{ t('userSpace.percent_of_limit', { percent: percent(cat.percentOfLimit) }) }} · {{ t('userSpace.target_hint', { target: Math.round(cat.targetRatio * 100) }) }}</span>
              <span>{{ t('userSpace.items_count', { count: cat.count }) }}</span>
            </div>
            <span v-if="cat.overTarget" class="us-cat-warn">{{ t('userSpace.over_target') }}</span>
          </button>
        </div>
      </section>
    </n-spin>

    <nav class="us-tabs" role="tablist" :aria-label="t('userSpace.title')">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        role="tab"
        class="us-tab"
        :class="{ 'is-active': activeTab === tab.key }"
        :aria-selected="activeTab === tab.key"
        @click="activeTab = tab.key"
      >
        <span class="us-tab-dot" :style="{ background: CATEGORY_META[tab.key].color }"></span>
        <span>{{ t(CATEGORY_META[tab.key].labelKey) }}</span>
        <span class="us-tab-count">{{ formatBytes(tab.bytes) }}</span>
      </button>
    </nav>

    <section class="us-content" :class="{ 'is-artifacts': activeTab === 'artifacts' }">
      <MyKnowledgePage
        v-if="activeTab === 'artifacts'"
        artifacts-only
        embedded
        hide-title
        :shared-unread-count="sharedUnreadCount"
        :unread-count="unreadCount"
        @viewed="emit('viewed')"
      />

      <div v-else-if="activeTab === 'uploads'" class="us-pane">
        <div class="us-pane-head">
          <div class="us-pane-title">
            <strong>{{ t('userSpace.category.uploads') }}</strong>
            <span>{{ t('userSpace.items_count', { count: uploads.length }) }}</span>
          </div>
          <div class="us-pane-actions">
            <n-button v-if="uploadSelected.length" type="error" secondary size="small" :loading="uploadsDeleting" @click="removeUploads(uploadSelected)">
              {{ t('userSpace.delete_selected', { count: uploadSelected.length }) }}
            </n-button>
          </div>
        </div>
        <n-spin :show="uploadsLoading" class="us-scroll">
          <template v-if="uploadGroups.length">
            <div v-for="group in uploadGroups" :key="group.key" class="us-group">
              <div class="us-group-head">
                <label class="us-check">
                  <input type="checkbox" :checked="groupAllSelected(group.items)" @change="toggleUploadGroup(group.items)" />
                  <span class="us-group-title">{{ group.title }}</span>
                </label>
                <span class="us-group-meta">{{ formatBytes(group.totalBytes) }} · {{ t('userSpace.items_count', { count: group.items.length }) }}</span>
              </div>
              <div v-for="item in group.items" :key="item.objectPath" class="us-row">
                <input class="us-row-check" type="checkbox" :checked="uploadSelected.includes(item.objectPath)" @change="toggleUpload(item.objectPath)" />
                <img class="us-file-icon" :src="iconFor(item.name)" alt="" />
                <div class="us-row-main">
                  <strong :title="item.name">{{ item.name }}</strong>
                  <span>{{ t('userSpace.uploaded_at') }} {{ formatTime(item.createdAt) }}</span>
                </div>
                <span class="us-row-size">{{ formatBytes(item.size) }}</span>
                <div class="us-row-actions">
                  <n-button v-if="item.url" text size="small" tag="a" :href="item.url" target="_blank" rel="noopener">{{ t('userSpace.open') }}</n-button>
                  <n-button text size="small" type="error" @click="removeUploads([item.objectPath])">{{ t('userSpace.delete') }}</n-button>
                </div>
              </div>
            </div>
          </template>
          <n-empty v-else-if="!uploadsLoading" :description="t('userSpace.empty_uploads')" class="us-empty" />
        </n-spin>
      </div>

      <div v-else-if="activeTab === 'knowledge'" class="us-pane">
        <div class="us-pane-head">
          <div class="us-pane-title">
            <strong>{{ t('userSpace.category.knowledge') }}</strong>
            <span>{{ t('userSpace.items_count', { count: knowledgeTotal }) }}</span>
          </div>
          <div class="us-pane-actions">
            <n-button type="primary" size="small" @click="knowledgeUploadOpen = true">{{ t('userSpace.upload_to_knowledge') }}</n-button>
          </div>
        </div>
        <p class="us-hint">{{ t('userSpace.knowledge_hint') }}</p>
        <n-spin :show="knowledgeLoading" class="us-scroll">
          <template v-if="knowledgeItems.length">
            <div v-for="item in knowledgeItems" :key="item.id" class="us-row us-row--clickable" @click="openKnowledge(item)">
              <img class="us-file-icon" :src="iconFor(item.name)" alt="" />
              <div class="us-row-main">
                <strong :title="item.name">{{ item.name }}</strong>
                <span>{{ t('userSpace.uploaded_at') }} {{ formatTime(item.updatedAt) }}</span>
              </div>
              <KnowledgeLearningStatus :status="item.status" :retryable="false" />
              <span class="us-row-size">{{ formatBytes(item.fileSize || 0) }}</span>
              <div class="us-row-actions" @click.stop>
                <n-button text size="small" type="error" @click="removeKnowledge(item)">{{ t('userSpace.delete') }}</n-button>
              </div>
            </div>
            <div v-if="knowledgePages > 1" class="us-pager">
              <n-button size="small" secondary :disabled="knowledgePage <= 1" @click="loadKnowledge(knowledgePage - 1)">{{ t('userSpace.page_prev') }}</n-button>
              <span>{{ t('userSpace.page_info', { page: knowledgePage, pages: knowledgePages }) }}</span>
              <n-button size="small" secondary :disabled="knowledgePage >= knowledgePages" @click="loadKnowledge(knowledgePage + 1)">{{ t('userSpace.page_next') }}</n-button>
            </div>
          </template>
          <n-empty v-else-if="!knowledgeLoading" :description="t('userSpace.empty_knowledge')" class="us-empty" />
        </n-spin>
      </div>

      <div v-else class="us-pane">
        <div class="us-pane-head">
          <div class="us-pane-title">
            <strong>{{ t('userSpace.category.execution') }}</strong>
            <span>{{ t('userSpace.items_count', { count: execution.totalFiles }) }}</span>
          </div>
          <div class="us-pane-actions">
            <n-button v-if="executionSelected.length" type="error" secondary size="small" :loading="executionDeleting" @click="removeExecutionPaths(executionSelected)">
              {{ t('userSpace.delete_selected', { count: executionSelected.length }) }}
            </n-button>
            <n-button size="small" secondary :disabled="!execution.items.length" @click="clearExecution('workspace', '', t('userSpace.clear_workspace'))">{{ t('userSpace.clear_workspace') }}</n-button>
            <n-button size="small" type="error" secondary :disabled="!execution.items.length" @click="clearExecution('all', '', t('userSpace.clear_all'))">{{ t('userSpace.clear_all') }}</n-button>
          </div>
        </div>
        <p class="us-hint">{{ t('userSpace.execution_hint') }}</p>
        <n-spin :show="executionLoading" class="us-scroll">
          <template v-if="executionGroups.length">
            <div v-for="group in executionGroups" :key="group.key" class="us-group">
              <div class="us-group-head">
                <label class="us-check">
                  <input v-if="group.key !== '__workspace__'" type="checkbox" :checked="groupAllExecutionSelected(group.items)" @change="toggleExecutionGroup(group.items)" />
                  <span class="us-group-title">{{ group.title }}</span>
                </label>
                <span class="us-group-meta">
                  {{ formatBytes(group.totalBytes) }} · {{ t('userSpace.items_count', { count: group.items.length }) }}
                  <n-button v-if="group.conversationId" text size="small" type="error" @click="clearExecution('conversation', group.conversationId, group.title)">{{ t('userSpace.clear_conversation') }}</n-button>
                </span>
              </div>
              <div v-for="item in group.items" :key="item.path" class="us-row">
                <input class="us-row-check" type="checkbox" :checked="executionSelected.includes(item.path)" @change="toggleExecution(item.path)" />
                <span class="us-kind" :class="`us-kind--${item.kind}`">{{ t(`userSpace.kind.${item.kind}`) }}</span>
                <div class="us-row-main">
                  <strong :title="item.path">{{ item.name }}</strong>
                  <span :title="item.path">{{ item.path }}</span>
                </div>
                <span class="us-row-size">{{ formatBytes(item.size) }}</span>
                <div class="us-row-actions">
                  <n-button text size="small" type="error" @click="removeExecutionPaths([item.path])">{{ t('userSpace.delete') }}</n-button>
                </div>
              </div>
            </div>
          </template>
          <n-empty v-else-if="!executionLoading" :description="t('userSpace.empty_execution')" class="us-empty" />
        </n-spin>
      </div>
    </section>

    <KnowledgeUploadDialog v-model:show="knowledgeUploadOpen" directory-id="" @uploaded="onKnowledgeUploaded" />
    <KnowledgeDetail v-model:show="knowledgeDetailOpen" :item="selectedKnowledge" @changed="onKnowledgeChanged" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { NAlert, NButton, NEmpty, NSpin, useDialog, useMessage } from 'naive-ui'
import { t } from '../composables/i18n'
import { formatBytes } from '../utils/formatBytes'
import { resolveArtifactIcon } from '../registries'
import MyKnowledgePage from './MyKnowledgePage.vue'
import KnowledgeUploadDialog from './knowledge/KnowledgeUploadDialog.vue'
import KnowledgeDetail from './knowledge/KnowledgeDetail.vue'
import KnowledgeLearningStatus from './knowledge/KnowledgeLearningStatus.vue'
import { deletePersonalKnowledge, type PersonalKnowledge } from '../api/personalKnowledge'
import {
  clearUserSpaceExecution,
  deleteUserSpaceExecutionPaths,
  deleteUserSpaceUploads,
  fetchUserSpaceExecution,
  fetchUserSpaceKnowledge,
  fetchUserSpaceOverview,
  fetchUserSpaceUploads,
  type UserSpaceCategoryKey,
  type UserSpaceExecutionItem,
  type UserSpaceExecutionResult,
  type UserSpaceOverview,
  type UserSpaceUploadItem,
} from '../api/userSpace'

const props = defineProps<{ sharedUnreadCount: number; unreadCount: number }>()
const emit = defineEmits<{ viewed: [] }>()

const CATEGORY_META: Record<UserSpaceCategoryKey, { labelKey: string; color: string }> = {
  artifacts: { labelKey: 'userSpace.category.artifacts', color: '#2563eb' },
  uploads: { labelKey: 'userSpace.category.uploads', color: '#0ea5e9' },
  knowledge: { labelKey: 'userSpace.category.knowledge', color: '#8b5cf6' },
  execution: { labelKey: 'userSpace.category.execution', color: '#f59e0b' },
}
const TAB_ORDER: UserSpaceCategoryKey[] = ['artifacts', 'uploads', 'knowledge', 'execution']

const message = useMessage()
const dialog = useDialog()
const overview = ref<UserSpaceOverview | null>(null)
const loadingOverview = ref(true)
const activeTab = ref<UserSpaceCategoryKey>('artifacts')
const uploadsLoading = ref(false)
const uploads = ref<UserSpaceUploadItem[]>([])
const uploadSelected = ref<string[]>([])
const uploadsDeleting = ref(false)
const knowledgeLoading = ref(false)
const knowledgeItems = ref<PersonalKnowledge[]>([])
const knowledgeTotal = ref(0)
const knowledgePage = ref(1)
const knowledgePageSize = 50
const knowledgeUploadOpen = ref(false)
const knowledgeDetailOpen = ref(false)
const selectedKnowledge = ref<PersonalKnowledge | null>(null)
const executionLoading = ref(false)
const executionDeleting = ref(false)
const execution = ref<UserSpaceExecutionResult>({ items: [], totalBytes: 0, totalFiles: 0, truncated: false })
const executionSelected = ref<string[]>([])

const busy = computed(() => loadingOverview.value || uploadsLoading.value || knowledgeLoading.value || executionLoading.value)
const nearQuota = computed(() => Boolean(overview.value && !overview.value.overQuota && overview.value.percentUsed >= 0.8))
const tabs = computed(() => {
  const rows = overview.value?.categories || []
  return TAB_ORDER.map(key => ({ key, bytes: rows.find(row => row.key === key)?.bytes || 0 }))
})
const knowledgePages = computed(() => Math.max(1, Math.ceil(knowledgeTotal.value / knowledgePageSize)))

const uploadGroups = computed(() => {
  const groups = new Map<string, { key: string; title: string; items: UserSpaceUploadItem[]; totalBytes: number }>()
  for (const item of uploads.value) {
    const key = item.conversationId || '__unsent__'
    const title = item.conversationTitle || (item.conversationId ? t('userSpace.deleted_conversation') : t('userSpace.unsent_uploads'))
    if (!groups.has(key)) groups.set(key, { key, title, items: [], totalBytes: 0 })
    const group = groups.get(key)!
    group.items.push(item)
    group.totalBytes += Number(item.size || 0)
  }
  return [...groups.values()]
})

const executionGroups = computed(() => {
  const groups = new Map<string, { key: string; title: string; conversationId: string; items: UserSpaceExecutionItem[]; totalBytes: number }>()
  for (const item of execution.value.items) {
    const key = item.conversationId || '__workspace__'
    const title = item.conversationTitle || (item.conversationId ? t('userSpace.deleted_conversation') : t('userSpace.workspace_group'))
    if (!groups.has(key)) groups.set(key, { key, title, conversationId: item.conversationId, items: [], totalBytes: 0 })
    const group = groups.get(key)!
    group.items.push(item)
    group.totalBytes += Number(item.size || 0)
  }
  return [...groups.values()]
})

function percent(value: number): string {
  return (Math.max(0, value) * 100).toFixed(1).replace(/\.0$/, '')
}

function formatTime(value: string): string {
  return value ? new Date(value).toLocaleString() : '--'
}

function iconFor(name: string): string {
  const ext = (name.split('.').pop() || '').toLowerCase()
  return resolveArtifactIcon(ext)
}

function errorMessage(error: any, fallback: string): string {
  const detail = error?.response?.data?.detail
  if (detail === 'user_space_full') return t('userSpace.full_upload_hint')
  if (typeof detail === 'string' && detail) return detail
  return error?.message || fallback
}

async function loadOverview(showError = false): Promise<void> {
  try {
    overview.value = await fetchUserSpaceOverview()
  } catch (error: any) {
    if (showError) message.error(errorMessage(error, t('userSpace.load_failed')))
  } finally {
    loadingOverview.value = false
  }
}

async function loadUploads(): Promise<void> {
  uploadsLoading.value = true
  try {
    uploads.value = (await fetchUserSpaceUploads()).items
  } catch (error: any) {
    message.error(errorMessage(error, t('userSpace.load_failed')))
  } finally {
    uploadsLoading.value = false
  }
}

async function loadKnowledge(page = knowledgePage.value): Promise<void> {
  knowledgeLoading.value = true
  try {
    const data = await fetchUserSpaceKnowledge(page, knowledgePageSize)
    knowledgeItems.value = data.items
    knowledgeTotal.value = data.total
    knowledgePage.value = data.page
  } catch (error: any) {
    message.error(errorMessage(error, t('userSpace.load_failed')))
  } finally {
    knowledgeLoading.value = false
  }
}

async function loadExecution(): Promise<void> {
  executionLoading.value = true
  try {
    execution.value = await fetchUserSpaceExecution()
  } catch (error: any) {
    message.error(errorMessage(error, t('userSpace.load_failed')))
  } finally {
    executionLoading.value = false
  }
}

async function loadTab(tab: UserSpaceCategoryKey): Promise<void> {
  if (tab === 'uploads') await loadUploads()
  else if (tab === 'knowledge') await loadKnowledge(1)
  else if (tab === 'execution') await loadExecution()
}

async function refreshAll(): Promise<void> {
  await loadOverview(true)
  await loadTab(activeTab.value)
}

function toggleValue(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter(item => item !== value) : [...list, value]
}

function toggleUpload(path: string): void {
  uploadSelected.value = toggleValue(uploadSelected.value, path)
}

function groupAllSelected(items: UserSpaceUploadItem[]): boolean {
  return items.length > 0 && items.every(item => uploadSelected.value.includes(item.objectPath))
}

function toggleUploadGroup(items: UserSpaceUploadItem[]): void {
  const paths = items.map(item => item.objectPath)
  if (groupAllSelected(items)) uploadSelected.value = uploadSelected.value.filter(path => !paths.includes(path))
  else uploadSelected.value = [...new Set([...uploadSelected.value, ...paths])]
}

function removeUploads(objectPaths: string[]): void {
  const paths = [...new Set(objectPaths)].filter(Boolean)
  if (!paths.length) return
  dialog.warning({
    title: t('userSpace.delete_uploads_title'),
    content: t('userSpace.delete_uploads_confirm', { count: paths.length }),
    positiveText: t('userSpace.delete'),
    negativeText: t('userSpace.cancel'),
    onPositiveClick: async () => {
      uploadsDeleting.value = true
      try {
        const result = await deleteUserSpaceUploads(paths)
        message.success(t('userSpace.delete_uploads_done', { count: result.deleted }))
        uploadSelected.value = uploadSelected.value.filter(path => !paths.includes(path))
        await Promise.all([loadUploads(), loadOverview()])
      } catch (error: any) {
        message.error(errorMessage(error, t('userSpace.delete_failed')))
      } finally {
        uploadsDeleting.value = false
      }
    },
  })
}

function toggleExecution(path: string): void {
  executionSelected.value = toggleValue(executionSelected.value, path)
}

function groupAllExecutionSelected(items: UserSpaceExecutionItem[]): boolean {
  return items.length > 0 && items.every(item => executionSelected.value.includes(item.path))
}

function toggleExecutionGroup(items: UserSpaceExecutionItem[]): void {
  const paths = items.map(item => item.path)
  if (groupAllExecutionSelected(items)) executionSelected.value = executionSelected.value.filter(path => !paths.includes(path))
  else executionSelected.value = [...new Set([...executionSelected.value, ...paths])]
}

function removeExecutionPaths(paths: string[]): void {
  const targets = [...new Set(paths)].filter(Boolean)
  if (!targets.length) return
  dialog.warning({
    title: t('userSpace.delete_execution_title'),
    content: t('userSpace.delete_execution_confirm', { count: targets.length }),
    positiveText: t('userSpace.delete'),
    negativeText: t('userSpace.cancel'),
    onPositiveClick: async () => {
      executionDeleting.value = true
      try {
        await deleteUserSpaceExecutionPaths(targets)
        message.success(t('userSpace.delete_uploads_done', { count: targets.length }))
        executionSelected.value = executionSelected.value.filter(path => !targets.includes(path))
        await Promise.all([loadExecution(), loadOverview()])
      } catch (error: any) {
        message.error(errorMessage(error, t('userSpace.delete_failed')))
      } finally {
        executionDeleting.value = false
      }
    },
  })
}

function clearExecution(scope: 'all' | 'workspace' | 'conversation', conversationId: string, label: string): void {
  dialog.warning({
    title: `${t('userSpace.delete_execution_title')} · ${label}`,
    content: t('userSpace.clear_scope_confirm'),
    positiveText: t('userSpace.confirm'),
    negativeText: t('userSpace.cancel'),
    onPositiveClick: async () => {
      executionDeleting.value = true
      try {
        await clearUserSpaceExecution(scope, conversationId)
        executionSelected.value = []
        await Promise.all([loadExecution(), loadOverview()])
      } catch (error: any) {
        message.error(errorMessage(error, t('userSpace.delete_failed')))
      } finally {
        executionDeleting.value = false
      }
    },
  })
}

function openKnowledge(item: PersonalKnowledge): void {
  selectedKnowledge.value = item
  knowledgeDetailOpen.value = true
}

async function onKnowledgeChanged(): Promise<void> {
  await Promise.all([loadKnowledge(), loadOverview()])
}

function onKnowledgeUploaded(): void {
  knowledgePage.value = 1
  void Promise.all([loadKnowledge(1), loadOverview()])
}

function removeKnowledge(item: PersonalKnowledge): void {
  const recipients = item.share?.recipientCount || 0
  dialog.warning({
    title: t('knowledge.delete_title'),
    content: t(recipients ? 'knowledge.delete_shared_confirm' : 'knowledge.delete_confirm', { name: item.name, count: recipients }),
    positiveText: t('knowledge.delete'),
    negativeText: t('knowledge.cancel'),
    onPositiveClick: async () => {
      try {
        await deletePersonalKnowledge(item.id)
        await Promise.all([loadKnowledge(), loadOverview()])
      } catch (error: any) {
        message.error(errorMessage(error, t('userSpace.delete_failed')))
      }
    },
  })
}

watch(activeTab, tab => { void loadTab(tab) })
onMounted(() => { void loadOverview(true) })
</script>

<style scoped>
.us-page{display:flex;flex-direction:column;gap:12px;height:100%;min-height:0;box-sizing:border-box;padding:14px;overflow:hidden;background:#f6f8fc}
.us-header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex:0 0 auto}
.us-heading h1{margin:0;color:#1f2937;font-size:20px;font-weight:700}
.us-summary{margin:4px 0 0;color:#667085;font-size:13px}
.us-summary-over{color:#dc2626;font-weight:600}
.us-quota-card{flex:0 0 auto;padding:14px 16px;border:1px solid #e6ebf5;border-radius:14px;background:#fff;box-shadow:0 6px 20px rgba(16,38,84,.05)}
.us-quota-card.is-over{border-color:#fca5a5;background:#fff7f7}
.us-alert{margin-bottom:10px}
.us-quota-top{display:flex;align-items:center;justify-content:space-between;gap:12px;color:#344054;font-size:13px}
.us-quota-top .is-warn{color:#b45309;font-weight:600}
.us-quota-top .is-danger{color:#dc2626;font-weight:600}
.us-quota-bar{height:8px;margin:8px 0 12px;overflow:hidden;border-radius:999px;background:#eef2f7}
.us-quota-bar i{display:block;height:100%;border-radius:999px;background:#2563eb;transition:width .2s ease}
.us-quota-bar.is-warn i{background:#f59e0b}
.us-quota-bar.is-over i{background:#dc2626}
.us-cat-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.us-cat-card{display:flex;flex-direction:column;gap:6px;min-width:0;padding:10px 12px;text-align:left;border:1px solid #e8edf5;border-radius:10px;background:#fbfcfe;cursor:pointer;transition:border-color .15s ease,box-shadow .15s ease,background .15s ease}
.us-cat-card:hover{border-color:#bfd2ff;background:#f7faff}
.us-cat-card.is-active{border-color:#2563eb;background:#f2f6ff;box-shadow:0 0 0 1px rgba(37,99,235,.15)}
.us-cat-card.is-over-target{border-color:#f5c26b}
.us-cat-head{display:flex;align-items:center;gap:6px;min-width:0}
.us-cat-dot{width:8px;height:8px;flex:0 0 8px;border-radius:50%}
.us-cat-name{flex:1;min-width:0;overflow:hidden;color:#475467;font-size:12px;text-overflow:ellipsis;white-space:nowrap}
.us-cat-size{color:#1f2937;font-size:14px;white-space:nowrap}
.us-cat-bar{position:relative;height:5px;border-radius:999px;background:#e8eef6}
.us-cat-bar i{display:block;height:100%;border-radius:999px}
.us-cat-bar em{position:absolute;top:-2px;width:1px;height:9px;background:#64748b;opacity:.65}
.us-cat-meta{display:flex;justify-content:space-between;gap:6px;color:#7a8699;font-size:11px}
.us-cat-meta span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.us-cat-warn{color:#b45309;font-size:11px}
.us-tabs{display:flex;gap:6px;flex:0 0 auto;padding:4px;overflow-x:auto;border:1px solid #e6ebf5;border-radius:12px;background:#fff}
.us-tab{display:inline-flex;align-items:center;gap:6px;padding:8px 12px;flex:0 0 auto;border:0;border-radius:9px;background:transparent;color:#667085;font-size:13px;font-weight:500;cursor:pointer;white-space:nowrap}
.us-tab:hover{background:#f5f8ff;color:#2563eb}
.us-tab.is-active{background:#eef4ff;color:#1d4ed8;font-weight:600}
.us-tab-dot{width:7px;height:7px;border-radius:50%}
.us-tab-count{color:#8a94a5;font-size:11px;font-weight:500}
.us-content{display:flex;flex:1;min-height:0;flex-direction:column;overflow:hidden;border:1px solid #e6ebf5;border-radius:14px;background:#fff;box-shadow:0 6px 20px rgba(16,38,84,.05)}
.us-content.is-artifacts{border:0;border-radius:0;background:transparent;box-shadow:none}
.us-content.is-artifacts :deep(.knowledge-page){height:100%}
.us-pane{display:flex;flex:1;min-height:0;flex-direction:column;gap:10px;padding:14px}
.us-pane-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex:0 0 auto;flex-wrap:wrap}
.us-pane-title{display:flex;align-items:baseline;gap:8px;color:#1f2937}
.us-pane-title strong{font-size:15px}
.us-pane-title span{color:#7a8699;font-size:12px}
.us-pane-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.us-hint{margin:0;color:#7a8699;font-size:12px}
.us-scroll{display:flex;flex:1;min-height:0;flex-direction:column;overflow:auto}
.us-scroll :deep(.n-spin-content){min-height:100%}
.us-empty{margin:auto 0;padding:40px 0}
.us-group{border:1px solid #e9eef6;border-radius:10px;margin-bottom:12px;overflow:hidden;background:#fff}
.us-group-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 12px;background:#f7f9fc;color:#344054;font-size:12px}
.us-group-meta{display:inline-flex;align-items:center;gap:8px;color:#7a8699;white-space:nowrap}
.us-group-title{font-weight:600;color:#344054}
.us-check{display:inline-flex;align-items:center;gap:8px;min-width:0;cursor:pointer}
.us-row{display:flex;align-items:center;gap:10px;min-width:0;padding:9px 12px;border-top:1px solid #eef2f7;font-size:13px}
.us-row--clickable{cursor:pointer}
.us-row--clickable:hover{background:#f8faff}
.us-row-check{flex:0 0 auto;width:15px;height:15px}
.us-file-icon{width:24px;height:24px;flex:0 0 24px;object-fit:contain}
.us-kind{flex:0 0 auto;padding:2px 7px;border-radius:999px;font-size:11px;white-space:nowrap}
.us-kind--input{background:#e0f2fe;color:#0369a1}
.us-kind--output{background:#ede9fe;color:#6d28d9}
.us-kind--workspace{background:#fef3c7;color:#92400e}
.us-row-main{display:flex;flex:1;min-width:0;flex-direction:column;gap:2px}
.us-row-main strong{overflow:hidden;color:#1f2937;font-size:13px;font-weight:600;text-overflow:ellipsis;white-space:nowrap}
.us-row-main span{overflow:hidden;color:#7a8699;font-size:11px;text-overflow:ellipsis;white-space:nowrap}
.us-row-size{flex:0 0 auto;color:#475467;font-size:12px;white-space:nowrap}
.us-row-actions{display:flex;flex:0 0 auto;align-items:center;gap:4px;white-space:nowrap}
.us-pager{display:flex;align-items:center;justify-content:center;gap:12px;padding:12px 0;color:#7a8699;font-size:12px}
@media (max-width:900px){.us-page{padding:10px;gap:10px}.us-cat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.us-pane{padding:10px}.us-row{gap:8px}.us-row-size{display:none}}
@media (max-width:560px){.us-heading h1{font-size:18px}.us-cat-meta{flex-direction:column}.us-tabs{flex-wrap:nowrap}.us-row-actions{flex-direction:column;align-items:flex-end}}
</style>
