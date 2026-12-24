import assert from 'node:assert/strict'
import test from 'node:test'

import { IsolatedPluginRuntimePool, runtimeIdleMs } from '../src/isolated-plugin-runtime.mjs'

test('local Runtime idle window defaults to four hours', () => {
  assert.equal(runtimeIdleMs({}), 4 * 60 * 60_000)
  assert.equal(runtimeIdleMs({ MOVO_RUNTIME_IDLE_MS: '  ' }), 4 * 60 * 60_000)
})

test('MOVO_RUNTIME_IDLE_MS overrides the local Runtime idle window', () => {
  assert.equal(runtimeIdleMs({ MOVO_RUNTIME_IDLE_MS: '7200000' }), 7_200_000)
  assert.equal(runtimeIdleMs({ MOVO_RUNTIME_IDLE_MS: '0' }), 0)
})

test('MOVO_RUNTIME_IDLE_MS rejects invalid values', () => {
  assert.throws(() => runtimeIdleMs({ MOVO_RUNTIME_IDLE_MS: '-1' }), /nonnegative/)
  assert.throws(() => runtimeIdleMs({ MOVO_RUNTIME_IDLE_MS: 'soon' }), /nonnegative/)
})

test('local Runtime pool exposes its idle window to the shared manager', () => {
  const previous = process.env.MOVO_RUNTIME_IDLE_MS
  delete process.env.MOVO_RUNTIME_IDLE_MS
  try {
    const pool = new IsolatedPluginRuntimePool('/tmp/unused-runtime-pool')
    assert.equal(pool.idleMs, 4 * 60 * 60_000)
  } finally {
    if (previous === undefined) delete process.env.MOVO_RUNTIME_IDLE_MS
    else process.env.MOVO_RUNTIME_IDLE_MS = previous
  }
})