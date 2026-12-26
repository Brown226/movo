/**
 * 工程 Python Worker 池（加固版）。
 *
 * 相比 Reactor 原版的核心增强：
 *   1. 解释器路径：优先 `options.pythonPath` / `PYTHON_RUNTIME_DIR/python.exe`，找不到内置解释器明确报错；
 *      仅开发测试回退 `PYTHON_EXECUTABLE` 或系统 `python`。
 *   2. 启动参数 `-I -B -X utf8 -u -c BOOTSTRAP` + UTF-8 环境变量 + `windowsHide: true`。
 *   3. 纯标准库 BOOTSTRAP：
 *      - 父进程 PID 守护 daemon 线程（ctypes OpenProcess / GetExitCodeProcess，0.5s 轮询，父亡即 os._exit(0)）；
 *      - Windows Job Object（KILL_ON_JOB_CLOSE=0x2000）自托管，Python 退出时连坐回收孙进程；
 *      - stdin 读取独立线程，interrupt 通过 PyThreadState_SetAsyncExc 异步中断主线程脚本；
 *      - namespace 跨调用保留；SystemExit 被捕获拦截不杀 Worker（返回 ok=false 与中文说明）；
 *      - 结果走 `_REAL_STDOUT` + 哨兵前缀单行 JSON，256 KB 字符上限截断提示。
 *   4. 同 key 严格 FIFO 串行；全局最大活跃执行 Worker 默认 4，超出排队；空闲超时 LRU 自动回收。
 *   5. 超时先发 interrupt 等最多 5s（未响应或已中断均统一重置 Worker），返回 `worker_reset: true` 与中文提示。
 *   6. `dispose()` 优雅退出最多 3s 后 SIGKILL，Promise resolve 时保证所有子进程均已退出。
 */

import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";

import type { PythonWorkerOptions, PythonRunRequest, PythonRunResult } from "./types.js";

export const DEFAULT_TIMEOUT_MS = 300_000;
export const MAX_OUTPUT_CHARS = 256 * 1024;
export const READY_TIMEOUT_MS = 15_000;
export const DEFAULT_MAX_WORKERS = 4;
export const DEFAULT_IDLE_TIMEOUT_MS = 30 * 60 * 1_000;
export const DEFAULT_INTERRUPT_GRACE_MS = 5_000;
export const DEFAULT_DISPOSE_TIMEOUT_MS = 3_000;

export const RESULT_PREFIX = "\u0001ENG_RESULT\u0001";
export const TIMEOUT_RESET_MESSAGE =
  "执行超时或中断，Python 进程已重启，此前定义的变量和临时内存状态已丢失，请重新初始化必要数据后重试。";

/**
 * Worker 引导脚本（纯 Python 标准库）。
 *
 * 协议（stdin 每行一个 JSON）：
 *   { "id": ..., "type": "run", "code": "...", "cwd"?: "..." }
 *   { "id": ..., "type": "ping" }
 *   { "type": "interrupt" }
 *   { "type": "exit" }
 * stdout 只输出带 RESULT_PREFIX 哨兵的单行 JSON：
 *   { id, ok, stdout, stderr, elapsed_ms, error, worker_reset: false }
 */
