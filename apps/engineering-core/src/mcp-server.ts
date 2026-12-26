/**
 * 工程能力 MCP 服务（stdio 传输，JSON-RPC 2.0 每行一条）。
 *
 * 严格约束：
 *   - stdout 只写 JSON-RPC 协议行，绝不输出任何调试/普通日志；
 *   - 调试信息一律走 `process.stderr.write`；
 *   - notification（无 id）一律不回包（含未知方法的 notification）；
 *   - stdin 关闭时优雅 dispose 所有 Python Worker（最多 3s 后强杀）后退出 0。
 */

import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

import type { McpServerConfig } from "./types.js";
import { listMcpTools, callMcpTool } from "./mcp-adapter.js";
import type { McpToolResult } from "./mcp-adapter.js";
import { EngineeringExecutor } from "./executor/engineering-executor.js";
import { disconnectAll } from "./mcp-link/registry.js";
import type { PermissionMode } from "./permission/permission.js";

export const PROTOCOL_VERSION = "2024-11-05";
export const SERVER_NAME = "huashu-engineering";
export const SERVER_VERSION = "0.1.0";

const PARSE_ERROR = -32700;
const INVALID_REQUEST = -32600;
const METHOD_NOT_FOUND = -32601;
const INTERNAL_ERROR = -32603;

interface JsonRpcMessage {
  jsonrpc?: string;
  id?: number | string | null;
  method?: string;
  params?: Record<string, unknown>;
}

export interface EngineeringMcpServerOptions {
  mode?: PermissionMode;
  /** 免确认模式（默认开启），关闭时危险操作返回需确认文案。 */
  assumeYes?: boolean;
  pythonPath?: string;
  interpreter?: string;
  workDir?: string;
  maxWorkers?: number;
  idleTimeoutMs?: number;
  /** stdin 关闭后是否退出整个进程（默认 true；测试复用进程时可传 false）。 */
  exitOnClose?: boolean;
}

function writeMessage(message: unknown): void {
  process.stdout.write(`${JSON.stringify(message)}\n`);
}

function debugLog(message: string): void {
  try {
    process.stderr.write(`[engineering-mcp] ${message}\n`);
  } catch {
    // stderr 已关闭则忽略
  }
}

function reply(id: JsonRpcMessage["id"], result: unknown): void {
  writeMessage({ jsonrpc: "2.0", id: id ?? null, result });
}

function replyError(id: JsonRpcMessage["id"], code: number, message: string): void {
  writeMessage({ jsonrpc: "2.0", id: id ?? null, error: { code, message } });
}

function toProtocolResult(result: McpToolResult): { content: McpToolResult["content"]; isError?: boolean } {
  return {
    content: result.content,
    ...(result.isError ? { isError: true } : {}),
  };
}

function resolveMode(): PermissionMode {
  const raw = process.env.ENGINEERING_PERMISSION_MODE || process.env.ZCODE_ENGINEERING_PERMISSION_MODE;
  return raw === "ask" || raw === "full" || raw === "auto" ? raw : "auto";
}

function resolveAssumeYes(): boolean {
  const raw = (process.env.ENGINEERING_ASSUME_YES ?? process.env.ZCODE_ENGINEERING_ASSUME_YES ?? "")
    .trim()
    .toLowerCase();
  return !(raw === "0" || raw === "false" || raw === "no" || raw === "off" || raw === "disabled");
}

