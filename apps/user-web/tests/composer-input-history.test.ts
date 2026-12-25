import assert from 'node:assert/strict'
import test from 'node:test'
import { ref } from 'vue'
import { useComposerInputHistory } from '../src/composables/useComposerInputHistory'

const KEY = 'movo.composer.input-history'

function installStorage() {
  const store = new Map<string, string>()
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => { store.set(key, value) },
      removeItem: (key: string) => { store.delete(key) },
    },
  })
  return store
}

function keyEvent(key: string, extra: Partial<KeyboardEvent> = {}): KeyboardEvent {
  return { key, preventDefault() {}, ...extra } as KeyboardEvent
}

test('records at most 30 recent inputs and deduplicates consecutive sends', () => {
  installStorage()
  const input = ref('')
  const element = ref<HTMLTextAreaElement | null>(null)
  const history = useComposerInputHistory(input, element)
  for (let i = 1; i <= 32; i += 1) history.record(`message ${i}`)
  history.record('message 32')
  assert.equal(history.history.value.length, 30)
  assert.equal(history.history.value[0], 'message 3')
  assert.equal(history.history.value[29], 'message 32')
  assert.equal(JSON.parse(String(globalThis.localStorage.getItem(KEY))).length, 30)
})

test('ArrowUp recalls newest first and ArrowDown restores the typed draft', () => {
  installStorage()
  const input = ref('')
  const element = ref<HTMLTextAreaElement | null>(null)
  const history = useComposerInputHistory(input, element)
  history.record('first')
  history.record('second')
  input.value = 'draft'
  assert.equal(history.handleKeydown(keyEvent('ArrowUp')), true)
  assert.equal(input.value, 'second')
  assert.equal(history.handleKeydown(keyEvent('ArrowUp')), true)
  assert.equal(input.value, 'first')
  assert.equal(history.handleKeydown(keyEvent('ArrowDown')), true)
  assert.equal(input.value, 'second')
  assert.equal(history.handleKeydown(keyEvent('ArrowDown')), true)
  assert.equal(input.value, 'draft')
})

test('ignores IME composition, modifiers, and caret below the first line', () => {
  installStorage()
  const input = ref('')
  const element = ref<HTMLTextAreaElement | null>({ selectionStart: 12 } as HTMLTextAreaElement)
  const history = useComposerInputHistory(input, element)
  history.record('sent')
  input.value = 'line one\nline two'
  assert.equal(history.handleKeydown(keyEvent('ArrowUp')), false)
  assert.equal(history.handleKeydown(keyEvent('ArrowUp', { isComposing: true })), false)
  assert.equal(history.handleKeydown(keyEvent('ArrowUp', { shiftKey: true })), false)
  assert.equal(input.value, 'line one\nline two')
  assert.equal((element.value as HTMLTextAreaElement).selectionStart, 12)

  element.value = { selectionStart: 3, setSelectionRange() {}, scrollTop: 0 } as unknown as HTMLTextAreaElement
  input.value = 'abc'
  assert.equal(history.handleKeydown(keyEvent('ArrowUp')), true)
  assert.equal(input.value, 'sent')
})
