/**
 * 工程能力对 Agent 暴露的工具集（移植并整理自 Reactor `agent-tools.ts`）。
 *
 * 工具清单（7 个粗粒度工具）：
 *   - list_engineering_software（无参）
 *   - connect_engineering_software
 *   - run_engineering_script（server 可选：纯 Python 直接执行；带 server 则按需注入 API）
 *   - search_engineering_functions
 *   - evaluate_engineering_evidence
 *   - run_verified_engineering_script
 *   - call_engineering_http_mcp（直连已连接 HTTP MCP 会话单步调用）
 */

import { decidePermission, describeDecision } from "./permission/permission.js";
import type { DangerLevel, PermissionMode } from "./permission/permission.js";
import type { EngineeringExecutor } from "./executor/engineering-executor.js";
import type { FunctionSearchAction } from "./mcp-link/function-search.js";
import { evaluateEvidence, describeVerdict, verifiedRun } from "./determinism/index.js";
import type { AcceptanceCriterion, AnalysisSpec } from "./determinism/index.js";
import { diagnose } from "./mcp-link/diagnostics.js";
import { getActiveLink, isServerConnected, listDesktopServerSpecs } from "./mcp-link/registry.js";
import type { McpSession } from "./mcp-link/session.js";

export interface EngineeringToolParam {
  type: string;
  required?: boolean;
  description: string;
  items?: Record<string, unknown>;
  enum?: string[];
}

export interface EngineeringTool {
  name: string;
  description: string;
  parameters: Record<string, EngineeringToolParam>;
  danger: DangerLevel | undefined;
}

export const ENGINEERING_TOOLS: EngineeringTool[] = [
  {
    name: "list_engineering_software",
    description:
      "列出本机支持连接的工程软件、安装情况、可用函数目录条数、当前连接状态与自检摘要（只读，不启动软件）。",
    parameters: {},
    danger: "safe",
  },
  {
    name: "connect_engineering_software",
    description:
      "连接本机已安装的工程软件并取得可用函数清单。同一软件重复连接是幂等的。" +
      "连接成功后返回简报，列出可用函数类别与数据结构。",
    parameters: {
      server: { type: "string", required: true, description: "软件标识，如 pkpmmcp、bimbase、sausgmcp、sap2000、etabs、autocad" },
      exePath: { type: "string", description: "显式指定可执行文件路径，缺省自动发现" },
      projectPath: { type: "string", description: "指定工程文件，仅本次连接有效" },
    },
    danger: "caution",
  },
  {
    name: "run_engineering_script",
    description:
      "执行 Python 脚本。不传 server 时作为纯 Python（文档计算、文件处理、数学计算）直接在常驻会话执行；" +
      "传 server 时先连接该软件并注入其 API 函数后执行。同一 sessionId 的变量跨调用保留，只有 print 的内容会返回。",
    parameters: {
      code: { type: "string", required: true, description: "Python 脚本" },
      server: { type: "string", description: "可选：目标软件标识（如 pkpmmcp、autocad）；纯 Python 执行请省略" },
      timeoutMs: { type: "number", description: "超时毫秒数，缺省 300 秒" },
      sessionId: { type: "string", description: "可选会话标识，缺省 default；与 server 组合决定复用的 Python 进程" },
      cwd: { type: "string", description: "可选：脚本执行工作目录" },
    },
    danger: "danger",
  },
  {
    name: "search_engineering_functions",
    description:
      "检索已连接软件提供的函数。四个动作：GetType 列类别、GetName 列某类全部函数、" +
      "GetDescription 查参数详情、GetClass 列数据结构。函数清单完整可穷尽，查不到就是不存在。",
    parameters: {
      server: { type: "string", required: true, description: "已连接的软件标识" },
      action: {
        type: "string",
        required: true,
        enum: ["GetType", "GetName", "GetDescription", "GetClass"],
        description: "GetType / GetName / GetDescription / GetClass",
      },
      funcType: { type: "string", description: "GetName 需要的函数类别" },
      funcNames: { type: "array", items: { type: "string" }, description: "GetDescription 需要的函数名列表" },
    },
    danger: "safe",
  },
  {
    name: "evaluate_engineering_evidence",
    description: "用确定性规则判定计算结果是否可信。未通过时只能报告未验证，不能宣称结果正确。",
    parameters: {
      criteria: { type: "array", items: { type: "object" }, required: true, description: "验收标准列表" },
      evidence: { type: "object", required: true, description: "实测值字典" },
      server: { type: "string", description: "可选：相关软件标识（仅作上下文记录，不影响判定）" },
    },
    danger: "safe",
  },
  {
    name: "run_verified_engineering_script",
    description:
      "执行带确定性门禁的计算脚本：先按分析规格预检（缺项即停、不替用户补），再执行，最后按证据判定结果。" +
      "未通过时只能报告未验证。脚本需在最后 print 一行 JSON 作为实测证据，形如 {\"evidence\":{\"metric\":数值}}。",
    parameters: {
      code: { type: "string", required: true, description: "Python 脚本；末行 print 一行 JSON 作为 evidence" },
      spec: { type: "object", required: true, description: "分析规格，必须含 acceptance_criteria 等 12 个必填字段" },
      server: { type: "string", description: "可选：目标软件标识；纯 Python 校核计算可省略" },
      timeoutMs: { type: "number", description: "超时毫秒数，缺省 300 秒" },
      sessionId: { type: "string", description: "可选会话标识" },
    },
    danger: "danger",
  },
  {
    name: "call_engineering_http_mcp",
    description:
      "直接调用已连接的工程软件自带 HTTP MCP 工具（如 PKPM 建模/校审工具），不走 Python。适合单步快速调用。",
    parameters: {
      server: { type: "string", required: true, description: "HTTP MCP 型软件标识，如 pkpmmcp、bimbase" },
      toolName: { type: "string", required: true, description: "目标软件 tools/list 中的工具名" },
      arguments: { type: "object", description: "工具入参对象" },
      timeoutMs: { type: "number", description: "调用超时毫秒数，缺省 300 秒" },
    },
    danger: "caution",
  },
];

