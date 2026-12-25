import { nextTick, ref, type Ref } from 'vue'

const STORAGE_KEY = 'movo.composer.input-history'
const MAX_HISTORY = 30

export function loadComposerInputHistory(): string[] {
  try {
    const raw = typeof localStorage === 'undefined' ? '' : localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    if (!Array.isArray(parsed)) return []
    return parsed.filter((item): item is string => typeof item === 'string' && item.trim().length > 0).slice(-MAX_HISTORY)
  } catch {
    return []
  }
}

export function saveComposerInputHistory(history: string[]): void {
  try {
    if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, JSON.stringify(history))
  } catch { /* storage unavailable in private browsing */ }
}

export function useComposerInputHistory(input: Ref<string>, element: Ref<HTMLTextAreaElement | null>) {
  const history = ref<string[]>(loadComposerInputHistory())
  let index = -1
  let draft = ''

  function reset() {
    index = -1
    draft = ''
  }

  function record(text: string) {
    const value = text.trim()
    if (!value) return
    const next = history.value.filter(item => item !== value)
    next.push(value)
    history.value = next.slice(-MAX_HISTORY)
    saveComposerInputHistory(history.value)
    reset()
  }

  function caretOnFirstLine(): boolean {
    const position = element.value?.selectionStart ?? input.value.length
    return !input.value.slice(0, position).includes('\n')
  }

  function handleKeydown(event: KeyboardEvent): boolean {
    if (event.isComposing || event.key === 'Process' || event.keyCode === 229) return false
    if (event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return false
    if (!history.value.length) return false
    if (event.key === 'ArrowUp') {
      if (!caretOnFirstLine()) return false
      if (index === -1) {
        draft = input.value
        index = history.value.length - 1
      } else {
        index = Math.max(index - 1, 0)
      }
    } else if (event.key === 'ArrowDown') {
      if (index === -1) return false
      index += 1
      if (index >= history.value.length) index = -1
    } else {
      return false
    }
    event.preventDefault()
    input.value = index === -1 ? draft : history.value[index]
    void nextTick(() => {
      const el = element.value
      if (!el) return
      el.setSelectionRange(input.value.length, input.value.length)
      el.scrollTop = el.scrollHeight
    })
    return true
  }

  return { history, record, reset, handleKeydown }
}