export const BOOTSTRAP = String.raw`
import contextlib
import ctypes
import io
import json
import os
import queue
import sys
import threading
import time
import traceback

_REAL_STDOUT = sys.stdout
_REAL_STDIN = sys.stdin
try:
    _REAL_STDOUT.reconfigure(encoding="utf-8", errors="replace")
    _REAL_STDIN.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.dont_write_bytecode = True

_RESULT_PREFIX = ${JSON.stringify(RESULT_PREFIX)}
_MAX_CHARS = ${MAX_OUTPUT_CHARS}
_TRUNC_NOTICE = "\n[输出超过 256 KB 已截断，请分批打印或写入文件后分段读取]"
_PARENT_PID = int(os.environ.get("ENG_PARENT_PID", "0") or 0)
_JOB_HANDLE = None


def _setup_parent_watchdog():
    if _PARENT_PID <= 0:
        return

    def _watch():
        if os.name == "nt":
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_bool, ctypes.c_ulong]
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
            k32.GetExitCodeProcess.restype = ctypes.c_bool
            h = k32.OpenProcess(0x1000 | 0x0400, False, int(_PARENT_PID))
            if not h:
                os._exit(0)
            code = ctypes.c_ulong(0)
            while True:
                ok = k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
                if not ok or code.value != 259:  # STILL_ACTIVE
                    os._exit(0)
                time.sleep(0.5)
        else:
            while True:
                try:
                    os.kill(_PARENT_PID, 0)
                except ProcessLookupError:
                    os._exit(0)
                except Exception:
                    pass
                time.sleep(0.5)

    t = threading.Thread(target=_watch, name="eng-parent-watchdog", daemon=True)
    t.start()


def _setup_job_object():
    global _JOB_HANDLE
    if os.name != "nt":
        return
    try:
        k32 = ctypes.windll.kernel32

        class _BASIC_LIMIT(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class _IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                (name, ctypes.c_uint64)
                for name in (
                    "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                    "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
                )
            ]

        class _EXT_LIMIT(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _BASIC_LIMIT),
                ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        k32.CreateJobObjectW.restype = ctypes.c_void_p
        k32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
        k32.SetInformationJobObject.restype = ctypes.c_bool
        k32.GetCurrentProcess.argtypes = []
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k32.AssignProcessToJobObject.restype = ctypes.c_bool

        job = k32.CreateJobObjectW(None, None)
        if not job:
            return
        info = _EXT_LIMIT()
        info.BasicLimitInformation.LimitFlags |= 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(ctypes.c_void_p(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        # 外层父进程若已在不允许 breakaway 的 Job 中可能失败，包裹忽略不致命。
        ok = k32.AssignProcessToJobObject(ctypes.c_void_p(job), k32.GetCurrentProcess())
        # 常驻全局变量不关闭句柄，Python 退出时由内核连坐清理 Job 内孙进程。
        _JOB_HANDLE = job if ok else None
    except Exception:
        _JOB_HANDLE = None


class _CappedBuffer(io.StringIO):
    def __init__(self, limit):
        super().__init__()
        self._limit = limit
        self._size = 0
        self._dropped = 0

    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        room = self._limit - self._size
        if room <= 0:
            self._dropped += len(s)
            return len(s)
        chunk = s if len(s) <= room else s[:room]
        self._dropped += len(s) - len(chunk)
        self._size += len(chunk)
        super().write(chunk)
        return len(s)

    def dropped(self):
        return self._dropped


class _UserInterrupt(BaseException):
    pass


def _emit(payload):
    _REAL_STDOUT.write(_RESULT_PREFIX + json.dumps(payload, ensure_ascii=False) + "\n")
    _REAL_STDOUT.flush()


def _async_interrupt_main(main_tid):
    if not main_tid:
        return
    try:
        api = ctypes.pythonapi.PyThreadState_SetAsyncExc
        api.argtypes = [ctypes.c_ulong, ctypes.py_object]
        api.restype = ctypes.c_int
        res = api(ctypes.c_ulong(main_tid), ctypes.py_object(_UserInterrupt))
        if res > 1:
            api(ctypes.c_ulong(main_tid), None)
    except Exception:
        pass


def _dispatch_input_line(line, q, main_tid):
    if not line:
        return
    try:
        payload = json.loads(line)
    except ValueError:
        return
    mtype = payload.get("type", "run")
    if mtype == "exit":
        os._exit(0)
    if mtype == "interrupt":
        _async_interrupt_main(main_tid)
        return
    q.put(payload)

def _reader_loop(q, main_tid):
    # Windows 关键约束（已实测验证）：Node/libuv 在 Windows 上创建的 stdio 管道是 OVERLAPPED 命名管道，
    # 同步阻塞 ReadFile(..., NULL) 会挂死；而用 TextIO.readline()/os.read(0) 又会因 UCRT fd 0 锁在
    # import numpy 时与 Loader Lock 死锁。因此这里使用 PeekNamedPipe 非阻塞轮询 + 仅在已可读时 ReadFile。
    line_buf = b""
    if os.name == "nt":
        import msvcrt
        k32 = ctypes.windll.kernel32
        k32.PeekNamedPipe.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
        k32.PeekNamedPipe.restype = ctypes.c_bool
        k32.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
        k32.ReadFile.restype = ctypes.c_bool
        fd0_handle = msvcrt.get_osfhandle(0)
        chunk_buf = ctypes.create_string_buffer(65536)
        avail = ctypes.c_ulong(0)
        nread = ctypes.c_ulong(0)
        while True:
            avail.value = 0
            ok = k32.PeekNamedPipe(ctypes.c_void_p(fd0_handle), None, 0, None, ctypes.byref(avail), None)
            if not ok:
                os._exit(0)
            if avail.value > 0:
                nread.value = 0
                ok = k32.ReadFile(ctypes.c_void_p(fd0_handle), chunk_buf, 65536, ctypes.byref(nread), None)
                if not ok or nread.value == 0:
                    os._exit(0)
                line_buf += chunk_buf.raw[:nread.value]
                while b"\n" in line_buf:
                    raw_line, line_buf = line_buf.split(b"\n", 1)
                    _dispatch_input_line(raw_line.decode("utf-8", "replace").strip(), q, main_tid)
            else:
                time.sleep(0.02)
    else:
        while True:
            try:
                raw = os.read(0, 65536)
            except Exception:
                os._exit(0)
            if not raw:
                os._exit(0)
            line_buf += raw
            while b"\n" in line_buf:
                raw_line, line_buf = line_buf.split(b"\n", 1)
                _dispatch_input_line(raw_line.decode("utf-8", "replace").strip(), q, main_tid)

def _safe_exit(code=0):
    """替代 site 模块的 exit/quit，避免其关闭 sys.stdin 引发锁死；只抛 SystemExit。"""
    raise SystemExit(code)


def main():
    _setup_job_object()
    _setup_parent_watchdog()
    namespace = {"__name__": "__main__", "exit": _safe_exit, "quit": _safe_exit}
    q = queue.Queue()
    main_tid = threading.get_ident()
    reader = threading.Thread(target=_reader_loop, args=(q, main_tid), daemon=True)
    reader.start()

    while True:
        try:
            payload = q.get()
        except BaseException:
            continue

        mtype = payload.get("type", "run")
        req_id = payload.get("id")
        if mtype == "exit":
            os._exit(0)
        if mtype == "ping":
            _emit({
                "id": req_id, "type": "pong", "ok": True, "stdout": "", "stderr": "",
                "elapsed_ms": 0, "error": "", "worker_reset": False,
            })
            continue
        if mtype != "run":
            _emit({
                "id": req_id, "ok": False, "stdout": "", "stderr": "",
                "elapsed_ms": 0, "error": "未知请求类型：" + str(mtype), "worker_reset": False,
            })
            continue

        t0 = time.monotonic()
        out_buf = _CappedBuffer(_MAX_CHARS)
        err_buf = _CappedBuffer(_MAX_CHARS)
        ok = False
        err_text = ""
        try:
            cwd = payload.get("cwd")
            if isinstance(cwd, str) and cwd:
                os.chdir(cwd)
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                exec(compile(str(payload.get("code", "")), "<engineering>", "exec"), namespace)
            ok = True
        except SystemExit as exc:
            # 文档化策略：SystemExit 不杀常驻 Worker、不丢变量，转为普通失败结果返回。
            ok = False
            err_text = (
                "脚本调用了 exit()/sys.exit()（退出码 %s），已在 Worker 内拦截；"
                "Python 解释器与此前定义的变量仍然保留。" % (exc.code,)
            )
        except BaseException:
            ok = False
            err_text = traceback.format_exc()

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        text = out_buf.getvalue()
        if out_buf.dropped():
            text = text + _TRUNC_NOTICE + "（已省略 %d 字符）" % out_buf.dropped()
        _emit({
            "id": req_id,
            "ok": ok,
            "stdout": text,
            "stderr": err_buf.getvalue(),
            "elapsed_ms": elapsed_ms,
            "error": err_text,
            "worker_reset": False,
        })


if __name__ == "__main__":
    main()
`;