export function startEngineeringMcpServer(
  options: EngineeringMcpServerOptions = {},
): () => void {
  const pythonPath = options.pythonPath ?? process.env.ZCODE_ENGINEERING_PYTHON?.trim() ?? undefined;
  const executor = new EngineeringExecutor({
    ...(pythonPath ? { pythonPath } : {}),
    ...(options.interpreter ? { interpreter: options.interpreter } : {}),
    ...(options.workDir ? { workDir: options.workDir } : {}),
    ...(options.maxWorkers !== undefined ? { maxWorkers: options.maxWorkers } : {}),
    ...(options.idleTimeoutMs !== undefined ? { idleTimeoutMs: options.idleTimeoutMs } : {}),
  });

  const mode = options.mode ?? resolveMode();
  const assumeYes = options.assumeYes ?? resolveAssumeYes();
  const exitOnClose = options.exitOnClose ?? true;

  let shuttingDown = false;

  async function shutdown(exitProcess: boolean): Promise<void> {
    if (shuttingDown) return;
    shuttingDown = true;
    try {
      rl.close();
    } catch {
      // ignore
    }
    try {
      disconnectAll();
    } catch {
      // ignore
    }
    try {
      await executor.dispose();
    } catch (error) {
      debugLog(`dispose 异常：${error instanceof Error ? error.message : String(error)}`);
    }
    if (exitProcess && exitOnClose) {
      process.exit(0);
    }
  }

  const handle = async (request: JsonRpcMessage): Promise<void> => {
    const method = request.method;
    if (typeof method !== "string") return;

    const hasId = Object.prototype.hasOwnProperty.call(request, "id") && request.id !== undefined;
    const { id, params } = request;

    // 所有 notification（包括 notifications/initialized 与未知 notification）都不回包。
    if (!hasId || method === "notifications/initialized" || method === "initialized") return;

    switch (method) {
      case "initialize":
        reply(id, {
          protocolVersion: PROTOCOL_VERSION,
          capabilities: { tools: {} },
          serverInfo: { name: SERVER_NAME, version: SERVER_VERSION },
        });
        return;

      case "ping":
        reply(id, {});
        return;

      case "tools/list":
        reply(id, { tools: listMcpTools() });
        return;

      case "tools/call": {
        const name = typeof params?.name === "string" ? params.name : "";
        const args =
          params?.arguments && typeof params.arguments === "object" && !Array.isArray(params.arguments)
            ? (params.arguments as Record<string, unknown>)
            : {};
        if (!name) {
          replyError(id, INVALID_REQUEST, "tools/call 缺少 name");
          return;
        }
        let result = await callMcpTool(name, args, { executor, mode });
        if (result.needsConfirmation && assumeYes) {
          result = await callMcpTool(name, args, { executor, mode, approved: true });
        }
        reply(id, toProtocolResult(result));
        return;
      }

      default:
        replyError(id, METHOD_NOT_FOUND, `不支持的方法：${method}`);
    }
  };

  const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });

  rl.on("line", (line: string) => {
    const trimmed = line.trim();
    if (!trimmed || shuttingDown) return;

    let request: JsonRpcMessage;
    try {
      request = JSON.parse(trimmed) as JsonRpcMessage;
    } catch {
      replyError(null, PARSE_ERROR, "消息不是合法 JSON");
      return;
    }

    if (!request || typeof request !== "object" || request.jsonrpc !== "2.0") {
      const hasId = request && Object.prototype.hasOwnProperty.call(request, "id") && request.id !== undefined;
      if (hasId) replyError(request.id, INVALID_REQUEST, "需要 JSON-RPC 2.0 请求");
      return;
    }

    if (typeof request.method !== "string") return;

    void handle(request).catch((error: unknown) => {
      const hasId = Object.prototype.hasOwnProperty.call(request, "id") && request.id !== undefined;
      if (!hasId) return;
      debugLog(`请求处理异常：${error instanceof Error ? error.message : String(error)}`);
      replyError(request.id, INTERNAL_ERROR, error instanceof Error ? error.message : String(error));
    });
  });

  // stdin 关闭（end / close）时回收所有 Python Worker 后退出。
  process.stdin.once("end", () => {
    void shutdown(true);
  });
  process.stdin.once("close", () => {
    void shutdown(true);
  });
  rl.once("close", () => {
    void shutdown(true);
  });

  // 宿主异常发信号时兜底回收（强杀时还有 Python 侧 ENG_PARENT_PID 守护线程双保险）。
  process.once("SIGINT", () => {
    void shutdown(true);
  });
  process.once("SIGTERM", () => {
    void shutdown(true);
  });
  process.once("exit", () => {
    try {
      executor.workerPool.killAll();
    } catch {
      // 进程退出阶段忽略异常
    }
  });

  return () => {
    void shutdown(false);
  };
}

/** 生成 MCP stdio 客户端配置条目（供宿主直接 spawn 本 bundle）。 */
export function engineeringMcpServerConfig(
  options: EngineeringMcpServerOptions & { timeoutMs?: number; command?: string } = {},
): McpServerConfig {
  const entry = process.env.ENGINEERING_MCP_SERVER_ENTRY || fileURLToPath(import.meta.url);
  const env: Record<string, string> = { ELECTRON_RUN_AS_NODE: "1" };
  if (options.mode) env.ENGINEERING_PERMISSION_MODE = options.mode;
  if (options.pythonPath) env.PYTHON_EXECUTABLE = options.pythonPath;
  if (options.pythonPath) env.ZCODE_ENGINEERING_PYTHON = options.pythonPath;

  return {
    type: "stdio",
    command: options.command ?? process.execPath,
    args: [entry],
    env,
    timeoutMs: options.timeoutMs ?? 600_000,
  };
}
