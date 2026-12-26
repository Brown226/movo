import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'

import { findPythonExecutable, probePythonRuntime, resolveBundledPythonDir } from './python_runtime'

test('resolveBundledPythonDir prefers explicit env dir and requires python.exe to exist', () => {
  const root = mkdtempSync(join(tmpdir(), 'movo-py-dir-'))
  try {
    const a = join(root, 'a')
    const b = join(root, 'b')
    mkdirSync(a, { recursive: true })
    mkdirSync(b, { recursive: true })
    writeFileSync(join(a, 'python.exe'), 'fake')
    writeFileSync(join(b, 'other.txt'), 'no python')

    assert.equal(resolveBundledPythonDir({ MOVO_PYTHON_RUNTIME_DIR: a }, { resourcesPath: b }), a)
    assert.equal(resolveBundledPythonDir({ MOVO_PYTHON_RUNTIME_DIR: b }, { resourcesPath: b }), null)
    assert.equal(findPythonExecutable(null), null)
    assert.equal(findPythonExecutable(a), join(a, 'python.exe'))
  } finally {
    rmSync(root, { recursive: true, force: true })
  }
})

test('probePythonRuntime reports clean Chinese error when python missing and ok with real interpreter', async () => {
  const missing = await probePythonRuntime(join(tmpdir(), 'definitely-not-existing-python-dir'))
  assert.equal(missing.ok, false)
  assert.ok(missing.detail.includes('未找到'))

  const sysDir = process.env.PYTHON_DIR_FOR_TEST || process.env.PYTHON_RUNTIME_DIR
  if (sysDir) {
    const ok = await probePythonRuntime(sysDir)
    assert.equal(ok.ok, true, `expected probe ok for ${sysDir}: ${ok.detail}`)
    assert.ok(ok.pythonVersion && ok.pythonVersion.startsWith('3.'))
  }
})
