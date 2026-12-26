/**
 * 生成内置了老内核 polyfill 的 PDF.js 兼容 Worker（单文件、无需外部导入）。
 *
 * 背景：PDF.js 5.6 的 `pdf.worker.min.mjs` 使用了 `ReadableStream` 异步迭代
 * （Chrome 124+），Worker 线程有自己的全局作用域，主线程 `src/polyfills.ts` 里的
 * polyfill 进不去 Worker。通过 esbuild 在 worker 入口前注入相同的 polyfill 函数并
 * 打包成单文件 ESM，放到 `public/pdfjs/pdf.worker.compat.mjs` 随静态产物分发。
 */
import { build } from 'esbuild'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

await build({
  stdin: {
    loader: 'ts',
    resolveDir: appDir,
    contents: [
      "import { installReadableStreamAsyncIteratorPolyfill, installAbortSignalAnyPolyfill } from './src/utils/legacyBrowserPolyfills.ts'",
      'installReadableStreamAsyncIteratorPolyfill(globalThis)',
      'installAbortSignalAnyPolyfill(globalThis)',
      "import 'pdfjs-dist/legacy/build/pdf.worker.min.mjs'",
    ].join('\n'),
  },
  bundle: true,
  format: 'esm',
  platform: 'browser',
  target: 'chrome93',
  minify: true,
  outfile: path.join(appDir, 'public/pdfjs/pdf.worker.compat.mjs'),
  logLevel: 'info',
})