export interface EngineeringToolCall {
  name: string;
  args: Record<string, unknown>;
}

export interface EngineeringToolResult {
  ok: boolean;
  content: string;
  deniedReason?: string;
  needsConfirmation?: boolean;
  dangerLevel?: DangerLevel;
}

export async function invokeEngineeringTool(
  call: EngineeringToolCall,
  context: {
    executor: EngineeringExecutor;
    mode: PermissionMode;
    alwaysAllow?: ReadonlySet<string>;
    approved?: boolean;
  },
): Promise<EngineeringToolResult> {
  const tool = ENGINEERING_TOOLS.find((item) => item.name === call.name);
  if (!tool) return { ok: false, content: `未知工具：${call.name}` };

  const args = call.args && typeof call.args === "object" ? call.args : {};

  try {
    const decision = decidePermission(
      { toolName: call.name, args, declaredDanger: tool.danger },
      context.mode,
      context.alwaysAllow,
    );
    const approvedByUser = context.approved === true && decision.needsConfirmation;
    if (!decision.allowed && !approvedByUser) {
      return {
        ok: false,
        content: describeDecision(decision),
        deniedReason: decision.reason,
        needsConfirmation: decision.needsConfirmation,
        dangerLevel: decision.dangerLevel,
      };
    }

    switch (call.name) {
      case "list_engineering_software":
        return await listSoftwareTool();
      case "connect_engineering_software":
        return await connectTool(args, context.executor);
      case "run_engineering_script":
        return await runTool(args, context.executor);
      case "run_verified_engineering_script":
        return await runVerifiedTool(args, context.executor);
      case "search_engineering_functions":
        return await searchTool(args, context.executor);
      case "evaluate_engineering_evidence":
        return evaluateTool(args);
      case "call_engineering_http_mcp":
        return await callHttpMcpTool(args, context.executor);
      default:
        return { ok: false, content: `未实现的工具：${call.name}` };
    }
  } catch (error) {
    return {
      ok: false,
      content: `工具 ${call.name} 执行出现异常：${error instanceof Error ? error.message : String(error)}`,
    };
  }
}

