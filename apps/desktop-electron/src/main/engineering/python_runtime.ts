import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { resolve, join } from 'node:path'

export interface PythonRuntimeProbeResult {
  ok: boolean
  pythonDir: string
  pythonExecutable: string
  pythonVersion?: string
  detail: string
}

export interface PythonRuntimePaths {
  pythonDir: string | null
  pythonExecutable: string | null
}

/** 定位随包或本地开发的便携 Python 目录（要求 python.exe 实际存在）。 */
export function resolveBundledPythonDir(
  env: Record<string, string | undefined>,
  locations: { resourcesPath?: string; appPath?: string; repoRoot?: string },
): string | null {
  const explicit = (env.MOVO_PYTHON_RUNTIME_DIR || '').trim()
  const candidates: string[] = []
  if (explicit) candidates.push(resolve(explicit))
  if (locations.resourcesPath) candidates.push(join(locations.resourcesPath, 'python-runtime'))
  if (locations.appPath) candidates.push(join(locations.appPath, 'build', 'python-runtime'))
  if (locations.repoRoot) candidates.push(join(locations.repoRoot, 'apps', 'desktop-electron', 'build', 'python-runtime'))

  for (const dir of candidates) {
    if (existsSync(join(dir, 'python.exe'))) return dir
  }
  return null
}

export function findPythonExecutable(pythonDir: string | null): string | null {
  if (!pythonDir) return null
  const exe = join(pythonDir, 'python.exe')
  return existsSync(exe) ? exe : null
}

/**
 * 用隔离模式 (`-I -S -B`) 探针验证内置 Python 可执行与基本完整性（15 秒超时强杀）。
 */
export function probePythonRuntime(pythonDir: string | null, timeoutMs = 15_000): Promise<PythonRuntimeProbeResult> {
  const pythonExecutable = findPythonExecutable(pythonDir)
  if (!pythonDir || !pythonExecutable) {
    return Promise.resolve({
      ok: false,
      pythonDir: pythonDir || '',
      pythonExecutable: pythonExecutable || '',
      detail: '未找到随包内置的 Python 运行时（python.exe 不存在）',
    })
  }

  return new Promise((resolveProbe) => {
    const code = 'import sys; print("ENGINEERING_PYTHON_OK:" + sys.version.split()[0])'
    let child
    try {
      child = spawn(pythonExecutable, ['-I', '-S', '-B', '-c', code], {
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
        env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1' },
      })
    } catch (error) {
      resolveProbe({ ok: false, pythonDir, pythonExecutable, detail: String(error) })
      return
    }

    let stdout = ''
    let stderr = ''
    let settled = false
    const finish = (result: PythonRuntimeProbeResult) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      resolveProbe(result)
    }
    const timer = setTimeout(() => {
      try { child.kill('SIGKILL') } catch {}
      finish({ ok: false, pythonDir, pythonExecutable, detail: `Python 自检超时（${Math.round(timeoutMs / 1000)} 秒）` })
    }, timeoutMs)

    child.stdout?.on('data', (d: Buffer) => { stdout += d.toString('utf8').slice(0, 4000) })
    child.stderr?.on('data', (d: Buffer) => { stderr += d.toString('utf8').slice(0, 4000) })
    child.on('error', (err: Error) => {
      finish({ ok: false, pythonDir, pythonExecutable, detail: err.message })
    })
    child.on('close', (codeNum: number | null) => {
      const match = stdout.match(/ENGINEERING_PYTHON_OK:([0-9.]+)/)
      if (codeNum === 0 && match) {
        finish({ ok: true, pythonDir, pythonExecutable, pythonVersion: match[1], detail: `Python ${match[1]} 自检通过` })
      } else {
        const detail = (stderr || stdout || `退出码 ${codeNum}`).trim().slice(0, 300)
        finish({ ok: false, pythonDir, pythonExecutable, detail })
      }
    })
  })
}

/** 将内置 Python 路径注入当前进程环境，供本地 Runtime Host 及其子进程继承。 */
export function configurePythonRuntimeEnv(
  env: Record<string, string | undefined>,
  locations: { resourcesPath?: string; appPath?: string; repoRoot?: string },
): string | null {
  const dir = resolveBundledPythonDir(env, locations)
  if (dir) env.PYTHON_RUNTIME_DIR = dir
  return dir
}
