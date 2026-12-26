import { execFile } from 'node:child_process'
import { existsSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { probePythonRuntime } from './python_runtime'

export interface SoftwareCheckItem {
  id: string
  label: string
  installed: boolean
  running: boolean
  pids: number[]
  channel: 'http-mcp' | 'com' | 'office-ooxml'
  bridge: string
  note: string
}

export interface EngineeringDiagnosticsReport {
  checkedAt: string
  python: {
    configuredDir: string | null
    ok: boolean
    pythonVersion?: string
    detail: string
  }
  software: SoftwareCheckItem[]
}

const TARGET_SOFTWARE: Array<{
  id: string
  label: string
  exes: string[]
  channel: SoftwareCheckItem['channel']
  bridge: string
}> = [
  { id: 'pkpm', label: 'PKPM 结构设计本体', exes: ['pkpmmain.exe', 'pkpm.exe'], channel: 'http-mcp', bridge: '本机 HTTP MCP（PID 公式端口 + 握手确认）' },
  { id: 'pkpm-sts', label: 'PKPM STS 钢/混凝土结构模块', exes: ['pkpmmain.exe'], channel: 'http-mcp', bridge: '附着已运行的 STS 模块进程（attachOnly）' },
  { id: 'autocad', label: 'AutoCAD', exes: ['acad.exe'], channel: 'com', bridge: 'COM (pyautocad) + 本机脚本' },
  { id: 'wps-office', label: 'WPS Office（文字/表格/演示）', exes: ['wps.exe', 'et.exe', 'wpp.exe'], channel: 'office-ooxml', bridge: 'OOXML 直读写（无需启动进程）' },
  { id: 'ms-office', label: 'Microsoft Office', exes: ['winword.exe', 'excel.exe', 'powerpnt.exe'], channel: 'office-ooxml', bridge: 'OOXML 直读写 / COM 辅助' },
]

function listProcessPidsByExe(): Promise<Map<string, number[]>> {
  return new Promise((resolveList) => {
    execFile('tasklist', ['/FO', 'CSV', '/NH'], { windowsHide: true, timeout: 6_000, maxBuffer: 4 * 1024 * 1024 }, (err, stdout) => {
      const map = new Map<string, number[]>()
      if (err || !stdout) return resolveList(map)
      for (const line of String(stdout).split(/\r?\n/)) {
        const m = line.match(/^"([^"]+)","(\d+)"/)
        if (!m) continue
        const name = m[1].toLowerCase()
        const pid = Number(m[2])
        const arr = map.get(name) || []
        arr.push(pid)
        map.set(name, arr)
      }
      resolveList(map)
    })
  })
}

function hasAutocadInstalled(env: NodeJS.ProcessEnv): boolean {
  const programFiles = [env.ProgramFiles, env['ProgramFiles(x86)']].filter(Boolean) as string[]
  for (const base of programFiles) {
    const autodeskRoot = join(base, 'Autodesk')
    if (!existsSync(autodeskRoot)) continue
    try {
      for (const dir of readdirSync(autodeskRoot)) {
        if (existsSync(join(autodeskRoot, dir, 'acad.exe'))) return true
      }
    } catch {}
  }
  return false
}

export async function collectEngineeringDiagnostics(
  pythonRuntimeDir: string | null,
  env: NodeJS.ProcessEnv = process.env,
): Promise<EngineeringDiagnosticsReport> {
  const [procMap, pythonProbe] = await Promise.all([
    listProcessPidsByExe(),
    probePythonRuntime(pythonRuntimeDir),
  ])

  const wpsLocal = env.LOCALAPPDATA ? join(env.LOCALAPPDATA, 'Kingsoft', 'WPS Office') : ''
  const wpsInstalled = Boolean(wpsLocal && existsSync(wpsLocal)) || [...procMap.keys()].some(k => k === 'wps.exe' || k === 'et.exe' || k === 'wpp.exe')

  const software: SoftwareCheckItem[] = TARGET_SOFTWARE.map(item => {
    let pids: number[] = []
    for (const exe of item.exes) {
      const found = procMap.get(exe)
      if (found) pids = [...pids, ...found]
    }
    let installed = pids.length > 0
    if (item.id === 'autocad' && !installed) installed = hasAutocadInstalled(env)
    if (item.id === 'wps-office') installed = installed || wpsInstalled
    if (item.id === 'ms-office') {
      for (const base of [env.ProgramFiles, env['ProgramFiles(x86)']]) {
        if (base && (existsSync(join(base, 'Microsoft Office')) || existsSync(join(base, 'Microsoft Office root')))) installed = true
      }
    }
    const running = pids.length > 0
    const note = installed
      ? (running ? `进程运行中（PID: ${pids.join(', ')}）` : '本机已检测到安装痕迹，当前未运行')
      : '未在本机检测到该软件（未安装属正常状态，不影响其他工具使用）'
    return { id: item.id, label: item.label, installed, running, pids, channel: item.channel, bridge: item.bridge, note }
  })

  return {
    checkedAt: new Date().toISOString(),
    python: {
      configuredDir: pythonRuntimeDir,
      ok: pythonProbe.ok,
      pythonVersion: pythonProbe.pythonVersion,
      detail: pythonProbe.detail,
    },
    software,
  }
}