async function listSoftwareTool(): Promise<EngineeringToolResult> {
  try {
    const report = await diagnose();
    const connectedSet = new Set(report.connected);
    const summary = report.capabilities.map((cap) => ({
      server: cap.server,
      productName: cap.productName,
      bridge: cap.bridge,
      installed: cap.installed,
      connected: connectedSet.has(cap.server),
      functionCount: cap.functionCount,
      ...(cap.exePath ? { exePath: cap.exePath } : {}),
      ...(cap.note ? { note: cap.note } : {}),
    }));

    const failedChecks = report.checks
      .filter((c) => !c.ok && c.level !== "missing")
      .map((c) => ({ name: c.name, level: c.level, detail: c.detail, suggestion: c.suggestion }));
    const missingCount = report.checks.filter((c) => !c.ok && c.level === "missing").length;

    const payload = {
      platform: process.platform,
      connected: report.connected,
      supported: report.supported,
      softwareCount: summary.length,
      pythonAndEnvironment: report.checks
        .filter((c) => c.name === "Python 解释器" || c.name === "平台")
        .map((c) => ({ name: c.name, ok: c.ok, detail: c.detail, suggestion: c.suggestion })),
      software: summary,
      diagnosticsSummary: {
        healthy: report.healthy,
        missingCount,
        failedChecks,
        hint: "未安装的软件（missing）属于正常状态；连接 MCP 型软件时会优先尝试 PID 公式端口再做监听端口反查。",
      },
    };
    return { ok: true, content: JSON.stringify(payload, null, 2) };
  } catch (error) {
    return {
      ok: false,
      content: JSON.stringify({
        error: `查询工程软件列表失败：${error instanceof Error ? error.message : String(error)}`,
        connected: [],
      }),
    };
  }
}

async function connectTool(
  args: Record<string, unknown>,
  executor: EngineeringExecutor,
): Promise<EngineeringToolResult> {
  const server = readString(args.server);
  if (!server) return { ok: false, content: "缺少 server 参数。" };

  const connected = await executor.connect(server, {
    exePath: readString(args.exePath),
    projectPath: readString(args.projectPath),
  });
  if (connected !== true) return { ok: false, content: connected };

  const briefing = executor.briefing(server);
  const fnCount = executor.functions(server).length;
  return {
    ok: true,
    content: (briefing || `已连接 ${server}。`) + `\n已注入可用函数数：${fnCount}。`,
  };
}

async function runTool(
  args: Record<string, unknown>,
  executor: EngineeringExecutor,
): Promise<EngineeringToolResult> {
  const server = readString(args.server);
  const code = typeof args.code === "string" ? args.code : undefined;
  if (code === undefined) return { ok: false, content: "缺少 code 参数。" };

  if (server) {
    const supported = executor.supportedServers();
    if (!supported.includes(server)) {
      return {
        ok: false,
        content:
          `未登记的工程软件标识：${server}。已登记标识：${supported.join("、") || "（无）"}。` +
          "若只需运行纯 Python 脚本，请省略 server 参数。",
      };
    }
  }

  const timeoutMs = typeof args.timeoutMs === "number" && args.timeoutMs > 0 ? args.timeoutMs : undefined;
  const sessionId = readString(args.sessionId);
  const cwd = readString(args.cwd);

  const result = await executor.run({
    ...(server ? { server } : {}),
    code,
    ...(timeoutMs !== undefined ? { timeoutMs } : {}),
    ...(sessionId ? { sessionId } : {}),
    ...(cwd ? { cwd } : {}),
  });

  if (!result.ok) {
    const base = result.error || result.stderr || "脚本执行失败。";
    const partial = result.stdout ? `\n已捕获的部分输出：\n${result.stdout}` : "";
    return { ok: false, content: `${base}${partial}` };
  }

  let content = result.stdout || "（脚本执行成功，但没有 print 输出）";
  if (result.worker_reset) {
    content += `\n\n注意：worker_reset=true。${result.note ?? result.error}`;
  }
  return { ok: true, content };
}

async function runVerifiedTool(
  args: Record<string, unknown>,
  executor: EngineeringExecutor,
): Promise<EngineeringToolResult> {
  const server = readString(args.server);
  const code = typeof args.code === "string" ? args.code : undefined;
  const spec =
    args.spec && typeof args.spec === "object" && !Array.isArray(args.spec)
      ? (args.spec as AnalysisSpec)
      : undefined;
  if (code === undefined || !spec) {
    return { ok: false, content: "缺少 code 或 spec 参数。" };
  }
  if (server && !executor.supportedServers().includes(server)) {
    return { ok: false, content: `未登记的工程软件标识：${server}。` };
  }

  const timeoutMs = typeof args.timeoutMs === "number" ? args.timeoutMs : undefined;
  const sessionId = readString(args.sessionId);
  const result = await verifiedRun({
    spec,
    run: async () => {
      const runResult = await executor.run({
        ...(server ? { server } : {}),
        code,
        ...(timeoutMs !== undefined ? { timeoutMs } : {}),
        ...(sessionId ? { sessionId } : {}),
      });
      if (!runResult.ok) {
        return { ok: false, error: `${runResult.error || "脚本执行失败。"}${runResult.stdout ? `\n输出：${runResult.stdout}` : ""}` };
      }
      return { ok: true, evidence: parseEvidence(runResult.stdout) };
    },
  });

  return { ok: result.deliverable, content: result.summary };
}

