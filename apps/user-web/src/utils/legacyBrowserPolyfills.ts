/**
 * 面向 Win7 / 老 Chromium 内核浏览器（Chrome 109 及以下，以及部分 Chromium 93+ 双核浏览器）的幂等 polyfill。
 *
 * 所有函数都可重复调用，仅当宿主环境原生不支持对应特性时才注入。
 * 同时被主线程入口 `src/polyfills.ts` 与 PDF.js 兼容 Worker 构建脚本引用，保证两端行为一致。
 */

type ReadableStreamLike<T = unknown> = {
  getReader(): ReadableStreamDefaultReaderLike<T>
}

interface ReadableStreamDefaultReaderLike<T = unknown> {
  read(): Promise<{ value: T | undefined; done: boolean }>
  cancel(reason?: unknown): Promise<unknown>
  releaseLock(): void
}

/**
 * Chrome 124 才原生支持 ReadableStream 异步迭代（`for await (const chunk of stream)`）。
 * PDF.js 5.x 的 `getTextContent()`、字体二进制流读取和 Worker 内部都使用了该语法；
 * Chrome 109 实测缺失该接口会抛出 `TypeError: ... is not async iterable`。
 */
export function installReadableStreamAsyncIteratorPolyfill(
  scope: typeof globalThis = globalThis,
): boolean {
  const streamCtor = scope.ReadableStream as unknown as (new (...args: unknown[]) => ReadableStreamLike) | undefined
  if (typeof streamCtor !== 'function' || typeof scope.Symbol !== 'function' || !scope.Symbol.asyncIterator) return false

  const proto = streamCtor.prototype as ReadableStreamLike & {
    [key: symbol]: unknown
  }
  if (typeof proto[scope.Symbol.asyncIterator] === 'function') return false

  Object.defineProperty(proto, scope.Symbol.asyncIterator, {
    configurable: true,
    writable: true,
    value: function (this: ReadableStreamLike) {
      const reader = this.getReader()
      let released = false
      const release = () => {
        if (!released) {
          released = true
          reader.releaseLock()
        }
      }
      return {
        next() {
          return reader.read().then(
            (result) => {
              if (result.done) release()
              return { value: result.value, done: result.done }
            },
            (error) => {
              release()
              throw error
            },
          )
        },
        return(value?: unknown) {
          const doneResult = { value, done: true as const }
          if (released) return Promise.resolve(doneResult)
          return reader.cancel(value).then(
            () => {
              release()
              return doneResult
            },
            (error) => {
              release()
              throw error
            },
          )
        },
        [scope.Symbol!.asyncIterator]() {
          return this
        },
      }
    },
  })
  return true
}

/**
 * `AbortSignal.any` 为 Chrome 116+ 新增。部分第三方库（图表加载、流式请求组合）会直接调用。
 * 提供符合规范的静态组合信号实现（透传首个 abort 的 reason，并清理其余监听）。
 */
export function installAbortSignalAnyPolyfill(scope: typeof globalThis = globalThis): boolean {
  const signalCtor = scope.AbortSignal
  if (!signalCtor || typeof (signalCtor as unknown as { any?: unknown }).any === 'function') return false

  const installable = signalCtor as unknown as {
    any: (signals: Iterable<AbortSignal>) => AbortSignal
  }
  installable.any = (signals: Iterable<AbortSignal>) => {
    const list = Array.from(signals)
    const controller = new scope.AbortController()
    const cleanups: Array<() => void> = []
    const cleanupAll = () => {
      for (const fn of cleanups) fn()
    }
    for (const signal of list) {
      if (signal.aborted) {
        controller.abort(signal.reason)
        break
      }
      const onAbort = () => {
        controller.abort(signal.reason)
      }
      signal.addEventListener('abort', onAbort, { once: true })
      cleanups.push(() => signal.removeEventListener('abort', onAbort))
    }
    controller.signal.addEventListener('abort', cleanupAll, { once: true })
    return controller.signal
  }
  return true
}
