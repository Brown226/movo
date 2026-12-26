import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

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
});
