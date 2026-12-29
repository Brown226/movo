import { watch } from 'vue'
import { prewarmChatRuntime } from '../api/chat'

// Module scope: survives ChatWindow remounts (session switches, route changes,
// reloads of the pane) so one page visit does not fire the prewarm repeatedly.
const PREWARM_TTL_MS = 5 * 60 * 1000
const warmedAt = new Map<string, number>()

/**
 * Warm the DSH Runtime (and the provider prefix cache) in the background once
 * the active chat pane has a resolved model. Sending never waits for this
 * timer or request; failures are ignored because the foreground turn still
 * performs the normal sync/restore.
 */
export function useChatRuntimePrewarm(
  active: () => boolean,
  modelId: () => string,
  authToken: () => string,
) {
  watch([active, modelId, authToken], ([isActive, selectedModelId, token], _, cleanup) => {
    if (!isActive || !selectedModelId || !token) return
    const key = `${selectedModelId}:${token.slice(-12)}`
    const last = warmedAt.get(key)
    if (last !== undefined && Date.now() - last < PREWARM_TTL_MS) return
    // Let rapid model switches settle before triggering the costly cold start.
    const timer = setTimeout(() => {
      warmedAt.set(key, Date.now())
      void prewarmChatRuntime(selectedModelId, token).catch(() => { warmedAt.delete(key) })
    }, 400)
    cleanup(() => clearTimeout(timer))
  }, { immediate: true })
}