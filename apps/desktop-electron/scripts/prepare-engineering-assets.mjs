/**
 * 桌面打包前准备工程运行资产：
 * 1. 构建 apps/engineering-core 生成 stdio MCP 单文件产物到 runtime-host/src/engineering/generated/。
 */
import { spawnSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const desktopRoot = resolve(fileURLToPath(new URL('..', import.meta.url)))
const repoRoot = resolve(desktopRoot, '..', '..')
const coreDir = resolve(repoRoot, 'apps', 'engineering-core')
const generatedOut = resolve(repoRoot, 'services', 'chat-api', 'dsh', 'runtime-host', 'src', 'engineering', 'generated', 'engineering-mcp-server.mjs')

function run(command, args, cwd) {
  const result = spawnSync(command, args, { cwd, stdio: 'inherit', shell: process.platform === 'win32' })
  if (result.status !== 0) process.exit(result.status ?? 1)
}

if (!existsSync(coreDir)) {
  console.log('[engineering-assets] apps/engineering-core not present, skipping')
  process.exit(0)
}

const esbuildInstalled = existsSync(resolve(coreDir, 'node_modules', 'esbuild', 'package.json'))
if (!esbuildInstalled) {
  run('npm', ['install', '--ignore-scripts', '--registry=https://registry.npmmirror.com'], coreDir)
}
run('npm', ['run', 'build'], coreDir)

if (!existsSync(generatedOut)) {
  console.error('[engineering-assets] FAILED to generate engineering-mcp-server.mjs')
  process.exit(1)
}
console.log('[engineering-assets] generated:', generatedOut)

// 2. 同步工程技能包（api.catalog.json 目录 + 明文技能模板）到 build/engineering-skills-bundle
const skillsSource = resolve(coreDir, 'skills')
const skillsOut = resolve(desktopRoot, 'build', 'engineering-skills-bundle')
rmSync(skillsOut, { recursive: true, force: true })
mkdirSync(skillsOut, { recursive: true })
if (existsSync(skillsSource)) cpSync(skillsSource, skillsOut, { recursive: true, force: true })
console.log('[engineering-assets] skills synced:', skillsOut)