interface PendingCallback {
  (result: PythonRunResult): void;
}

interface WorkerHandle {
  key: string;
  child: ChildProcessWithoutNullStreams;
  pid?: number;
  terminating: boolean;
  exited: boolean;
  lastUsedAt: number;
  stdoutBuffer: string;
  stderr: string;
  pending: Map<string, PendingCallback>;
  exitPromise: Promise<void>;
  resolveExit: () => void;
}

interface ResolvedRunPayload {
  id: string;
  ok: boolean;
  stdout: string;
  stderr: string;
  elapsed_ms: number;
  error: string;
  worker_reset: boolean;
}

/**
 * 会话常驻 Python Worker 池。
 *
 * 同 key 严格串行（前一个 run 完成后才下发下一个）；不同 key 并行但全局同时执行任务数
 * 受 `maxWorkers`（默认 4）限制，超出 FIFO 排队。
 */
export class PythonWorkerPool {
  private readonly workers = new Map<string, WorkerHandle>();
  private readonly creating = new Map<string, Promise<WorkerHandle>>();
  private readonly activeHandles = new Set<WorkerHandle>();
  private readonly keyChains = new Map<string, Promise<unknown>>();

  private activeRuns = 0;
  private readonly slotWaiters: Array<() => void> = [];
  private readonly idleSweepTimer?: ReturnType<typeof setInterval>;
  private readonly maxWorkers: number;
  private readonly idleTimeoutMs: number;
  private readonly defaultTimeoutMs: number;
  private readonly interruptGraceMs: number;
  private readonly disposeTimeoutMs: number;
  private readonly readyTimeoutMs: number;

  private resolvedInterpreter?: string;
  private disposed = false;
  private disposePromise?: Promise<void>;
  private requestSeq = 0;

