/**
 * 工程执行门面：连接目标软件 → 注入 API 函数桩与辅助函数 → 送 Python Worker 池执行。
 *
 * 增强点（相对 Reactor）：
 *   - `server` 可选：不带 `server` 时作为纯 Python 计算直接执行；
 *   - 支持共享外部 `PythonWorkerPool` 实例与 `pythonPath` 配置；
 *   - 结果透传 `worker_reset` / `workerPid` / `stderr` / `briefing` 与中文状态丢失说明；
 *   - 全部失败路径返回结构化结果，不抛异常。
 */

import { mkdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";

import type { ConnectResult, DiscoveryOverrides } from "../mcp-link/types.js";
import {
  getActiveLink,
  connectToServer,
  getConnectedServers,
  isServerConnected,
  listSupportedServers,
  setEngineeringPortResolver,
} from "../mcp-link/registry.js";
import type { EngineeringPortResolver } from "../mcp-link/registry.js";
import type { GeneratedFunction } from "../mcp-link/injection.js";
import type { FunctionSearchRequest, FunctionSearchResult, FunctionSearchAction } from "../mcp-link/function-search.js";
import type { McpSession } from "../mcp-link/session.js";
import { PythonWorkerPool } from "./python-pool.js";
import { renderEngineeringHelpers, renderInjectionPreamble, renderInjectionStubs } from "./inject-stubs.js";
import { bridgeDirName, renderHostBridge, startHostBridge } from "./host-bridge.js";
import type { PythonRunResult, PythonWorkerOptions } from "./types.js";

export interface EngineeringRunRequest {
  /** 目标软件 server name；缺省表示纯 Python 执行。 */
  server?: string;
  code: string;
  connect?: DiscoveryOverrides;
  /** 执行通道 key；缺省由 sessionId 与 server 组合。 */
  key?: string;
  sessionId?: string;
  timeoutMs?: number;
  cwd?: string;
}

export interface EngineeringRunResult {
  ok: boolean;
  stdout: string;
  stderr: string;
  error: string;
  injectedFunctions: string[];
  durationMs: number;
  elapsedMs: number;
  elapsed_ms: number;
  worker_reset: boolean;
  workerReset: boolean;
  workerPid?: number;
  note?: string;
  briefing: string;
  /** 是否连接并注入了目标软件。 */
  serverConnected?: boolean;
}

export interface EngineeringExecutorOptions extends PythonWorkerOptions {
  pool?: PythonWorkerPool;
}

export class EngineeringExecutor {
  private readonly pool: PythonWorkerPool;
  private readonly workDir?: string;

  constructor(options: EngineeringExecutorOptions = {}) {
    this.workDir = options.workDir;
    this.pool =
      options.pool ??
      new PythonWorkerPool({
        ...options,
        workDir: options.workDir,
      });
  }

  get workerPool(): PythonWorkerPool {
    return this.pool;
  }

  async connect(server: string, options: DiscoveryOverrides = {}): Promise<ConnectResult> {
    try {
      return await connectToServer(server, options);
    } catch (error) {
      return `连接 ${server} 异常：${error instanceof Error ? error.message : String(error)}`;
    }
  }

  isConnected(server: string): boolean {
    return isServerConnected(server);
  }

  supportedServers(): string[] {
    return listSupportedServers();
  }

  setPortResolver(resolver: EngineeringPortResolver | undefined): void {
    setEngineeringPortResolver(resolver);
  }

  functions(server: string): GeneratedFunction[] {
    return getActiveLink(server)?.functionSignatures() ?? [];
  }

  briefing(server: string): string {
    return getActiveLink(server)?.briefing() ?? "";
  }

  searchFunctions(server: string, request: FunctionSearchRequest): FunctionSearchResult {
    const link = getActiveLink(server);
    if (!link) {
      return { ok: false, text: `尚未连接 ${server}，请先调用 connect_engineering_software。` };
    }
    return link.searchFunctions(request);
  }

  async run(request: EngineeringRunRequest): Promise<EngineeringRunResult> {
    const server = request.server?.trim();
    const sessionId = request.sessionId?.trim() || "default";
    const key = request.key ?? `${sessionId}:${server || "default"}`;

    if (!server) {
      const result = await this.pool.run({
        code: request.code,
        key,
        timeoutMs: request.timeoutMs,
        cwd: request.cwd,
      });
      return toRunResult(result, [], "");
    }

    const connected = await this.connect(server, request.connect ?? {});
    if (connected !== true) {
      return {
        ok: false,
        stdout: "",
        stderr: "",
        error: `未能连接 ${server}：${connected}\n（若只想运行纯 Python 计算，可不传 server 参数。）`,
        injectedFunctions: [],
        durationMs: 0,
        elapsedMs: 0,
        elapsed_ms: 0,
        worker_reset: false,
        workerReset: false,
        briefing: "",
        serverConnected: false,
      };
    }

    const functions = this.functions(server);
    const preamble = renderInjectionPreamble(functions);
    const stubs = renderInjectionStubs(functions);
    const helpers = renderEngineeringHelpers(server, this.workDir);

    const bridgeDir = bridgeDirName(tmpdir(), key);
    await mkdir(bridgeDir, { recursive: true }).catch(() => undefined);
    const bridgeCode = renderHostBridge(bridgeDir);
    const stopBridge = startHostBridge(bridgeDir, {
      mcpTool: async (name, args) => {
        const link = getActiveLink(server) as { currentSession?: () => McpSession | undefined } | undefined;
        const session = link?.currentSession?.();
        if (!session) {
          throw new Error(
            `${server} 没有 MCP HTTP 会话（可能为 COM 系软件或已断开）。` +
              "COM 系软件请用 Python COM/pywin32 方式调用，或重新调用 connect_engineering_software。",
          );
        }
        return session.callTool(name, args);
      },
      engineering: (op, payload) => this.handleEngineeringOp(op, payload),
    });

    const composed = [bridgeCode, preamble, helpers, stubs, request.code].filter(Boolean).join("\n\n");

    try {
      const result = await this.pool.run({
        code: composed,
        key,
        timeoutMs: request.timeoutMs,
        cwd: request.cwd,
      });
      return {
        ...toRunResult(result, functions.map((fn) => fn.name), this.briefing(server)),
        serverConnected: true,
      };
    } finally {
      stopBridge();
      await rm(bridgeDir, { recursive: true, force: true }).catch(() => undefined);
    }
  }

  interrupt(key: string): void {
    this.pool.killWorker(key);
  }

  getConnectedServers(): string[] {
    return getConnectedServers();
  }

  private async handleEngineeringOp(op: string, payload: Record<string, unknown>): Promise<unknown> {
    const readString = (value: unknown): string | undefined =>
      typeof value === "string" && value.trim() ? value.trim() : undefined;

    switch (op) {
      case "connect": {
        const server = readString(payload.server);
        if (!server) throw new Error("connect 需要 server 参数。");
        const result = await connectToServer(server, {
          workDir: readString(payload.workDir),
          projectPath: readString(payload.cmdArgs),
        });
        if (result !== true) throw new Error(result);
        return true;
      }
      case "is_connected": {
        const server = readString(payload.server);
        if (!server) throw new Error("is_connected 需要 server 参数。");
        return isServerConnected(server);
      }
      case "list_connected":
        return getConnectedServers();
      case "function_search": {
        const server = readString(payload.server);
        if (!server) throw new Error("function_search 需要 server 参数。");
        const action = readString(payload.action) as FunctionSearchAction | undefined;
        if (!action) throw new Error("function_search 需要 action（GetType / GetName / GetDescription / GetClass）。");
        const result = this.searchFunctions(server, {
          action,
          funcType: readString(payload.funcType),
          funcNames: Array.isArray(payload.funcNames)
            ? payload.funcNames.filter((item): item is string => typeof item === "string")
            : undefined,
        });
        if (!result.ok) throw new Error(result.text);
        return result.text;
      }
      default:
        throw new Error(`未知的工程操作：${op}`);
    }
  }

  async dispose(): Promise<void> {
    await this.pool.dispose();
  }
}

function toRunResult(result: PythonRunResult, injectedFunctions: string[], briefing: string): EngineeringRunResult {
  return {
    ok: result.ok,
    stdout: result.stdout,
    stderr: result.stderr,
    error: result.error,
    injectedFunctions,
    durationMs: result.durationMs,
    elapsedMs: result.elapsedMs,
    elapsed_ms: result.elapsed_ms,
    worker_reset: result.worker_reset,
    workerReset: result.worker_reset,
    ...(result.workerPid !== undefined ? { workerPid: result.workerPid } : {}),
    ...(result.note ? { note: result.note } : {}),
    briefing,
  };
}
