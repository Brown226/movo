<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { fetchChatModels, getReasoningPreference, type ChatModelOption } from '../../api/models'
import { t, useLocale } from '../../composables/i18n'
import { reasoningMessages } from '../../locales/reasoningMessages'
import { cached, remember, type Scope } from '../chat/reasoningMemory'
import {
  getDefaultModelId,
  notifyDefaultReasoningUpdated,
  sendKeyMode,
  setDefaultModelId,
  type SendKeyMode,
} from '../../composables/usePersonalPreferences'

const props = defineProps<{ mainId: string; userId: string | null }>()
const { locale } = useLocale()

const models = ref<ChatModelOption[]>([])
const loading = ref(false)
const loadError = ref('')
const selectedModelId = ref('')
const modelSavedTip = ref('')
let modelTipTimer: ReturnType<typeof setTimeout> | undefined

const reasoningLevel = ref('')
const reasoningLoading = ref(false)
const reasoningSaving = ref(false)
const reasoningTip = ref('')
let reasoningTipTimer: ReturnType<typeof setTimeout> | undefined
let reasoningRequest = 0

const configuredModel = computed(() => {
  const id = selectedModelId.value
  return id ? models.value.find(model => model.id === id) || null : null
})
const systemDefaultModel = computed(() => models.value.find(model => model.isDefault) || models.value[0] || null)
const effectiveModel = computed(() => configuredModel.value || systemDefaultModel.value)
const reasoningPolicy = computed(() => effectiveModel.value?.reasoning || null)

const reasoningOptions = computed(() => {
  const policy = reasoningPolicy.value
  if (!policy) return []
  const levels = policy.levels.filter(level => level !== '')
  return [
    { value: '', label: t('prefs.models.reasoning_default') },
    ...levels.map(level => ({
      value: level,
      label: policy.labels?.[level] || reasoningMessages[level]?.[locale.value] || level,
    })),
  ]
})

const sendKeyOptions = computed<Array<{ value: SendKeyMode; title: string; desc: string }>>(() => [
  { value: 'enter', title: t('prefs.models.send_enter'), desc: t('prefs.models.send_enter_desc') },
  { value: 'ctrl-enter', title: t('prefs.models.send_ctrl_enter'), desc: t('prefs.models.send_ctrl_enter_desc') },
])

function scopeFor(modelId: string): Scope {
  return [props.mainId || 'default', props.userId || '', null, modelId]
}

function clearModelTip(): void {
  if (modelTipTimer) clearTimeout(modelTipTimer)
  modelTipTimer = undefined
  modelSavedTip.value = ''
}

function clearReasoningTip(): void {
  if (reasoningTipTimer) clearTimeout(reasoningTipTimer)
  reasoningTipTimer = undefined
  reasoningTip.value = ''
}

async function loadModels(): Promise<void> {
  const requestMainId = props.mainId || 'default'
  loading.value = true
  loadError.value = ''
  try {
    const items = await fetchChatModels(requestMainId)
    if (requestMainId !== (props.mainId || 'default')) return
    models.value = items
    const persisted = getDefaultModelId(props.mainId, props.userId)
    if (persisted && items.some(item => item.id === persisted)) {
      selectedModelId.value = persisted
    } else {
      if (persisted) setDefaultModelId(props.mainId, props.userId, '')
      selectedModelId.value = ''
    }
    await loadReasoning()
  } catch (error: any) {
    models.value = []
    loadError.value = String(error?.message || t('prefs.models.load_failed'))
  } finally {
    loading.value = false
  }
}

async function loadReasoning(): Promise<void> {
  const modelId = effectiveModel.value?.id || ''
  const token = ++reasoningRequest
  clearReasoningTip()
  if (!modelId) {
    reasoningLevel.value = ''
    return
  }
  const allowed = reasoningPolicy.value?.levels || []
  const normalize = (value: string) => (value && allowed.includes(value) ? value : '')
  reasoningLevel.value = normalize(cached(scopeFor(modelId)))
  if (!reasoningPolicy.value) return
  reasoningLoading.value = true
  try {
    const value = await getReasoningPreference(modelId, '')
    if (token !== reasoningRequest || effectiveModel.value?.id !== modelId) return
    if (value !== null && value !== undefined) reasoningLevel.value = normalize(value)
  } catch {
    // Keep the locally cached value when offline or unauthorized.
  } finally {
    if (token === reasoningRequest) reasoningLoading.value = false
  }
}

