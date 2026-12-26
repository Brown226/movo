/**
 * MCP 客户端会话（Streamable HTTP）与 PID 端口推导。
 *
 * 基于 MOVO runtime-host 已内置的 `@modelcontextprotocol/sdk@1.31.0`：
 *   - `Client` (`@modelcontextprotocol/sdk/client/index.js`)
 *   - `StreamableHTTPClientTransport` (`@modelcontextprotocol/sdk/client/streamableHttp.js`)
 * 同时支持服务端返回 application/json 或 text/event-stream 响应（SDK 内部处理）。
 *
 * 连接失败统一返回中文错误文案（`openMcpSession`）或抛出可读错误（`HttpMcpSession`），
 * 不制造未捕获异常导致宿主退出。
 */

import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

import type { McpToolDescriptor } from "./injection.js";
import { findListeningPortsByPid, rankCandidatePorts } from "./port-lookup.js";

export interface McpSession {
  listTools(): Promise<McpToolDescriptor[]>;
  callTool(name: string, args: Record<string, unknown>, timeoutMs?: number): Promise<unknown>;
  close(): Promise<void>;
}

export interface McpSessionOptions {
  host: string;
  port: number;
  /** 端点路径，默认 `/mcp`。 */
  path?: string;
  /** 握手超时（毫秒）。 */
  timeoutMs?: number;
}

export interface ConnectSessionOptions {
  timeoutMs?: number;
}

const DEFAULT_HANDSHAKE_TIMEOUT_MS = 30_000;
const DEFAULT_CALL_TIMEOUT_MS = 300_000;
/** 探测候选端口时单次 MCP initialize 的短超时，避免非 MCP 端口卡死扫描。 */
export const DEFAULT_PROBE_TIMEOUT_MS = 3_000;
const MCP_PATH = "/mcp";
const DEFAULT_CLIENT_INFO = { name: "huashu-engineering-core", version: "0.1.0" };

/**
 * PKPM / SAUSG 系（构力系）软件的 MCP 端口推导公式：
 * 进程号 ≤ 65535 时直接用作端口；超过 65535 时取十进制字符串前 4 位转数字。
 */
export function pidToMcpPort(pid: number): number {
  if (!Number.isFinite(pid) || pid <= 0) return 0;
  const normalized = Math.floor(pid);
  if (normalized <= 65535) return normalized;
  return Number(String(normalized).slice(0, 4));
}

/** 最小 HTTP MCP 客户端会话封装。 */
export class HttpMcpSession implements McpSession {
  private client?: Client;
  private transport?: StreamableHTTPClientTransport;
  private endpoint?: string;

  /** 实例方法：连接到指定 streamable HTTP MCP URL。 */
  async connect(url: string, options: ConnectSessionOptions = {}): Promise<void> {
    const timeoutMs = options.timeoutMs ?? DEFAULT_HANDSHAKE_TIMEOUT_MS;
    const endpoint = new URL(url);
    const transport = new StreamableHTTPClientTransport(endpoint);
    const client = new Client(DEFAULT_CLIENT_INFO, { capabilities: {} });

    try {
      await withTimeout(client.connect(transport), timeoutMs, `连接 MCP ${endpoint.toString()}`);
    } catch (error) {
      await safeClose(transport);
      await safeCloseClient(client);
      throw new Error(`连接 ${endpoint.toString()} 失败：${messageOf(error)}`);
    }

    this.client = client;
    this.transport = transport;
    this.endpoint = endpoint.toString();
  }

  /** 静态工厂：连接成功返回会话实例，失败抛错。 */
  static async connect(url: string, options: ConnectSessionOptions = {}): Promise<HttpMcpSession> {
    const session = new HttpMcpSession();
    await session.connect(url, options);
    return session;
  }

  async listTools(): Promise<McpToolDescriptor[]> {
    const client = this.requireClient();
    const result = await client.listTools(undefined, { timeout: DEFAULT_HANDSHAKE_TIMEOUT_MS });
    return (result.tools ?? []).map(toDescriptor);
  }

  async callTool(name: string, args: Record<string, unknown>, timeoutMs?: number): Promise<unknown> {
    const client = this.requireClient();
    return await client.callTool(
      { name, arguments: args ?? {} },
      undefined,
      { timeout: timeoutMs ?? DEFAULT_CALL_TIMEOUT_MS },
    );
  }

  async close(): Promise<void> {
    if (this.client) await safeCloseClient(this.client);
    if (this.transport) await safeClose(this.transport);
    this.client = undefined;
    this.transport = undefined;
  }

  private requireClient(): Client {
    if (!this.client) {
      throw new Error("MCP 会话尚未连接，请先调用 connect(url)。");
    }
    return this.client;
  }
}

/**
 * 建立 MCP 会话（兼容 Reactor 的 `{ host, port, timeoutMs }` 入参，也支持 `{ url }`）。
 * 失败返回中文错误字符串而不是抛异常。
 */