  constructor(private readonly options: PythonWorkerOptions = {}) {
    this.maxWorkers = Math.max(1, Math.floor(options.maxWorkers ?? DEFAULT_MAX_WORKERS));
    this.idleTimeoutMs = Math.max(50, options.idleTimeoutMs ?? DEFAULT_IDLE_TIMEOUT_MS);
    this.defaultTimeoutMs = options.defaultTimeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.interruptGraceMs = Math.max(0, options.interruptGraceMs ?? DEFAULT_INTERRUPT_GRACE_MS);
    this.disposeTimeoutMs = Math.max(100, options.disposeTimeoutMs ?? DEFAULT_DISPOSE_TIMEOUT_MS);
    this.readyTimeoutMs = options.readyTimeoutMs ?? READY_TIMEOUT_MS;

    const sweepMs = Math.min(60_000, Math.max(50, Math.floor(this.idleTimeoutMs / 3)));
    this.idleSweepTimer = setInterval(() => {
      this.reapIdleWorkers();
    }, sweepMs);
    // 定时器不阻止宿主自然退出。
    if (typeof (this.idleSweepTimer as { unref?: () => void }).unref === "function") {
      (this.idleSweepTimer as unknown as { unref: () => void }).unref();
    }
  }

  /** 提交一段 Python 代码执行；同 key 严格 FIFO 串行排队。 */
  run(request: PythonRunRequest): Promise<PythonRunResult>;
  run(key: string, code: string, timeoutMs?: number): Promise<PythonRunResult>;
  run(
    requestOrKey: PythonRunRequest | string,
    code?: string,
    timeoutMs?: number,
  ): Promise<PythonRunResult> {
    const request: PythonRunRequest =
      typeof requestOrKey === "string"
        ? { key: requestOrKey, code: code ?? "", timeoutMs }
        : requestOrKey;
    const key = request.key?.trim() || "default";

    if (this.disposed) {
      return Promise.resolve(failedResult(key, "Python Worker 池已释放（dispose 已调用），无法继续执行。"));
    }

    const prev = this.keyChains.get(key) ?? Promise.resolve();
    const next: Promise<PythonRunResult> = prev
      .catch(() => undefined)
      .then(() => this.executeRun(key, request));

    this.keyChains.set(key, next);
    const cleanupChain = () => {
      if (this.keyChains.get(key) === next) this.keyChains.delete(key);
    };
    void next.then(cleanupChain, cleanupChain);
    return next;
  }

  private async executeRun(key: string, request: PythonRunRequest): Promise<PythonRunResult> {
    if (this.disposed) {
      return failedResult(key, "Python Worker 池已释放（dispose 已调用），本次排队任务未执行。");
    }

    const gotSlot = await this.acquireSlot();
    if (!gotSlot || this.disposed) {
      return failedResult(key, "Python Worker 池已释放（dispose 已调用），本次排队任务未执行。");
    }

    let handle: WorkerHandle | undefined;
    try {
      try {
        handle = await this.acquireWorker(key);
      } catch (error) {
        return failedResult(key, messageOf(error));
      }

      if (this.disposed || handle.exited || handle.child.exitCode !== null || handle.terminating) {
        return failedResult(key, "Python Worker 池已释放或通道不可用，本次任务未执行。");
      }

      handle.lastUsedAt = Date.now();
      handle.stderr = "";
      const timeoutMs = request.timeoutMs ?? this.defaultTimeoutMs;
      return await this.dispatchRun(handle, request, timeoutMs);
    } finally {
      if (handle) handle.lastUsedAt = Date.now();
      this.releaseSlot();
    }
  }

