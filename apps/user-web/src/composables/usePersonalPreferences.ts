import { ref, watch } from 'vue'

export type ChatFontSize = 'small' | 'medium' | 'large'
export type MessageDensity = 'comfortable' | 'compact'
export type SendKeyMode = 'enter' | 'ctrl-enter'

const FONT_SIZE_KEY = 'movo.pref.chat-font-size'
const DENSITY_KEY = 'movo.pref.message-density'
const SEND_KEY_KEY = 'movo.pref.send-key'

function readChoice<T extends string>(key: string, allowed: readonly T[], fallback: T): T {
  try {
    const value = localStorage.getItem(key)
    return value && (allowed as readonly string[]).includes(value) ? value as T : fallback
  } catch {
    return fallback
  }
}

function writeChoice(key: string, value: string): void {
  try { localStorage.setItem(key, value) } catch { /* Storage may be disabled. */ }
}

export const chatFontSize = ref<ChatFontSize>(readChoice(FONT_SIZE_KEY, ['small', 'medium', 'large'], 'medium'))
export const messageDensity = ref<MessageDensity>(readChoice(DENSITY_KEY, ['comfortable', 'compact'], 'comfortable'))
export const sendKeyMode = ref<SendKeyMode>(readChoice(SEND_KEY_KEY, ['enter', 'ctrl-enter'], 'enter'))

export function applyPersonalPreferences(): void {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  root.dataset.chatFontSize = chatFontSize.value
  root.dataset.messageDensity = messageDensity.value
  root.dataset.sendKey = sendKeyMode.value
}

watch(chatFontSize, (value) => {
  writeChoice(FONT_SIZE_KEY, value)
  applyPersonalPreferences()
})
watch(messageDensity, (value) => {
  writeChoice(DENSITY_KEY, value)
  applyPersonalPreferences()
})
watch(sendKeyMode, (value) => {
  writeChoice(SEND_KEY_KEY, value)
  applyPersonalPreferences()
})

export function initPersonalPreferences(): void {
  applyPersonalPreferences()
}

function defaultModelKey(mainId?: string | null, userId?: string | null): string {
  return `movo.pref.default-model.${mainId || 'default'}:${userId || 'anonymous'}`
}

export function getDefaultModelId(mainId?: string | null, userId?: string | null): string {
  try { return localStorage.getItem(defaultModelKey(mainId, userId)) || '' } catch { return '' }
}

export function setDefaultModelId(mainId: string | undefined, userId: string | null | undefined, modelId: string): void {
  const key = defaultModelKey(mainId, userId)
  try {
    if (modelId) localStorage.setItem(key, modelId)
    else localStorage.removeItem(key)
  } catch { /* Storage may be disabled. */ }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('movo-default-model-updated', { detail: { modelId: modelId || '' } }))
  }
}

export function notifyDefaultReasoningUpdated(modelId: string, level: string): void {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new CustomEvent('movo-default-reasoning-updated', { detail: { modelId, level } }))
}