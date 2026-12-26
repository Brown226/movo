/**
 * 构建产物 Win7 / Chrome 93–109 兼容门禁检查。
 * 在 `npm run build` 后执行（脚本会自动运行 build-pdfjs-worker 或直接检查已有 dist）。
 */
import { transform } from 'esbuild'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const distDir = path.join(appDir, 'dist')
const failures = []

function check(cond, message) {
  if (cond) console.log(`[OK] ${message}`)
  else {
    console.error(`[FAIL] ${message}`)
    failures.push(message)
  }
}

check(fs.existsSync(path.join(distDir, 'index.html')), 'dist/index.html exists')
const indexHtml = fs.readFileSync(path.join(distDir, 'index.html'), 'utf8')
check(indexHtml.includes('http-equiv="X-UA-Compatible"'), 'index.html contains X-UA-Compatible meta')
check(indexHtml.includes('browser-compat-check.js'), 'index.html includes browser-compat-check.js before app scripts')
check(indexHtml.indexOf('browser-compat-check.js') < indexHtml.indexOf('type="module"'), 'browser-compat-check.js loads before module entry')

const checkScriptPath = path.join(distDir, 'browser-compat-check.js')
check(fs.existsSync(checkScriptPath), 'dist/browser-compat-check.js copied to output')
if (fs.existsSync(checkScriptPath)) {
  const code = fs.readFileSync(checkScriptPath, 'utf8')
  check(!/=>|\bconst\s|\blet\s|\bclass\s/.test(code), 'browser-compat-check.js is pure ES5 syntax')
  await transform(code, { loader: 'js', target: 'chrome70' })
  check(true, 'browser-compat-check.js parses cleanly under chrome70 target')
}

const workerPath = path.join(distDir, 'pdfjs', 'pdf.worker.compat.mjs')
check(fs.existsSync(workerPath), 'dist/pdfjs/pdf.worker.compat.mjs generated')
if (fs.existsSync(workerPath)) {
  const workerCode = fs.readFileSync(workerPath, 'utf8')
  check(workerCode.includes('asyncIterator'), 'PDF compat worker bundles ReadableStream asyncIterator polyfill')
  // No external bare imports that might bypass relative URL handling in workers.
  const bareImportRe = /\bfrom\s*["'](?![./])[^"']+["']/g
  const bareImports = workerCode.match(bareImportRe) || []
  check(bareImports.length === 0, 'PDF compat worker has no bare external module imports')
  await transform(workerCode, { loader: 'js', target: 'chrome93' })
  check(true, 'PDF compat worker syntax passes esbuild chrome93 target check')
}

// Syntax-check all emitted JS bundles for Chrome 93 compatibility.
const assetsDir = path.join(distDir, 'assets')
const jsFiles = fs.existsSync(assetsDir) ? fs.readdirSync(assetsDir).filter((f) => f.endsWith('.js')) : []
check(jsFiles.length > 0, `dist/assets contains JS bundles (${jsFiles.length})`)
let syntaxErrors = 0
for (const f of jsFiles) {
  const code = fs.readFileSync(path.join(assetsDir, f), 'utf8')
  try {
    await transform(code, { loader: 'js', target: 'chrome93' })
  } catch (err) {
    syntaxErrors++
    console.error(`  syntax error in ${f}:`, String(err).slice(0, 300))
  }
}
check(syntaxErrors === 0, 'all JS bundles parse under chrome93 syntax target')

if (failures.length > 0) {
  console.error(`\nLegacy compatibility check FAILED (${failures.length} issue(s)).`)
  process.exit(1)
}
console.log('\nLegacy compatibility check PASSED.')
