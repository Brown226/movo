/**
 * 把工程能力暴露为 MCP 服务（工具定义 + 调用转发，协议无关）。
 */

import type { EngineeringExecutor } from "./executor/engineering-executor.js";
import { ENGINEERING_TOOLS, invokeEngineeringTool } from "./tools.js";
import type { DangerLevel, PermissionMode } from "./permission/permission.js";

export interface McpToolDefinition {
  name: string;
  description: string;
  inputSchema: {
    type: "object";
    properties: Record<string, unknown>;
    required: string[];
  };
}

export interface McpToolResult {
  content: { type: "text"; text: string }[];
  isError?: boolean;
  needsConfirmation?: boolean;
  dangerLevel?: DangerLevel;
}

export interface EngineeringMcpOptions {
  executor: EngineeringExecutor;
  mode: PermissionMode;
  alwaysAllow?: ReadonlySet<string>;
  approved?: boolean;
}

export function listMcpTools(): McpToolDefinition[] {
  return ENGINEERING_TOOLS.map((tool) => {
    const properties: Record<string, unknown> = {};
    const required: string[] = [];
    for (const [name, param] of Object.entries(tool.parameters)) {
      properties[name] = {
        type: param.type,
        description: param.description,
        ...(param.items ? { items: param.items } : {}),
        ...(param.enum ? { enum: param.enum } : {}),
      };
      if (param.required) required.push(name);
    }
    return {
      name: tool.name,
      description: tool.description,
      inputSchema: { type: "object", properties, required },
    };
  });
}

export async function callMcpTool(
  name: string,
  args: Record<string, unknown>,
  options: EngineeringMcpOptions,
): Promise<McpToolResult> {
  try {
    const result = await invokeEngineeringTool(
      { name, args },
      {
        executor: options.executor,
        mode: options.mode,
        alwaysAllow: options.alwaysAllow,
        approved: options.approved,
      },
    );

    return {
      content: [{ type: "text", text: result.content }],
      ...(result.ok ? {} : { isError: true }),
      ...(result.needsConfirmation ? { needsConfirmation: true } : {}),
      ...(result.dangerLevel ? { dangerLevel: result.dangerLevel } : {}),
    };
  } catch (error) {
    return {
      content: [{ type: "text", text: `工具 ${name} 调用异常：${error instanceof Error ? error.message : String(error)}` }],
      isError: true,
    };
  }
}