function parseEvidence(stdout: string | undefined): Record<string, unknown> {
  const lines = (stdout ?? "").split(/\r?\n/).filter((line) => line.trim());
  for (let i = lines.length - 1; i >= 0; i -= 1) {
    const line = lines[i];
    if (!line) continue;
    try {
      const parsed = JSON.parse(line) as unknown;
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) continue;
      const record = parsed as Record<string, unknown>;
      const nested = record.evidence;
      if (nested && typeof nested === "object" && !Array.isArray(nested)) {
        return nested as Record<string, unknown>;
      }
      return record;
    } catch {
      // 非 JSON 行继续往前找
    }
  }
  return {};
}

async function searchTool(
  args: Record<string, unknown>,
  executor: EngineeringExecutor,
): Promise<EngineeringToolResult> {
  const server = readString(args.server);
  const action = readString(args.action) as FunctionSearchAction | undefined;
  if (!server || !action) return { ok: false, content: "缺少 server 或 action 参数。" };

  if (!["GetType", "GetName", "GetDescription", "GetClass"].includes(action)) {
    return { ok: false, content: `未知 action：${action}。可用：GetType / GetName / GetDescription / GetClass。` };
  }

  if (!isServerConnected(server) && executor.supportedServers().includes(server)) {
    const connected = await executor.connect(server, {});
    if (connected !== true) {
      return { ok: false, content: `尚未连接 ${server}，自动连接未成功：${connected}` };
    }
  }

  const result = executor.searchFunctions(server, {
    action,
    funcType: readString(args.funcType),
    funcNames: readStringArray(args.funcNames),
  });
  return { ok: result.ok, content: result.text };
}

function evaluateTool(args: Record<string, unknown>): EngineeringToolResult {
  const criteria = Array.isArray(args.criteria) ? args.criteria : undefined;
  const evidence =
    args.evidence && typeof args.evidence === "object" && !Array.isArray(args.evidence)
      ? (args.evidence as Record<string, unknown>)
      : undefined;
  if (!criteria || !evidence) {
    return { ok: false, content: "缺少 criteria 或 evidence 参数。" };
  }

  const verdict = evaluateEvidence(criteria as AcceptanceCriterion[], evidence);
  return { ok: verdict.passed, content: describeVerdict(verdict) };
}

async function callHttpMcpTool(
  args: Record<string, unknown>,
  executor: EngineeringExecutor,
): Promise<EngineeringToolResult> {
  const server = readString(args.server);
  const toolName = readString(args.toolName);
  if (!server || !toolName) return { ok: false, content: "缺少 server 或 toolName 参数。" };

  if (!isServerConnected(server)) {
    const connected = await executor.connect(server, {});
    if (connected !== true) return { ok: false, content: `连接 ${server} 失败：${connected}` };
  }

  const link = getActiveLink(server) as { currentSession?: () => McpSession | undefined } | undefined;
  const session = link?.currentSession?.();
  if (!session) {
    return { ok: false, content: `${server} 当前没有 HTTP MCP 会话（非 MCP 通道或已断开），请改用 run_engineering_script。` };
  }

  const toolArgs =
    args.arguments && typeof args.arguments === "object" && !Array.isArray(args.arguments)
      ? (args.arguments as Record<string, unknown>)
      : {};
  const timeoutMs = typeof args.timeoutMs === "number" ? args.timeoutMs : undefined;

  try {
    const raw = (await session.callTool(toolName, toolArgs, timeoutMs)) as
      | { content?: Array<{ type?: string; text?: string }>; isError?: boolean }
      | Record<string, unknown>;
    if (raw && Array.isArray((raw as { content?: unknown }).content)) {
      const texts = (raw as { content: Array<{ text?: string }> }).content
        .map((item) => item?.text ?? "")
        .filter(Boolean);
      const text = texts.join("\n") || JSON.stringify(raw);
      const isErr = (raw as { isError?: boolean }).isError === true;
      return { ok: !isErr, content: text };
    }
    return { ok: true, content: typeof raw === "string" ? raw : JSON.stringify(raw, null, 2) };
  } catch (error) {
    return { ok: false, content: `调用 ${server} 的 MCP 工具 ${toolName} 失败：${error instanceof Error ? error.message : String(error)}` };
  }
}

function readString(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function readStringArray(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) return undefined;
  const items = value.filter((item): item is string => typeof item === "string");
  return items.length > 0 ? items : undefined;
}
