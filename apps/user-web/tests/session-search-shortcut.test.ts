import assert from 'node:assert/strict'
import test from 'node:test'
import { ref } from 'vue'
import { isSessionSearchShortcut, useSessionSearchShortcut } from '../src/composables/useSessionSearch'

function keyEvent(key: string, extra: Partial<KeyboardEvent> = {}): KeyboardEvent {
  return { key, preventDefault() {}, ...extra } as KeyboardEvent
}

test('only Ctrl/Cmd+K outside IME composition is a session search shortcut', () => {
  assert.equal(isSessionSearchShortcut(keyEvent('k', { ctrlKey: true })), true)
  assert.equal(isSessionSearchShortcut(keyEvent('K', { metaKey: true })), true)
  assert.equal(isSessionSearchShortcut(keyEvent('k')), false)
  assert.equal(isSessionSearchShortcut(keyEvent('k', { ctrlKey: true, shiftKey: true })), false)
  assert.equal(isSessionSearchShortcut(keyEvent('k', { ctrlKey: true, isComposing: true })), false)
  assert.equal(isSessionSearchShortcut(keyEvent('k', { ctrlKey: true, keyCode: 229 })), false)
})

test('shortcut toggles the existing session search overlay and cleans up its listener', () => {
  const listeners = new Map<string, (event: KeyboardEvent) => void>()
  Object.defineProperty(globalThis, 'window', {
    configurable: true,
    value: {
      addEventListener: (type: string, fn: (event: KeyboardEvent) => void) => { listeners.set(type, fn) },
      removeEventListener: (type: string) => { listeners.delete(type) },
    },
  })
  const open = ref(false)
  let opened = 0
  let closed = 0
  const dispose = useSessionSearchShortcut({
    open,
    enabled: () => true,
    onOpen: () => { opened += 1; open.value = true },
    onClose: () => { closed += 1; open.value = false },
  })
  const handler = listeners.get('keydown')!
  handler(keyEvent('k', { metaKey: true }))
  assert.equal(opened, 1)
  assert.equal(open.value, true)
  handler(keyEvent('k', { ctrlKey: true }))
  assert.equal(closed, 1)
  assert.equal(open.value, false)
  dispose()
  assert.equal(listeners.has('keydown'), false)
})