export async function openMcpSession(
  options: McpSessionOptions | ({ url: string } & ConnectSessionOptions),
): Promise<McpSession | string> {
  const timeoutMs = options.timeoutMs ?? DEFAULT_HANDSHAKE_TIMEOUT_MS;
  const url =
    "url" in options && options.url
      ? options.url
      : `http://${(options as McpSessionOptions).host}:${(options as McpSessionOptions).port}${(options as McpSessionOptions).path ?? MCP_PATH}`;

  const session = new HttpMcpSession();
  try {
    await session.connect(url, { timeoutMs });
    return session;
  } catch (error) {
    await session.close().catch(() => undefined);
    return messageOf(error);
  }
}

/**
 * 对单个端口尝试真实 MCP `initialize` 握手（HTTP POST JSON-RPC）。
 * 用于端口候选逐个确认：普通 TCP 开放但非 MCP 的端口会被正确排除。
 */
export async function probeMcpInitialize(
  port: number,
  host = "127.0.0.1",
  timeoutMs = DEFAULT_PROBE_TIMEOUT_MS,
  path = MCP_PATH,
): Promise<boolean> {
  if (!Number.isInteger(port) || port <= 0 || port > 65535) return false;
  const url = `http://${host}:${port}${path.startsWith("/") ? path : `/${path}`}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), Math.max(100, timeoutMs));
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        accept: "application/json, text/event-stream",
      },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: `probe-${Date.now()}`,
        method: "initialize",
        params: {
          protocolVersion: "2024-11-05",
          capabilities: {},
          clientInfo: { name: "huashu-engineering-probe", version: "0.1.0" },
        },
      }),
      signal: controller.signal,
    });
    if (!response.ok) return false;
    const body = await response.text();
    return body.includes("protocolVersion") || body.includes('"result"');
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export interface PidMcpPortResolveOptions {
  host?: string;
  /** 单个候选端口 MCP initialize 探测超时，默认 3000ms。 */
  handshakeTimeoutMs?: number;
  /** 整体轮询等待上限（用于冷启动）；0 表示只探测一轮。 */
  waitTimeoutMs?: number;
  pollIntervalMs?: number;
  path?: string;
  /** 额外优先尝试的固定端口（如 PKPM-CAE 的 18889）。 */
  fixedPort?: number;
}

/**
 * 从进程 PID 解析可用 MCP 端口：
 *   1. 优先 PID 公式端口 `pidToMcpPort(pid)`（或显式 fixedPort）做 MCP initialize 探测；
 *   2. 探不通再走 TCP 监听端口反查（port-lookup），对候选端口逐个尝试 MCP initialize。
 */
export async function resolveMcpPortByPid(
  pid: number,
  options: PidMcpPortResolveOptions = {},
): Promise<number | undefined> {
  const host = options.host ?? "127.0.0.1";
  const handshakeTimeoutMs = options.handshakeTimeoutMs ?? DEFAULT_PROBE_TIMEOUT_MS;
  const waitTimeoutMs = options.waitTimeoutMs ?? 0;
  const pollIntervalMs = options.pollIntervalMs ?? 500;
  const deadline = Date.now() + Math.max(0, waitTimeoutMs);

  do {
    if (options.fixedPort !== undefined && (await probeMcpInitialize(options.fixedPort, host, handshakeTimeoutMs, options.path))) {
      return options.fixedPort;
    }

    const formulaPort = pidToMcpPort(pid);
    if (formulaPort > 0 && (await probeMcpInitialize(formulaPort, host, handshakeTimeoutMs, options.path))) {
      return formulaPort;
    }

    const listening = rankCandidatePorts(await findListeningPortsByPid(pid)).map((item) => item.port);
    for (const port of listening) {
      if (port === formulaPort || port === options.fixedPort) continue;
      if (await probeMcpInitialize(port, host, handshakeTimeoutMs, options.path)) return port;
    }

    if (Date.now() + pollIntervalMs >= deadline) break;
    await new Promise((resolve) => setTimeout(resolve, pollIntervalMs));
  } while (Date.now() < deadline);

  return undefined;
}

function toDescriptor(tool: {
  name: string;
  description?: string;
  inputSchema?: unknown;
  outputSchema?: unknown;
}): McpToolDescriptor {
  const descriptor: McpToolDescriptor = { name: tool.name };
  if (tool.description) descriptor.description = tool.description;
  if (tool.inputSchema && typeof tool.inputSchema === "object") {
    descriptor.inputSchema = tool.inputSchema as Record<string, unknown>;
  }
  if (tool.outputSchema && typeof tool.outputSchema === "object") {
    descriptor.outputSchema = tool.outputSchema as Record<string, unknown>;
  }
  return descriptor;
}

async function safeClose(transport: { close?: () => Promise<void> }): Promise<void> {
  try {
    await transport.close?.();
  } catch {
    // 忽略关闭异常
  }
}

async function safeCloseClient(client: { close?: () => Promise<void> }): Promise<void> {
  try {
    await client.close?.();
  } catch {
    // 忽略关闭异常
  }
}

function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`${label}超时（${ms}ms）`)), ms);
    promise.then(
      (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      (error: unknown) => {
        clearTimeout(timer);
        reject(error);
      },
    );
  });
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