function chooseModel(modelId: string): void {
  if (selectedModelId.value === modelId) return
  selectedModelId.value = modelId
  setDefaultModelId(props.mainId, props.userId, modelId)
  clearModelTip()
  modelSavedTip.value = t('prefs.models.saved')
  modelTipTimer = setTimeout(clearModelTip, 3000)
  void loadReasoning()
}

function chooseReasoning(level: string): void {
  const modelId = effectiveModel.value?.id || ''
  if (!modelId || reasoningSaving.value || reasoningLevel.value === level) return
  if (level && !reasoningPolicy.value?.levels.includes(level)) return
  reasoningSaving.value = true
  reasoningLevel.value = level
  remember(scopeFor(modelId), level)
  notifyDefaultReasoningUpdated(modelId, level)
  clearReasoningTip()
  reasoningTip.value = t('prefs.models.reasoning_saved')
  reasoningTipTimer = setTimeout(clearReasoningTip, 3000)
  reasoningSaving.value = false
}

function reloadForIdentity(): void {
  selectedModelId.value = ''
  reasoningLevel.value = ''
  clearModelTip()
  clearReasoningTip()
  void loadModels()
}

watch(() => [props.mainId, props.userId], reloadForIdentity)
onMounted(() => { void loadModels() })
onBeforeUnmount(() => {
  reasoningRequest++
  clearModelTip()
  clearReasoningTip()
})
</script>

