import { watch } from 'vue'
import { prewarmChatRuntime } from '../api/chat'

/**
 * Warm the DSH Runtime in the background once the active chat pane has a
 * resolved model. Sending never waits for this timer or request; failures are
 * ignored because the foreground turn still performs the normal sync/restore.
 */
export function useChatRuntimePrewarm(
  active: () => boolean,
  modelId: () => string,
  authToken: () => string,
) {
  let warmedKey = ''
  watch([active, modelId, authToken], ([isActive, selectedModelId, token], _, cleanup) => {
    if (!isActive || !selectedModelId || !token) return
    const key = `${selectedModelId}:${token.slice(-12)}`
    if (key === warmedKey) return
    // Let rapid model switches settle before triggering the costly cold start.
    const timer = setTimeout(() => {
      warmedKey = key
      void prewarmChatRuntime(selectedModelId, token).catch(() => {})
    }, 400)
    cleanup(() => clearTimeout(timer))
  }, { immediate: true })
}