import assert from 'node:assert/strict'
import {
  installAbortSignalAnyPolyfill,
  installReadableStreamAsyncIteratorPolyfill,
} from '../src/utils/legacyBrowserPolyfills'

// Minimal ReadableStream-like implementation matching the Web Streams reader API.
class FakeReadableStream<T> {
  private values: T[]
  private released = false
  public cancelled = false
  constructor(values: T[]) { this.values = [...values] }
  getReader() {
    const self = this
    return {
      async read() {
        if (self.values.length === 0) return { value: undefined, done: true as const }
        return { value: self.values.shift(), done: false as const }
      },
      async cancel(_reason?: unknown) { self.cancelled = true },
      releaseLock() { self.released = true },
    }
  }
  get releasedLock() { return this.released }
}

async function main() {
  const scope = { Symbol, ReadableStream: FakeReadableStream } as unknown as typeof globalThis

  assert.equal(installReadableStreamAsyncIteratorPolyfill(scope), true, 'first install returns true')
  assert.equal(installReadableStreamAsyncIteratorPolyfill(scope), false, 'second install is a no-op (idempotent)')

  const stream = new FakeReadableStream([1, 2, 3])
  const seen: number[] = []
  for await (const v of stream as unknown as AsyncIterable<number>) {
    seen.push(v)
  }
  assert.deepEqual(seen, [1, 2, 3], 'for-await iterates all stream chunks')
  assert.equal(stream.releasedLock, true, 'reader lock released after done')

  const stream2 = new FakeReadableStream(['a', 'b', 'c'])
  const seen2: string[] = []
  for await (const v of stream2 as unknown as AsyncIterable<string>) {
    seen2.push(v)
    break
  }
  assert.deepEqual(seen2, ['a'], 'for-await early break stops iteration')
  assert.equal(stream2.cancelled, true, 'early break cancels reader')
  assert.equal(stream2.releasedLock, true, 'early break releases reader lock')

  // Non-installable scopes degrade gracefully.
  assert.equal(installReadableStreamAsyncIteratorPolyfill({} as typeof globalThis), false)

  // AbortSignal.any polyfill
  const abortScope = { AbortController, AbortSignal } as unknown as typeof globalThis
  const origAny = (AbortSignal as unknown as { any?: unknown }).any
  delete (AbortSignal as unknown as { any?: unknown }).any
  try {
    assert.equal(installAbortSignalAnyPolyfill(abortScope), true)
    assert.equal(typeof (AbortSignal as unknown as { any?: unknown }).any, 'function')
    assert.equal(installAbortSignalAnyPolyfill(abortScope), false)

    const c1 = new AbortController()
    const c2 = new AbortController()
    const combined = AbortSignal.any([c1.signal, c2.signal])
    assert.equal(combined.aborted, false)
    const reason = new Error('user cancelled')
    c2.abort(reason)
    assert.equal(combined.aborted, true, 'combined signal aborts when member aborts')
    assert.equal(combined.reason, reason, 'abort reason is propagated')

    const pre = new AbortController()
    pre.abort('already')
    const combined2 = AbortSignal.any([new AbortController().signal, pre.signal])
    assert.equal(combined2.aborted, true, 'pre-aborted signal aborts combined immediately')
    assert.equal(combined2.reason, 'already')
  } finally {
    if (origAny !== undefined) {
      ;(AbortSignal as unknown as { any?: unknown }).any = origAny
    }
  }

  console.log('legacy-polyfills tests PASSED')
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
