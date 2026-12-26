import assert from 'node:assert/strict'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'

import { EngineeringScriptStore } from './engineering_script_store'

test('EngineeringScriptStore CRUD, persistence and path traversal safety', () => {
  const dir = mkdtempSync(join(tmpdir(), 'eng-scripts-'))
  try {
    const store = new EngineeringScriptStore(join(dir, 'scripts'))
    assert.deepEqual(store.list(), [])

    const created = store.create({ name: '梁截面校核', server: 'pkpmmcp', code: 'print("hello")\n' })
    assert.equal(created.name, '梁截面校核')
    assert.equal(created.server, 'pkpmmcp')
    assert.equal(store.read(created.id).code, 'print("hello")\n')

    const reopened = new EngineeringScriptStore(join(dir, 'scripts'))
    assert.equal(reopened.list().length, 1)
    assert.equal(reopened.read(created.id).name, '梁截面校核')

    reopened.update(created.id, { code: 'x = 42\nprint(x)' })
    assert.equal(reopened.read(created.id).code.includes('x = 42'), true)

    // Path traversal via id is rejected outright
    assert.throws(() => reopened.read('..'), /非法脚本 ID/)
    assert.throws(() => reopened.delete('../../etc/passwd'), /非法脚本 ID/)
    assert.throws(() => reopened.update('..', { code: 'bad' }), /非法脚本 ID/)

    assert.equal(reopened.delete(created.id), true)
    assert.equal(reopened.delete(created.id), false)
    assert.equal(reopened.list().length, 0)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})
