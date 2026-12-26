/**
 * 在真实 Chromium 109 浏览器 + 非安全上下文局域网 HTTP（非 localhost）下验证 Win7 兼容链路。
 *
 * 用法：
 *   npm run build
 *   CHROME109_EXE=/path/to/chrome.exe node scripts/verify-chrome109-e2e.mjs
 * 默认尝试 C:/Tools/chrome109/chrome-win/chrome.exe（本机参考环境）。
 */
import { spawn } from 'node:child_process'
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const ROOT = path.join(appDir, 'dist')
const CHROME_EXE = process.env.CHROME109_EXE || 'C:/Tools/chrome109/chrome-win/chrome.exe'
const PORT = Number(process.env.CHROME109_TEST_PORT || 3115)
const CPORT = Number(process.env.CHROME109_CDP_PORT || 9235)
const HOST_IP = process.env.CHROME109_TEST_HOST || '192.168.1.19'

function buildSamplePdf(text) {
  const esc = (s) => s.replace(/([\\()])/g, '\\$1')
  const content = `BT /F1 20 Tf 36 150 Td (${esc(text)}) Tj ET\n`
  const objs = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 220] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    `<< /Length ${content.length} >>\nstream\n${content}endstream`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ]
  let out = '%PDF-1.4\n'
  const offsets = [0]
  objs.forEach((body, i) => {
    offsets.push(out.length)
    out += `${i + 1} 0 obj\n${body}\nendobj\n`
  })
  const xrefPos = out.length
  out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`
  for (let i = 1; i <= objs.length; i++) out += `${String(offsets[i]).padStart(10, '0')} 00000 n \n`
  out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF\n`
  return Buffer.from(out, 'ascii')
}

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.mjs': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8' }
const server = http.createServer((req, res) => {
  const u = decodeURIComponent((req.url || '/').split('?')[0])
  if (u === '/__e2e_sample.pdf') {
    const body = buildSamplePdf('Hello Win7 PDF')
    res.writeHead(200, { 'Content-Type': 'application/pdf', 'Content-Length': body.length })
    res.end(body)
    return
  }
  let fp = path.join(ROOT, u === '/' ? 'index.html' : u)
  if (!fs.existsSync(fp) || fs.statSync(fp).isDirectory()) fp = path.join(ROOT, 'index.html')
  res.writeHead(200, {
    'Content-Type': MIME[path.extname(fp)] || 'application/octet-stream',
    'X-UA-Compatible': 'IE=edge,chrome=1',
  })
  fs.createReadStream(fp).pipe(res)
})
await new Promise((r) => server.listen(PORT, '0.0.0.0', r))

const assetsDir = path.join(ROOT, 'assets')
const artChunk = fs.readdirSync(assetsDir).find((f) => f.startsWith('artifacts-') && f.endsWith('.js') && fs.readFileSync(path.join(assetsDir, f), 'utf8').includes('pdf.worker.compat.mjs'))
const profileDir = fs.mkdtempSync(path.join(process.env.TEMP || '/tmp', 'movo-c109-'))
const chrome = spawn(CHROME_EXE, [
  '--headless', '--disable-gpu', '--no-sandbox', '--no-first-run',
  `--remote-debugging-port=${CPORT}`, `--user-data-dir=${profileDir}`, 'about:blank',
], { stdio: 'ignore' })

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const failures = []
const check = (cond, msg) => {
  console.log(`${cond ? '[OK]' : '[FAIL]'} ${msg}`)
  if (!cond) failures.push(msg)
}