  private dispatchRun(
    handle: WorkerHandle,
    request: PythonRunRequest,
    timeoutMs: number,
  ): Promise<PythonRunResult> {
    return new Promise<PythonRunResult>((resolve) => {
      const startedAt = Date.now();
      const runId = `run-${++this.requestSeq}-${Date.now().toString(36)}`;
      let settled = false;
      let timedOut = false;
      let timer: ReturnType<typeof setTimeout> | undefined;
      let graceTimer: ReturnType<typeof setTimeout> | undefined;

      const cleanup = () => {
        if (timer) clearTimeout(timer);
        if (graceTimer) clearTimeout(graceTimer);
        handle.pending.delete(runId);
      };

      const finish = (result: PythonRunResult) => {
        if (settled) return;
        settled = true;
        cleanup();
        resolve(result);
      };

      const resetAfterTimeout = async (partial?: PythonRunResult) => {
        if (settled) return;
        settled = true;
        cleanup();
        handle.terminating = true;
        if (this.workers.get(handle.key) === handle) {
          this.workers.delete(handle.key);
        }
        // 无论 interrupt 是否打断了脚本，超时后的 worker 都强杀重启，避免半截修改污染后续执行。
        await this.terminateHandle(handle, true);
        resolve({
          ok: false,
          stdout: partial?.stdout ?? "",
          stderr: partial?.stderr || handle.stderr.trim(),
          error: TIMEOUT_RESET_MESSAGE,
          durationMs: Date.now() - startedAt,
          elapsedMs: partial?.elapsed_ms ?? Date.now() - startedAt,
          elapsed_ms: partial?.elapsed_ms ?? Date.now() - startedAt,
          key: handle.key,
          worker_reset: true,
          workerReset: true,
          workerPid: handle.pid,
          note: TIMEOUT_RESET_MESSAGE,
        });
      };

      handle.pending.set(runId, (result) => {
        if (timedOut) {
          void resetAfterTimeout(result);
        } else {
          finish({
            ...result,
            durationMs: Date.now() - startedAt,
          });
        }
      });

      timer = setTimeout(() => {
        timedOut = true;
        // 1. 先发 interrupt 控制消息，给最多 interruptGraceMs（默认 5s）的响应窗口。
        try {
          handle.child.stdin.write(
            JSON.stringify({ id: `${runId}-interrupt`, type: "interrupt" }) + "\n",
          );
        } catch {
          // 写入失败说明进程管道已坏，直接强杀。
        }
        // 2. 到点未结束则 SIGKILL。
        graceTimer = setTimeout(() => {
          void resetAfterTimeout();
        }, this.interruptGraceMs);
      }, Math.max(1, timeoutMs));

      const payload: Record<string, unknown> = { id: runId, type: "run", code: request.code };
      if (request.cwd) payload.cwd = request.cwd;

      try {
        handle.child.stdin.write(JSON.stringify(payload) + "\n", (error?: Error | null) => {
          if (!error || settled) return;
          finish({
            ...failedResult(handle.key, `写入执行通道失败：${messageOf(error)}`),
            durationMs: Date.now() - startedAt,
            worker_reset: true,
            workerReset: true,
            workerPid: handle.pid,
          });
        });
      } catch (error) {
        finish(failedResult(handle.key, `写入执行通道异常：${messageOf(error)}`));
      }
    });
  }

  private async acquireWorker(key: string): Promise<WorkerHandle> {
    const existing = this.workers.get(key);
    if (
      existing &&
      !existing.terminating &&
      !existing.exited &&
      existing.child.exitCode === null
    ) {
      existing.lastUsedAt = Date.now();
      return existing;
    }

    const inFlight = this.creating.get(key);
    if (inFlight) return inFlight;

    const creation = this.createWorker(key);
    this.creating.set(key, creation);
    try {
      return await creation;
    } finally {
      if (this.creating.get(key) === creation) this.creating.delete(key);
    }
  }

  private async createWorker(key: string): Promise<WorkerHandle> {
    const interpreter = this.resolveInterpreter();

    const workDir = this.options.workDir || process.cwd();
    try {
      mkdirSync(workDir, { recursive: true });
    } catch {
      // cwd 创建失败时退回当前目录，spawn 仍有机会成功。
    }

    const child = spawn(
      interpreter,
      ["-I", "-B", "-X", "utf8", "-u", "-c", BOOTSTRAP],
      {
        windowsHide: true,
        stdio: ["pipe", "pipe", "pipe"],
        cwd: workDir,
        env: {
          ...process.env,
          PYTHONIOENCODING: "utf-8",
          PYTHONUTF8: "1",
          PYTHONDONTWRITEBYTECODE: "1",
          ENG_PARENT_PID: String(process.pid),
          ...(this.options.env ?? {}),
        },
      },
    );

    let resolveExit!: () => void;
    const exitPromise = new Promise<void>((resolve) => {
      resolveExit = resolve;
    });

    const handle: WorkerHandle = {
      key,
      child,
      pid: child.pid,
      terminating: false,
      exited: false,
      lastUsedAt: Date.now(),
      stdoutBuffer: "",
      stderr: "",
      pending: new Map(),
      exitPromise,
      resolveExit,
    };

    this.activeHandles.add(handle);
    this.workers.set(key, handle);
    this.attachHandlers(handle);

    try {
      await this.pingWorker(handle);
    } catch (error) {
      handle.terminating = true;
      if (this.workers.get(key) === handle) this.workers.delete(key);
      await this.terminateHandle(handle, true);
      throw error;
    }

    if (this.disposed) {
      handle.terminating = true;
      if (this.workers.get(key) === handle) this.workers.delete(key);
      await this.terminateHandle(handle, false);
      throw new Error("Python Worker 池正在释放，新创建的 Worker 已立即关闭。");
    }

    handle.lastUsedAt = Date.now();
    return handle;
  }