<template>
  <div class="space-y-5">
    <section>
      <div class="mb-1 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('prefs.models.default_title') }}</div>
      <p class="mb-2.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.models.default_desc') }}</p>

      <div v-if="loading" class="rounded-xl border border-[var(--app-border)] bg-[var(--app-surface-2)] px-3.5 py-4 text-sm text-[var(--app-text-muted)]">
        {{ t('prefs.models.loading') }}
      </div>
      <div v-else-if="loadError" class="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700">
        <span>{{ t('prefs.models.load_failed') }}</span>
        <button type="button" class="shrink-0 rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100" @click="loadModels">
          {{ t('prefs.models.retry') }}
        </button>
      </div>
      <div v-else-if="!models.length" class="rounded-xl border border-[var(--app-border)] bg-[var(--app-surface-2)] px-3.5 py-4 text-sm text-[var(--app-text-muted)]">
        {{ t('prefs.models.empty') }}
      </div>
      <template v-else>
        <div class="overflow-hidden rounded-xl border border-[var(--app-border)] bg-[var(--app-surface)]">
          <button
            type="button"
            class="flex w-full items-start gap-3 px-3.5 py-3 text-left transition-colors hover:bg-[var(--app-surface-2)]"
            :class="{ 'bg-[#2563eb]/[0.05]': selectedModelId === '' }"
            :aria-pressed="selectedModelId === ''"
            @click="chooseModel('')"
          >
            <span class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border" :class="selectedModelId === '' ? 'border-[#2563eb]' : 'border-slate-300'">
              <span v-if="selectedModelId === ''" class="h-2 w-2 rounded-full bg-[#2563eb]" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="block text-sm font-medium text-[var(--app-text)]">{{ t('prefs.models.follow_system') }}</span>
              <span class="mt-0.5 block text-xs text-[var(--app-text-muted)]">
                {{ t('prefs.models.follow_system_desc') }}
                <template v-if="systemDefaultModel"> · {{ t('prefs.models.current_effective', { name: systemDefaultModel.displayName || systemDefaultModel.modelName }) }}</template>
              </span>
            </span>
          </button>

          <button
            v-for="model in models"
            :key="model.id"
            type="button"
            class="flex w-full items-start gap-3 border-t border-[var(--app-border)] px-3.5 py-3 text-left transition-colors hover:bg-[var(--app-surface-2)]"
            :class="{ 'bg-[#2563eb]/[0.05]': selectedModelId === model.id }"
            :aria-pressed="selectedModelId === model.id"
            @click="chooseModel(model.id)"
          >
            <span class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border" :class="selectedModelId === model.id ? 'border-[#2563eb]' : 'border-slate-300'">
              <span v-if="selectedModelId === model.id" class="h-2 w-2 rounded-full bg-[#2563eb]" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="flex flex-wrap items-center gap-1.5">
                <span class="truncate text-sm font-medium text-[var(--app-text)]">{{ model.displayName || model.modelName }}</span>
                <span v-if="model.isDefault" class="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">{{ t('prefs.models.system_badge') }}</span>
              </span>
              <span class="mt-0.5 block truncate text-xs text-[var(--app-text-muted)]">
                {{ model.modelName }}<template v-if="model.providerName"> · {{ model.providerName }}</template>
              </span>
            </span>
            <span v-if="selectedModelId === model.id" class="mt-0.5 shrink-0 text-xs font-medium text-[#2563eb]">{{ t('prefs.models.selected_badge') }}</span>
          </button>
        </div>
        <p v-if="modelSavedTip" class="mt-2 text-xs text-emerald-600">{{ modelSavedTip }}</p>
      </template>
    </section>

    <section v-if="effectiveModel">
      <div class="mb-1 flex items-center justify-between gap-3">
        <div class="text-sm font-medium text-[var(--app-text-secondary)]">{{ t('prefs.models.reasoning_title') }}</div>
        <span class="truncate text-xs text-[var(--app-text-muted)]">{{ effectiveModel.displayName || effectiveModel.modelName }}</span>
      </div>
      <p class="mb-2.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.models.reasoning_desc') }}</p>
      <div v-if="!reasoningPolicy" class="rounded-xl border border-[var(--app-border)] bg-[var(--app-surface-2)] px-3.5 py-3 text-xs text-[var(--app-text-muted)]">
        {{ t('prefs.models.reasoning_unsupported') }}
      </div>
      <template v-else>
        <div class="flex flex-wrap gap-2" role="group" :aria-label="t('prefs.models.reasoning_title')">
          <button
            v-for="option in reasoningOptions"
            :key="option.value || 'default'"
            type="button"
            class="min-h-9 rounded-xl border px-3 text-sm font-medium transition-colors disabled:cursor-wait disabled:opacity-60"
            :class="reasoningLevel === option.value
              ? 'border-[#2563eb] bg-[#2563eb]/[0.06] text-[#2563eb]'
              : 'border-[var(--app-border)] bg-[var(--app-surface)] text-[var(--app-text-secondary)] hover:border-[var(--app-border-strong)]'"
            :aria-pressed="reasoningLevel === option.value"
            :disabled="reasoningLoading || reasoningSaving"
            @click="chooseReasoning(option.value)"
          >
            {{ option.label }}
          </button>
        </div>
        <p v-if="reasoningTip" class="mt-2 text-xs text-emerald-600">{{ reasoningTip }}</p>
      </template>
    </section>

    <section>
      <div class="mb-1 text-sm font-medium text-[var(--app-text-secondary)]">{{ t('prefs.models.send_key_title') }}</div>
      <p class="mb-2.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.models.send_key_desc') }}</p>
      <div class="grid gap-2.5 sm:grid-cols-2">
        <button
          v-for="option in sendKeyOptions"
          :key="option.value"
          type="button"
          class="flex items-start gap-3 rounded-xl border px-3.5 py-3 text-left transition-colors"
          :class="sendKeyMode === option.value
            ? 'border-[#2563eb] bg-[#2563eb]/[0.06]'
            : 'border-[var(--app-border)] bg-[var(--app-surface)] hover:border-[var(--app-border-strong)]'"
          :aria-pressed="sendKeyMode === option.value"
          @click="sendKeyMode = option.value"
        >
          <span class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border" :class="sendKeyMode === option.value ? 'border-[#2563eb]' : 'border-slate-300'">
            <span v-if="sendKeyMode === option.value" class="h-2 w-2 rounded-full bg-[#2563eb]" />
          </span>
          <span class="min-w-0">
            <span class="block text-sm font-medium" :class="sendKeyMode === option.value ? 'text-[#2563eb]' : 'text-[var(--app-text)]'">{{ option.title }}</span>
            <span class="mt-0.5 block text-xs text-[var(--app-text-muted)]">{{ option.desc }}</span>
          </span>
        </button>
      </div>
    </section>
  </div>
</template>