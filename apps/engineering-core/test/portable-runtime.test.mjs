import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'

const coreRoot = resolve(fileURLToPath(new URL('.', import.meta.url)), '..')
const repoRoot = resolve(coreRoot, '..', '..')
const defaultPyDir = resolve(repoRoot, 'apps', 'desktop-electron', 'build', 'python-runtime')
const pyDir = process.env.MOVO_PYTHON_RUNTIME_DIR || defaultPyDir
const serverEntry = resolve(coreRoot, 'dist', 'engineering-mcp-server.mjs')
const canRun = existsSync(join(pyDir, 'python.exe')) && existsSync(serverEntry)

test('engineering MCP server executes cross-turn scripts with bundled portable Python 3.12 (incl. numpy import under concurrent fd0 reader)', { skip: !canRun, timeout: 90000 }, async () => {
  const workDir = mkdtempSync(join(tmpdir(), 'eng-portable-test-'))
  const child = spawn(process.execPath, [serverEntry], {
    cwd: workDir,
    env: { ...process.env, PYTHON_RUNTIME_DIR: pyDir, ENGINEERING_ASSUME_YES: '1' },
    stdio: ['pipe', 'pipe', 'pipe'],
    windowsHide: true,
  })

  let buf = ''
  const pending = new Map()
  child.stdout.on('data', (d) => {
    buf += d.toString('utf8')
    let idx
    while ((idx = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, idx)
      buf = buf.slice(idx + 1)
      if (!line.trim()) continue
      const msg = JSON.parse(line)
      if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id) }
    }
  })

  let seq = 0
  const call = (method, params = {}) => new Promise((res, rej) => {
    const id = ++seq
    const timer = setTimeout(() => rej(new Error(`timeout waiting for ${method}`)), 45_000)
    pending.set(id, (m) => { clearTimeout(timer); res(m) })
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n')
  })
  const textOf = (m) => m.result?.content?.map((c) => c.text || '').join('\n') || ''

  try {
    const init = await call('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'test', version: '1' } })
    assert.ok(init.result, 'initialize succeeds')

    const r0 = await call('tools/call', { name: 'run_engineering_script', arguments: { code: ['import numpy as np, time', 'time.sleep(0.2)', 'print("NP_IMPORT_ALIVE", np.__version__)'].join('\n') } })
    assert.ok(textOf(r0).includes('NP_IMPORT_ALIVE 2.3.5'), `numpy import with active reader thread must not deadlock: ${textOf(r0).slice(0, 300)}`)

    const code1 = [
      'import pydantic, docx',
      'class CalcItem(pydantic.BaseModel):',
      '    name: str',
      '    load_kn: float',
      'item1 = CalcItem(name="梁-1", load_kn=125.5)',
      'doc = docx.Document()',
      'doc.add_heading("测试计算书", 0)',
      'doc.add_paragraph(f"{item1.name}: {item1.load_kn} kN")',
      'import os',
      'out_path = os.path.join(os.getcwd(), "calc.docx")',
      'doc.save(out_path)',
      'arr_sum = float(np.array([1.0, 2.0, 3.0]).sum())',
      'print("SAVED:", arr_sum)',
    ].join('\n')

    const r1 = await call('tools/call', { name: 'run_engineering_script', arguments: { code: code1 } })
    assert.ok(textOf(r1).includes('SAVED: 6.0'), `docx & numpy result ok: ${textOf(r1).slice(0, 300)}`)
    assert.ok(existsSync(join(workDir, 'calc.docx')), 'docx generated on disk')

    const r2 = await call('tools/call', { name: 'run_engineering_script', arguments: { code: 'print("PERSIST_CHECK:", item1.name, arr_sum, type(item1).__name__)' } })
    assert.ok(textOf(r2).includes('PERSIST_CHECK: 梁-1 6.0 CalcItem'), `variables persisted: ${textOf(r2).slice(0, 300)}`)
  } finally {
    child.stdin.end()
    await new Promise((r) => {
      const t = setTimeout(() => { try { child.kill('SIGKILL') } catch {} r() }, 8000)
      child.once('exit', () => { clearTimeout(t); r() })
    })
    rmSync(workDir, { recursive: true, force: true })
  }
})