  private pingWorker(handle: WorkerHandle): Promise<void> {
    return new Promise<void>((resolve, reject) => {
      const pingId = `ping-${++this.requestSeq}`;
      const timer = setTimeout(() => {
        handle.pending.delete(pingId);
        reject(
          new Error(
            `Python Worker 启动握手超时（${this.readyTimeoutMs}ms，解释器：${this.resolvedInterpreter}）。` +
              (handle.stderr.trim() ? `\nstderr: ${handle.stderr.trim().slice(-1000)}` : ""),
          ),
        );
      }, this.readyTimeoutMs);

      handle.pending.set(pingId, (result) => {
        clearTimeout(timer);
        if (result.ok) resolve();
        else reject(new Error(result.error || "Python Worker 握手失败"));
      });

      handle.child.stdin.write(JSON.stringify({ id: pingId, type: "ping" }) + "\n", (error?: Error | null) => {
        if (!error) return;
        clearTimeout(timer);
        handle.pending.delete(pingId);
        reject(new Error(`无法写入 Python Worker 管道：${messageOf(error)}`));
      });
    });
  }

  private attachHandlers(handle: WorkerHandle): void {
    const { child } = handle;
    let spawnError: Error | undefined;

    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (chunk: string) => {
      handle.stdoutBuffer += chunk;
      // 防御非协议输出把行缓冲无限撑大。
      if (handle.stdoutBuffer.length > 4 * 1024 * 1024 && !handle.stdoutBuffer.includes("\n")) {
        handle.stdoutBuffer = handle.stdoutBuffer.slice(-64 * 1024);
      }
      let index = handle.stdoutBuffer.indexOf("\n");
      while (index >= 0) {
        const line = handle.stdoutBuffer.slice(0, index);
        handle.stdoutBuffer = handle.stdoutBuffer.slice(index + 1);
        this.consumeLine(handle, line);
        index = handle.stdoutBuffer.indexOf("\n");
      }
    });

    child.stderr.setEncoding("utf8");
    child.stderr.on("data", (chunk: string) => {
      const next = handle.stderr + chunk;
      handle.stderr = next.length > 65_536 ? next.slice(-32_768) : next;
    });

    child.on("error", (error: Error) => {
      spawnError = error;
    });

