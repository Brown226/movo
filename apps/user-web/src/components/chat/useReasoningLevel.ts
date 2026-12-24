import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { ChatModelOption } from '../../api/models'
import { cached, remember, restore, type Scope } from './reasoningMemory'

export function useReasoningLevel(props: {
  mainId?: string; userId?: string; sessionId?: string; selectedModelId: string; chatModels: ChatModelOption[]
}) {
  const scope = computed<Scope>(() => [props.mainId, props.userId, props.sessionId || null, props.selectedModelId])
  const policy = computed(() => props.chatModels.find(model => model.id === props.selectedModelId)?.reasoning)
  const selected = ref('')
  const level = computed(() => policy.value?.levels.includes(selected.value) ? selected.value : '')
  let revision = 0
  let ready = Promise.resolve()
  function choose(value: string) {
    if (value && !policy.value?.levels.includes(value)) return
    revision++
    selected.value = value
    const [main, user, session, model] = scope.value
    if (session) remember(scope.value, value)
    remember([main, user, null, model], value)
  }
  watch([scope, () => !!policy.value], ([target, enabled], _, cleanup) => {
    const version = ++revision
    cleanup(() => { revision++ })
    selected.value = cached(target)
    if (!enabled) return
    ready = restore(target, () => version === revision).then(value => {
      if (version === revision && value !== undefined) selected.value = value
    })
  }, { immediate: true })
  function onDefaultUpdated(event: Event): void {
    const detail = (event as CustomEvent<{ modelId?: string; level?: string }>).detail
    if (!detail || props.sessionId || detail.modelId !== props.selectedModelId) return
    const value = detail.level || ''
    if (value && !policy.value?.levels.includes(value)) return
    selected.value = cached([props.mainId, props.userId, null, props.selectedModelId])
  }
  if (typeof window !== 'undefined') {
    window.addEventListener('movo-default-reasoning-updated', onDefaultUpdated)
    onBeforeUnmount(() => window.removeEventListener('movo-default-reasoning-updated', onDefaultUpdated))
  }
  function markSent() {
    if (props.sessionId || !policy.value) return
    const [main, user, , model] = scope.value
    const value = level.value
    return (session: string) => {
      if (!session || main !== props.mainId || user !== props.userId) return
      const target: Scope = [main, user, session, model]
      if (!cached(target)) remember(target, value, true)
    }
  }
  return { level, choose, markSent, ready: () => ready }
}
