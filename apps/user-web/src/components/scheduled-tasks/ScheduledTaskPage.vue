<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NButton,
  NCard,
  NDropdown,
  NIcon,
  NInput,
  NSpace,
  NSpin,
  NSwitch,
  useDialog,
  useMessage,
} from 'naive-ui'
import { ArrowBackOutline } from '@vicons/ionicons5'
import type { SessionSummary } from '../../api/sessions'
import {
  createScheduledJob,
  deleteScheduledJob,
  listScheduledJobs,
  runScheduledJobNow,
  updateScheduledJob,
  type ScheduledJob,
  type ScheduledJobDraft,
} from '../../api/scheduledTasks'
import ScheduledTaskEditor from './ScheduledTaskEditor.vue'
import { getLocale, t } from '../../composables/i18n'
import { formatScheduledInstant, formatScheduledWallTime } from './scheduledTaskTime'
import { scheduledTaskError } from './scheduledTaskErrors'

const props = defineProps<{
  token: string
  sessions: SessionSummary[]
  currentSessionId?: string | null
  timezone: string
  initialPrompt?: string
  createRequestKey?: number
}>()

const emit = defineEmits<{
  (e: 'back'): void
  (e: 'open-session', id: string): void
}>()

const message = useMessage()
const dialog = useDialog()
const jobs = ref<ScheduledJob[]>([])
const loading = ref(false)
const saving = ref(false)
const editorOpen = ref(false)
const editingJob = ref<ScheduledJob | null>(null)
const editorInitialPrompt = ref('')
const editorInitialSessionId = ref<string | null>(null)
let refreshTimer: ReturnType<typeof setInterval> | null = null

const filterKeyword = ref('')

const sessionTitleById = computed(
  () => new Map(props.sessions.map((item) => [item.id, item.title || t('legacy.new_chat')])),
)

const filteredJobs = computed(() => {
  const kw = filterKeyword.value.trim().toLowerCase()
  if (!kw) return jobs.value
  return jobs.value.filter(
    (job) =>
      job.name.toLowerCase().includes(kw) || job.prompt.toLowerCase().includes(kw),
  )
})

async function load(silent = false) {
  if (!props.token) return
  if (!silent) loading.value = true
  try {
    jobs.value = await listScheduledJobs(props.token)
  } catch (error: any) {
    message.error(scheduledTaskError(error, 'legacy.failed_to_load_scheduled_tasks'))
  } finally {
    if (!silent) loading.value = false
  }
}

function createNew(
  prompt = '',
  sessionId: string | null = props.currentSessionId || null,
) {
  editingJob.value = null
  editorInitialPrompt.value = prompt
  editorInitialSessionId.value = sessionId
  editorOpen.value = true
}

function edit(job: ScheduledJob) {
  editingJob.value = job
  editorOpen.value = true
}

async function save(draft: ScheduledJobDraft) {
  saving.value = true
  try {
    if (editingJob.value) await updateScheduledJob(props.token, editingJob.value.id, draft)
    else await createScheduledJob(props.token, draft)
    editorOpen.value = false
    message.success(editingJob.value ? t('legacy.scheduled_task_updated') : t('legacy.scheduled_task_created'))
    await load()
  } catch (error: any) {
    message.error(scheduledTaskError(error, 'legacy.failed_to_save'))
  } finally {
    saving.value = false
  }
}

async function toggle(job: ScheduledJob, enabled: boolean) {
  try {
    await updateScheduledJob(props.token, job.id, { enabled })
    await load()
  } catch (error: any) {
    message.error(scheduledTaskError(error, 'legacy.failed_to_update'))
  }
}

async function runNow(job: ScheduledJob) {
  try {
    await runScheduledJobNow(props.token, job.id)
    message.success(t('legacy.execution_started'))
    await load()
  } catch (error: any) {
    message.error(scheduledTaskError(error, 'legacy.failed_to_start'))
  }
}

async function remove(job: ScheduledJob) {
  try {
    await deleteScheduledJob(props.token, job.id)
    await load()
    message.success(t('legacy.scheduled_task_deleted'))
  } catch (error: any) {
    message.error(scheduledTaskError(error, 'legacy.failed_to_delete'))
  }
}

