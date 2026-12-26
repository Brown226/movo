/**
 * 工程内核共享类型（替代 Reactor 的 contract.ts 与 @zcode/shared 类型依赖）。
 */

export type { ConnectResult, DiscoveryOverrides, InjectionResult, McpCapabilitySnapshot } from "./mcp-link/types.js";

/** 本地 MCP stdio 客户端配置（替代 @zcode/shared 的 McpServerConfig）。 */
export interface McpServerConfig {
  type: "stdio";
  command: string;
  args: string[];
  env: Record<string, string>;
  timeoutMs?: number;
}

/** 统一 JSON-RPC 错误码常量。 */
export const JSON_RPC_CODES = {
  PARSE_ERROR: -32700,
  INVALID_REQUEST: -32600,
  METHOD_NOT_FOUND: -32601,
  INTERNAL_ERROR: -32603,
} as const;
