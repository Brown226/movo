/**
 * Python 执行器的共享类型（加固版）。
 */

/** 单次 Python 执行的请求。 */
export interface PythonRunRequest {
  /** 要执行的 Python 代码。 */
  code: string;
  /** 执行通道 key，同 key 复用同一 worker 并严格 FIFO 串行；缺省为 default。 */
  key?: string;
  /** 本次超时（毫秒），缺省 300000ms。 */
  timeoutMs?: number;
  /** 本次执行切换的工作目录（可选）。 */
  cwd?: string;
}

/** 单次执行的结果。所有失败路径都转成结果结构返回，不抛异常。 */
export interface PythonRunResult {
  ok: boolean;
  /** 代码里 print 出来的内容（已合并多行、截断保护）。 */
  stdout: string;
  /** 脚本 stderr 缓冲与进程 stderr 诊断信息。 */
  stderr: string;
  /** 失败原因或超时提示；ok 为 true 时为空串。 */
  error: string;
  /** 宿主侧墙钟耗时（毫秒）。 */
  durationMs: number;
  /** Worker 内部执行耗时（毫秒）别名，便于兼容不同命名习惯。 */
  elapsedMs: number;
  elapsed_ms: number;
  /** 实际使用的执行通道 key。 */
  key: string;
  /** 本次执行是否导致 Worker 被重置（进程重启，内存变量丢失）。 */
  worker_reset: boolean;
  /** `worker_reset` 的 camelCase 别名。 */
  workerReset: boolean;
  /** 本次执行所在（或执行前所在）的 Python 进程 PID。 */
  workerPid?: number;
  /** 额外说明（如超时状态丢失提示）。 */
  note?: string;
}

/** worker 池的构造选项。 */
export interface PythonWorkerOptions {
  /** 首选内置 Python 解释器绝对路径（如 `<runtime>/python.exe`）。 */
  pythonPath?: string;
  /** 兼容 Reactor 旧字段：显式解释器路径，优先级次于 `pythonPath`。 */
  interpreter?: string;
  /** 便携 Python 运行时目录（也可用环境变量 `PYTHON_RUNTIME_DIR`），其下应有 `python.exe`。 */
  pythonRuntimeDir?: string;
  /** 工作目录，作为 worker 进程的初始 cwd。 */
  workDir?: string;
  /** 追加到子进程的环境变量。 */
  env?: Record<string, string>;
  /** 全局最大同时执行任务的活跃 worker 数，默认 4。 */
  maxWorkers?: number;
  /** 空闲 worker 自动回收阈值（毫秒），默认 30 分钟（1_800_000）。 */
  idleTimeoutMs?: number;
  /** 默认单次执行超时（毫秒），默认 300_000。 */
  defaultTimeoutMs?: number;
  /** 超时后发送 interrupt 到强杀的优雅等待窗口（毫秒），默认 5_000。 */
  interruptGraceMs?: number;
  /** dispose 优雅退出等待窗口（毫秒），默认 3_000。 */
  disposeTimeoutMs?: number;
  /** worker 启动握手（ping）超时（毫秒），默认 15_000。 */
  readyTimeoutMs?: number;
}