function scheduleText(job: ScheduledJob) {
  const locale = getLocale() === 'zh' ? 'zh-CN' : 'en-US'
  const time = formatScheduledWallTime(job.run_at, locale)
  if (job.schedule_kind === 'once') return t('legacy.once', { time: formatScheduledWallTime(job.run_at, locale, true) })
  if (job.schedule_kind === 'daily') return t('legacy.daily_at', { time })
  const labels = ['legacy.mon', 'legacy.tue', 'legacy.wed', 'legacy.thu', 'legacy.fri', 'legacy.sat', 'legacy.sun']
  const separator = getLocale() === 'zh' ? '、' : ', '
  return t('legacy.weekly_on_at', { days: job.weekdays.map((day) => t(labels[day])).join(separator), time })
}

function taskMenu(job: ScheduledJob) {
  const items: Array<{ label: string; key: string; props?: Record<string, string> }> = [
    { label: t('legacy.run_now'), key: 'run' },
    { label: t('legacy.edit_task'), key: 'edit' },
  ]
  if (job.session_mode === 'fixed' && job.session_id) {
    items.push({ label: t('resource.open_session'), key: 'session' })
  }
  items.push({ label: t('legacy.delete_task'), key: 'delete', props: { style: 'color: #dc2626' } })
  return items
}

function onTaskMenu(key: string, job: ScheduledJob) {
  if (key === 'run') void runNow(job)
  else if (key === 'edit') edit(job)
  else if (key === 'session' && job.session_id) emit('open-session', job.session_id)
  else if (key === 'delete') {
    dialog.warning({
      title: t('legacy.delete_task'),
      content: t('legacy.delete_this_scheduled_task'),
      positiveText: t('legacy.delete_task'),
      negativeText: t('ui.cancel'),
      onPositiveClick: () => remove(job),
    })
  }
}

function statusText(job: ScheduledJob) {
  if (!job.enabled) return t('legacy.disabled')
  if (job.last_run_status === 'running') return t('legacy.running')
  if (job.last_run_status === 'failed') return t('legacy.last_run_failed')
  if (job.next_run_at) return t('legacy.next', { time: formatScheduledInstant(job.next_run_at, job.timezone, getLocale() === 'zh' ? 'zh-CN' : 'en-US', true) })
  return t('legacy.awaiting_schedule')
}

onMounted(() => {
  void load()
  refreshTimer = setInterval(() => {
    if (document.visibilityState !== 'hidden') void load(true)
  }, 5000)
  if (props.createRequestKey && props.initialPrompt)
    createNew(props.initialPrompt, props.currentSessionId || null)
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
})

watch(
  () => props.createRequestKey,
  (next, previous) => {
    if (next !== previous && next)
      createNew(props.initialPrompt || '', props.currentSessionId || null)
  },
)
</script>