try {
  let targets
  for (let i = 0; i < 40; i++) {
    try { targets = await (await fetch(`http://127.0.0.1:${CPORT}/json/list`)).json(); break } catch { await sleep(500) }
  }
  const ws = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl)
  let seq = 0
  const pending = new Map()
  const exceptions = []
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data)
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id) }
    if (m.method === 'Runtime.exceptionThrown') exceptions.push(m.params.exceptionDetails?.exception?.description || m.params.exceptionDetails?.text)
  }
  await new Promise((r) => (ws.onopen = r))
  const send = (method, params = {}) => new Promise((r) => { const id = ++seq; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })) })
  await send('Runtime.enable')
  await send('Page.enable')

  const origin = `http://${HOST_IP}:${PORT}`
  await send('Page.navigate', { url: origin + '/' })
  await sleep(5000)
  const evalJs = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, timeout: 45000 })
    if (r.result?.exceptionDetails) return { exception: r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text }
    return r.result?.result?.value
  }

  const ctx = await evalJs(`({ origin: location.origin, secure: window.isSecureContext, app: (document.getElementById('app')?.innerText || '').length, ua: navigator.userAgent })`)
  check(String(ctx.ua || '').includes('Chrome/109.'), `running on Chromium 109 (${ctx.ua})`)
  check(ctx.secure === false, 'tested over non-secure HTTP origin (non-localhost)')
  check(ctx.app > 20, 'app Vue entry mounted and rendered content on Chrome 109')

  const poly = await evalJs(`({ rs: typeof ReadableStream.prototype[Symbol.asyncIterator], wr: typeof Promise.withResolvers })`)
  check(poly.rs === 'function' && poly.wr === 'function', 'global polyfills active on main thread')

  const pdf = await evalJs(`(async () => {
    try {
      const m = await import('/assets/${artChunk}');
      let pdfjs = null;
      for (const k of Object.keys(m)) {
        if (typeof m[k] !== 'function') continue;
        try {
          const r = m[k]();
          const v = r && typeof r.then === 'function' ? await r : r;
          if (v && typeof v.getDocument === 'function') { pdfjs = v; break; }
        } catch {}
      }
      if (!pdfjs) return { ok: false, error: 'loadPdfjs not found' };
      const task = pdfjs.getDocument({ url: location.origin + '/__e2e_sample.pdf', isEvalSupported: false });
      const doc = await task.promise;
      const page = await doc.getPage(1);
      const tc = await page.getTextContent();
      const text = tc.items.map(i => i.str || '').join('');
      const canvas = document.createElement('canvas');
      const vp = page.getViewport({ scale: 1 });
      canvas.width = vp.width; canvas.height = vp.height;
      await page.render({ canvasContext: canvas.getContext('2d'), viewport: vp, canvas }).promise;
      await doc.destroy();
      return { ok: true, workerSrc: pdfjs.GlobalWorkerOptions.workerSrc, text, rendered: canvas.width > 0 };
    } catch (e) { return { ok: false, error: String(e) }; }
  })()`)
  check(pdf.ok === true, `PDF opens on Chrome 109 (${pdf.error || 'ok'})`)
  check(pdf.workerSrc === '/pdfjs/pdf.worker.compat.mjs', `PDF uses compat worker (${pdf.workerSrc})`)
  check(pdf.text === 'Hello Win7 PDF' && pdf.rendered === true, 'PDF text extraction and canvas rendering both work in worker mode')
  check(exceptions.length === 0, `zero uncaught page exceptions (${exceptions.length})`)

  // IE compat-mode interception check on a fresh preload simulation
  await send('Page.addScriptToEvaluateOnNewDocument', { source: 'Object.defineProperty(document, "documentMode", { value: 11, configurable: true });' })
  await send('Page.navigate', { url: origin + '/?ie-check=1' })
  await sleep(2000)
  const ie = await evalJs(`({ text: document.body.innerText.slice(0, 80), appGone: !(document.getElementById('app') && document.getElementById('app').innerHTML.trim()) })`)
  check(String(ie.text || '').includes('IE 兼容内核') && ie.appGone === true, 'IE compatibility mode intercepted with guidance page and app module blocked')

  ws.close()
} finally {
  chrome.kill('SIGKILL')
  server.close()
  setTimeout(() => process.exit(failures.length ? 1 : 0), 300).unref()
}
