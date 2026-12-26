import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'

import { buildEngineeringPresetRow, ENGINEERING_PRESET_ID } from '../src/engineering/engineering-preset.mjs'
import { apply as personaApply, ENGINEERING_PERSONA } from '../src/engineering/persona.mjs'
import { usesDesktopPermissionGovernance } from '../src/desktop-native/session-policy-helper.mjs'
import { admitSessionBody } from '../src/session-admission.mjs'

const here = fileURLToPath(new URL('.', import.meta.url))
const hostRoot = resolve(here, '..')

test('engineering preset row declares complete plugins and local provider', () => {
  const row = buildEngineeringPresetRow({ askaiPresetRoot: join(hostRoot, 'config', 'agent-presets') })
  assert.equal(row.id, 'preset-engineering')
  assert.equal(row.config.id, 'engineering')
  const pluginIds = row.config.plugins.map((p) => p.id)
  for (const required of ['askai-engineering-persona', 'tool-fs', 'tool-skill', 'skill-filesystem', 'tool-pwsh', 'askai-engineering-mcp-provider']) {
    assert.ok(pluginIds.includes(required), `missing plugin ${required}`)
  }
  const personaPlugin = row.config.plugins.find((p) => p.id === 'askai-engineering-persona')
  assert.ok(existsSync(personaPlugin.name), 'persona plugin file exists on disk')
  const providerPlugin = row.config.plugins.find((p) => p.id === 'askai-engineering-mcp-provider')
  assert.ok(existsSync(providerPlugin.name), 'engineering MCP provider file exists on disk')
})

test('engineering persona registers deployment:persona system prompt section', () => {
  let captured
  personaApply({ systemPrompt: { section: (s) => { captured = s; return () => {} } } })
  assert.equal(captured.name, 'deployment:persona')
  assert.equal(captured.order, 0)
  assert.ok(captured.text.includes('function_search') || captured.text.includes('检索'))
  assert.ok(!captured.text.includes('MOVO'), 'persona uses own engineering assistant identity without MOVO self-reference')
  assert.ok(ENGINEERING_PERSONA.includes('严禁'))
})

test('engineering preset is subject to desktop permission governance and workspace admission', async () => {
  assert.equal(usesDesktopPermissionGovernance('engineering'), true)
  assert.equal(usesDesktopPermissionGovernance('code'), true)

  await assert.rejects(
    admitSessionBody({ presetId: 'engineering' }, {}),
    /workspaceId/,
    'engineering session without workspaceId is rejected',
  )

  const admitted = await admitSessionBody({ presetId: 'engineering', workspaceId: 'ws-1' }, {})
  assert.equal(admitted.presetId, 'engineering')
  assert.equal(admitted.workspaceId, 'ws-1')
  assert.ok(admitted.permissionPreset, 'codePermissionPolicy fields applied')
  assert.ok(admitted.approvalPolicy, 'approvalPolicy applied')

  await assert.rejects(
    admitSessionBody({ presetId: 'engineering', cwd: 'C:/' }, {}),
    /cwd/,
    'raw cwd forbidden over Runtime Host API',
  )
})

test('generated engineering MCP server bundle exists and uses stdio (no console.log stdout pollution)', () => {
  const bundlePath = join(hostRoot, 'src', 'engineering', 'generated', 'engineering-mcp-server.mjs')
  assert.ok(existsSync(bundlePath), 'engineering MCP bundle is generated')
  const code = readFileSync(bundlePath, 'utf8')
  assert.ok(!code.includes('console.log('), 'bundle must not call console.log')
})