<template>
  <div class="page-stack tasks-page resource-page">
    <header class="resource-header">
      <div>
        <h1 class="resource-title">{{ t('resource.tasks.title') }}</h1>
        <p class="resource-subtitle">{{ t('resource.tasks.subtitle') }}</p>
      </div>
      <div class="resource-header-actions">
        <n-button type="primary" @click="createNew()">
          <template #icon>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M5 12h14" />
              <path d="M12 5v14" />
            </svg>
          </template>
          {{ t('legacy.create_scheduled_task') }}
        </n-button>
      </div>
    </header>

    <n-card class="list-card shell-card" :bordered="false" size="large">
      <div class="list-filter-row">
        <div class="filter-toolbar">
          <n-space align="center" :size="10" class="filter-left">
            <n-input
              v-model:value="filterKeyword"
              clearable
              :placeholder="t('legacy.search_task_name_or_prompt')"
              class="keyword-input"
            />
          </n-space>
          <n-space :size="10" class="filter-right">
            <n-button quaternary circle :title="t('legacy.refresh')" :aria-label="t('legacy.refresh')" @click="load()">
              <template #icon>
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                  <path d="M3 3v5h5" />
                  <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16" />
                  <path d="M16 16h5v5" />
                </svg>
              </template>
            </n-button>
          </n-space>
        </div>
      </div>

      <!-- List content -->
      <div class="list-body">
        <n-spin :show="loading">
          <div v-if="filteredJobs.length" class="resource-list">
            <article
              v-for="job in filteredJobs"
              :key="job.id"
              class="resource-row"
              :class="{ 'is-disabled': !job.enabled }"
              role="button"
              tabindex="0"
              @click="edit(job)"
              @keydown.enter.prevent="edit(job)"
            >
              <div class="resource-row-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
              </div>

              <div class="resource-row-main">
                <div class="resource-row-title">
                  <span class="truncate">{{ job.name }}</span>
                  <span v-if="job.last_run_status === 'running'" class="resource-row-kind is-running">
                    {{ t('legacy.running') }}
                  </span>
                  <span v-else-if="job.last_run_status === 'failed'" class="resource-row-kind is-error">
                    {{ t('legacy.last_run_failed') }}
                  </span>
                </div>
                <div class="resource-row-desc" :title="job.prompt">{{ job.prompt }}</div>
              </div>

              <div class="resource-row-meta resource-row-meta--task">
                <span class="resource-row-schedule">{{ scheduleText(job) }}</span>
                <span class="resource-row-time">{{ statusText(job) }}</span>
              </div>

              <div class="resource-row-actions" @click.stop>
                <n-switch
                  size="small"
                  :value="job.enabled"
                  @update:value="(value) => toggle(job, value)"
                />
                <n-button
                  size="small"
                  quaternary
                  circle
                  class="resource-more-btn"
                  :title="t('legacy.run_now')"
                  :aria-label="t('legacy.run_now')"
                  @click="runNow(job)"
                >
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" width="15" height="15" aria-hidden="true">
                    <polygon points="7 4 20 12 7 20 7 4" />
                  </svg>
                </n-button>
                <n-dropdown trigger="click" placement="bottom-end" :options="taskMenu(job)" @select="(key: string) => onTaskMenu(key, job)">
                  <n-button size="small" quaternary circle class="resource-more-btn" :title="t('resource.more')" :aria-label="t('resource.more')">
                    <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true" width="16" height="16"><circle cx="3.5" cy="8" r="1.25" /><circle cx="8" cy="8" r="1.25" /><circle cx="12.5" cy="8" r="1.25" /></svg>
                  </n-button>
                </n-dropdown>
              </div>
            </article>
          </div>

          <div v-else class="empty-shell">
            <div class="empty-icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="12" cy="12" r="9" />
                <path d="M12 7v5l3 2" />
              </svg>
            </div>
            <div class="empty-title">{{ t('legacy.no_scheduled_tasks_yet') }}</div>
            <div class="empty-desc">{{ t('legacy.create_a_scheduled_task_so_ai_can_start_a') }}</div>
          </div>
        </n-spin>
      </div>
    </n-card>

    <ScheduledTaskEditor
      :open="editorOpen"
      :saving="saving"
      :job="editingJob"
      :sessions="sessions"
      :initial-prompt="editingJob ? '' : editorInitialPrompt"
      :initial-session-id="editingJob ? null : editorInitialSessionId"
      :timezone="timezone"
      @close="editorOpen = false"
      @save="save"
    />
  </div>
</template>

<style scoped>
.tasks-page {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
  background: #f6f8fc;
  padding: 12px;
}

.shell-card {
  border-radius: 14px;
  border: 1px solid #e6ebf5;
  background: #fff;
  box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
}

.list-card {
  width: 100%;
  margin: 0;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.list-card :deep(.n-card__content) {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.filter-toolbar {
  align-items: center;
  display: flex;
  justify-content: space-between;
  gap: 14px;
}

.filter-left {
  flex-wrap: wrap;
}

.keyword-input {
  width: 360px;
}

.filter-right {
  flex-wrap: wrap;
}

.list-filter-row {
  padding: 0 44px 12px;
  margin: 0 -44px 12px;
  border-bottom: 1px solid #edf1f7;
}

.list-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
</style>