    // 以 exit 事件判定进程终止（不等 stdio 排空，避免孙进程继承管道句柄导致 dispose 卡住）。
    child.once("exit", (code: number | null, signal: string | null) => {
      handle.exited = true;
      this.activeHandles.delete(handle);
      if (this.workers.get(handle.key) === handle) {
        this.workers.delete(handle.key);
      }
      const tail = handle.stdoutBuffer.trim();
      if (tail) {
        handle.stdoutBuffer = "";
        this.consumeLine(handle, tail);
      }

      const pendingList = [...handle.pending.values()];
      handle.pending.clear();
      const baseError = spawnError
        ? `无法启动 Python 解释器（${this.resolvedInterpreter ?? "未解析"}）：${spawnError.message}`
        : `Python 进程已退出（code=${String(code)}, signal=${String(signal)}）。`;
      const stderrText = handle.stderr.trim();
      for (const cb of pendingList) {
        try {
          cb({
            ok: false,
            stdout: "",
            stderr: stderrText,
            error: stderrText && !spawnError ? `${baseError}\n${stderrText.slice(-2000)}` : baseError,
            durationMs: 0,
            elapsedMs: 0,
            elapsed_ms: 0,
            key: handle.key,
            worker_reset: true,
            workerReset: true,
            workerPid: handle.pid,
          });
        } catch {
          // 回调自身异常不影响其它等待者。
        }
      }
      handle.resolveExit();
    });
  }

  private consumeLine(handle: WorkerHandle, line: string): void {
    const trimmed = line.endsWith("\r") ? line.slice(0, -1) : line;
    if (!trimmed.startsWith(RESULT_PREFIX)) return;

    let payload: ResolvedRunPayload | undefined;
    try {
      const parsed = JSON.parse(trimmed.slice(RESULT_PREFIX.length)) as Record<string, unknown>;
      if (!parsed || typeof parsed !== "object") return;
      payload = {
        id: String(parsed.id ?? ""),
        ok: parsed.ok === true,
        stdout: typeof parsed.stdout === "string" ? parsed.stdout : "",
        stderr: typeof parsed.stderr === "string" ? parsed.stderr : "",
        elapsed_ms: typeof parsed.elapsed_ms === "number" ? parsed.elapsed_ms : 0,
        error: typeof parsed.error === "string" ? parsed.error : "",
        worker_reset: parsed.worker_reset === true,
      };
    } catch {
      return;
    }

    const cb = handle.pending.get(payload.id);
    if (!cb) return;
    handle.pending.delete(payload.id);

    const osStderr = handle.stderr.trim();
    cb({
      ok: payload.ok,
      stdout: payload.stdout,
      stderr: [payload.stderr, osStderr].filter(Boolean).join("\n"),
      error: payload.error,
      durationMs: payload.elapsed_ms,
      elapsedMs: payload.elapsed_ms,
      elapsed_ms: payload.elapsed_ms,
      key: handle.key,
      worker_reset: payload.worker_reset,
      workerReset: payload.worker_reset,
      workerPid: handle.pid,
    });
  }

  /**
   * 解析解释器路径：
   *   1. `options.pythonPath`（或旧别名 `interpreter`）——路径式入参不存在时明确报错；
   *   2. `options.pythonRuntimeDir` 或环境变量 `PYTHON_RUNTIME_DIR` 下的 `python.exe`（Windows），不存在明确报错；
   *   3. 仅开发测试回退 `process.env.PYTHON_EXECUTABLE || 'python'`。
   */
  resolveInterpreter(): string {
    if (this.resolvedInterpreter) return this.resolvedInterpreter;

    const explicit = (this.options.pythonPath || this.options.interpreter || "").trim();
    if (explicit) {
      if (looksLikePath(explicit) && !existsSync(explicit)) {
        throw new Error(
          `未找到指定的内置 Python 解释器：${explicit}。请检查 pythonPath 指向的 python.exe 是否存在，或修复便携运行时安装。`,
        );
      }
      this.resolvedInterpreter = explicit;
      return explicit;
    }

    const runtimeDir = (this.options.pythonRuntimeDir || process.env.PYTHON_RUNTIME_DIR || "").trim();
    if (runtimeDir) {
      const candidate = runtimeDirPythonPath(runtimeDir);
      if (!existsSync(candidate)) {
        throw new Error(
          `未找到内置 Python 运行时解释器：${candidate}（PYTHON_RUNTIME_DIR=${runtimeDir}）。请确认便携 Python 已安装完整。`,
        );
      }
      this.resolvedInterpreter = candidate;
      return candidate;
    }

    const fallback = (process.env.PYTHON_EXECUTABLE || "python").trim();
    this.resolvedInterpreter = fallback;
    return fallback;
  }

  private acquireSlot(): Promise<boolean> {
    if (this.disposed) return Promise.resolve(false);
    if (this.activeRuns < this.maxWorkers) {
      this.activeRuns += 1;
      return Promise.resolve(true);
    }
    return new Promise<boolean>((resolve) => {
      const waiter = () => {
        if (this.disposed) {
          resolve(false);
          return;
        }
        this.activeRuns += 1;
        resolve(true);
      };
      this.slotWaiters.push(waiter);
    });
  }

  private releaseSlot(): void {
    this.activeRuns = Math.max(0, this.activeRuns - 1);
    while (this.slotWaiters.length > 0) {
      const next = this.slotWaiters.shift()!;
      if (!this.disposed) {
        next();
        break;
      }
      next();
    }
  }

  /** 回收空闲超过 `idleTimeoutMs` 的 LRU Worker（由定时器或测试手动调用）。 */
  reapIdleWorkers(now = Date.now()): number {
    if (this.disposed) return 0;
    let reaped = 0;
    for (const [key, handle] of [...this.workers.entries()]) {
      if (handle.terminating || handle.exited || handle.child.exitCode !== null) {
        if (this.workers.get(key) === handle) this.workers.delete(key);
        continue;
      }
      if (handle.pending.size > 0) continue;
      if (now - handle.lastUsedAt >= this.idleTimeoutMs) {
        handle.terminating = true;
        if (this.workers.get(key) === handle) this.workers.delete(key);
        void this.terminateHandle(handle, false);
        reaped += 1;
      }
    }
    return reaped;
  }

  /** 当前存活的 Python Worker 进程 PID 列表。 */
  listWorkerPids(): number[] {
    return [...this.activeHandles]
      .filter((h) => !h.exited && h.child.exitCode === null && h.child.pid !== undefined)
      .map((h) => h.child.pid as number);
  }

  /** 终止指定 key 的 Worker（立即强杀）。 */
  killWorker(key: string): void {
    const handle = this.workers.get(key);
    if (!handle) return;
    this.workers.delete(key);
    handle.terminating = true;
    for (const cb of [...handle.pending.values()]) {
      try {
        cb(failedResult(key, "执行已被外部中断终止。"));
      } catch {
        // 忽略回调异常
      }
    }
    handle.pending.clear();
    void this.terminateHandle(handle, true);
  }

  killAll(): void {
    for (const key of [...this.workers.keys()]) this.killWorker(key);
  }

  /** 优雅终止单个 handle：发 exit + 关闭 stdin，超时后 SIGKILL。 */
  private async terminateHandle(handle: WorkerHandle, force: boolean): Promise<void> {
    if (handle.exited || handle.child.exitCode !== null) {
      await handle.exitPromise;
      return;
    }

    if (force) {
      this.killProcess(handle);
    } else {
      try {
        handle.child.stdin.write(JSON.stringify({ id: "exit", type: "exit" }) + "\n");
        handle.child.stdin.end();
      } catch {
        // 管道已关闭则忽略
      }
    }

    let timer: ReturnType<typeof setTimeout> | undefined;
    const grace = force ? 2_000 : Math.min(this.disposeTimeoutMs, 3_000);
    await Promise.race([
      handle.exitPromise,
      new Promise<void>((resolve) => {
        timer = setTimeout(() => {
          if (!handle.exited && handle.child.exitCode === null) this.killProcess(handle);
          resolve();
        }, grace);
      }),
    ]);
    if (timer) clearTimeout(timer);

    if (!handle.exited && handle.child.exitCode === null) {
      await Promise.race([
        handle.exitPromise,
        new Promise<void>((resolve) => {
          setTimeout(resolve, 2_000);
        }),
      ]);
    }
  }

  private killProcess(handle: WorkerHandle): void {
    try {
      if (handle.child.exitCode === null && !handle.exited) {
        handle.child.kill("SIGKILL");
      }
    } catch {
      // 进程已退出
    }
  }

  /** 释放全部 Worker：优雅退出最多 3 秒后强制 SIGKILL，Promise resolve 时所有子进程已退出。 */
  dispose(): Promise<void> {
    if (this.disposePromise) return this.disposePromise;
    this.disposed = true;

    if (this.idleSweepTimer) clearInterval(this.idleSweepTimer);
    while (this.slotWaiters.length > 0) {
      this.slotWaiters.shift()!();
    }

    this.disposePromise = (async () => {
      // 先终止正在握手中但尚未进 workers 表的创建流程。
      const inFlightCreations = [...this.creating.values()];
      await Promise.allSettled(inFlightCreations).then((settled) => {
        for (const item of settled) {
          if (item.status === "fulfilled") {
            item.value.terminating = true;
          }
        }
      });

      const handles = [...this.activeHandles];
      this.workers.clear();

      // 先唤醒所有正在等待的 run，使调用方不悬挂。
      for (const handle of handles) {
        if (handle.exited || handle.child.exitCode !== null) continue;
        const pendingCbs = [...handle.pending.values()];
        handle.pending.clear();
        for (const cb of pendingCbs) {
          try {
            cb({
              ...failedResult(handle.key, "Python Worker 池正在释放（dispose），本次执行已终止。"),
              worker_reset: true,
              workerReset: true,
              workerPid: handle.pid,
            });
          } catch {
            // 忽略回调异常
          }
        }
        try {
          handle.child.stdin.write(JSON.stringify({ id: "dispose", type: "exit" }) + "\n");
          handle.child.stdin.end();
        } catch {
          // 管道已关闭则忽略
        }
      }

      // 最多等待 disposeTimeoutMs（默认 3 秒），未退出统一 SIGKILL。
      let forceTimer: ReturnType<typeof setTimeout> | undefined;
      await Promise.race([
        Promise.all(handles.map((h) => h.exitPromise)).then(() => undefined),
        new Promise<void>((resolve) => {
          forceTimer = setTimeout(resolve, this.disposeTimeoutMs);
        }),
      ]);
      if (forceTimer) clearTimeout(forceTimer);

      const remaining = handles.filter((h) => !h.exited && h.child.exitCode === null);
      for (const handle of remaining) this.killProcess(handle);

      if (remaining.length > 0) {
        await Promise.race([
          Promise.all(remaining.map((h) => h.exitPromise)).then(() => undefined),
          new Promise<void>((resolve) => {
            setTimeout(resolve, 3_000);
          }),
        ]);
      }
      this.activeHandles.clear();
    })();

    return this.disposePromise;
  }
}

function runtimeDirPythonPath(runtimeDir: string): string {
  if (process.platform === "win32") return join(runtimeDir, "python.exe");
  const direct = join(runtimeDir, "python.exe");
  if (existsSync(direct)) return direct;
  return join(runtimeDir, "bin", "python3");
}

function looksLikePath(value: string): boolean {
  return value.includes("/") || value.includes("\\") || value.toLowerCase().endsWith(".exe");
}

function failedResult(key: string, error: string): PythonRunResult {
  return {
    ok: false,
    stdout: "",
    stderr: "",
    error,
    durationMs: 0,
    elapsedMs: 0,
    elapsed_ms: 0,
    key,
    worker_reset: false,
    workerReset: false,
  };
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
