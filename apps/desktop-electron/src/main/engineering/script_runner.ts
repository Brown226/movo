import { spawn, type ChildProcess } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { findPythonExecutable } from './python_runtime'

export interface ScriptRunHandle {
  runId: string
  cancel: () => void
}

export interface ScriptRunnerSink {
  onEvent: (event: { runId: string; type: 'stdout' | 'stderr' | 'exit'; data?: string; exitCode?: number | null; error?: string }) => void
}

/**
 * 用于脚本编辑器“本地试跑”的轻量单进程执行器（纯预览验证用，非模型常驻会话池）。
 * 工作目录默认使用脚本存储目录；禁止并发超过 2 个；超时强制结束；主进程退出可统一 cancelAll。
 */
export class EngineeringScriptRunner {
  private readonly running = new Map<string, ChildProcess>()

  constructor(private readonly getPythonDir: () => string | null, private readonly defaultCwd: string) {}

  start(input: { code: string; cwd?: string; timeoutMs?: number }, sink: ScriptRunnerSink): { runId: string } {
    if (this.running.size >= 2) throw new Error('本地试跑最多同时执行 2 个脚本，请先停止其中一个')
    const code = String(input.code || '').slice(0, 256 * 1024)
    if (!code.trim()) throw new Error('脚本内容为空')

    const pythonExe = findPythonExecutable(this.getPythonDir())
    if (!pythonExe) throw new Error('内置 Python 运行时未就绪，无法本地试跑脚本')

    const runId = `run-${randomBytes(6).toString('hex')}`
    const timeoutMs = Math.min(Math.max(Number(input.timeoutMs) || 120_000, 5_000), 600_000)
    const child = spawn(pythonExe, ['-I', '-B', '-X', 'utf8', '-u', '-c', code], {
      windowsHide: true,
      cwd: input.cwd || this.defaultCwd,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8', PYTHONDONTWRITEBYTECODE: '1' },
    })
    this.running.set(runId, child)

    let done = false
    let timer: ReturnType<typeof setTimeout>
    const finish = (codeNum: number | null, errorText?: string) => {
      if (done) return
      done = true
      clearTimeout(timer)
      this.running.delete(runId)
      sink.onEvent({ runId, type: 'exit', exitCode: codeNum, error: errorText })
    }

    timer = setTimeout(() => {
      try { child.kill('SIGKILL') } catch {}
      finish(null, `脚本运行超时（${Math.round(timeoutMs / 1000)} 秒），已强制终止`)
    }, timeoutMs)

    child.stdout?.setEncoding('utf8')
    child.stderr?.setEncoding('utf8')
    child.stdout?.on('data', (text: string) => sink.onEvent({ runId, type: 'stdout', data: text.slice(0, 200_000) }))
    child.stderr?.on('data', (text: string) => sink.onEvent({ runId, type: 'stderr', data: text.slice(0, 100_000) }))
    child.on('error', (err: Error) => finish(null, `启动 Python 失败：${err.message}`))
    child.on('exit', (codeNum: number | null) => finish(codeNum))

    return { runId }
  }

  cancel(runId: string): boolean {
    const child = this.running.get(runId)
    if (!child) return false
    try { child.kill('SIGKILL') } catch {}
    return true
  }

  cancelAll(): void {
    for (const id of [...this.running.keys()]) this.cancel(id)
  }
}
