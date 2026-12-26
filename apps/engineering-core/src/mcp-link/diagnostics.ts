/**
 * 工程连接层自检（移植自 Reactor `diagnostics.ts`，去除 Server-V2 同步器依赖）。
 *
 * 只读检查，不启动软件、不改配置；所有失败记入检查项，不抛异常。
 */

import { existsSync } from "node:fs";

import { isPortOpen } from "./common.js";
import { listCapabilities } from "./capabilities.js";
import type { EngineeringCapability } from "./capabilities.js";
import { candidateRoots, isValidRoot, resolveExecutable } from "./discovery.js";
import { findMcpPortByPid } from "./port-lookup.js";
import { findProcessesByExecutable } from "./process-discovery.js";
import {
  getConnectedServers,
  isEngineeringCatalogFreshnessEnforced,
  listDesktopServerSpecs,
  listSupportedServers,
  resolveDesktopConnectorCatalog,
} from "./registry.js";
import type { DesktopServerSpec } from "./registry.js";
import { isComProgIdRegistered, resolveComProgIdExe } from "./win-registry.js";

export interface DiagnosticCheck {
  name: string;
  ok: boolean;
  level?: "ok" | "missing" | "error";
  detail: string;
  suggestion?: string;
}

export interface DiagnosticReport {
  healthy: boolean;
  checks: DiagnosticCheck[];
  connected: string[];
  supported: string[];
  capabilities: EngineeringCapability[];
  catalog: DiagnosticCatalogMeta;
}

export interface DiagnosticCatalogMeta {
  source: "server" | "builtin";
  count: number;
  revision?: string;
  fetchedAt?: string;
  stale: boolean;
}

export interface DiagnoseOptions {
  server?: string;
  exePath?: string;
}

export async function diagnose(options: DiagnoseOptions = {}): Promise<DiagnosticReport> {
  try {
    const checks: DiagnosticCheck[] = [];
    checks.push(platformCheck());
    checks.push(await pythonCheck());

    if (options.exePath) checks.push(explicitExeCheck(options.exePath));

    const specs = options.server
      ? listDesktopServerSpecs().filter((item) => item.serverName === options.server)
      : listDesktopServerSpecs();

    // 并行探测各软件，避免逐个串行调用 PowerShell / reg 把诊断拖成几十秒。
    const perSpec = await Promise.all(
      specs.map(async (spec) => {
        try {
          return spec.bridge === "mcp" ? await modelingCoreChecks(spec) : [await desktopServerCheck(spec)];
        } catch (error) {
          return [
            {
              name: `检查异常 · ${spec.productName}`,
              ok: false,
              level: "error" as const,
              detail: error instanceof Error ? error.message : String(error),
            },
          ];
        }
      }),
    );
    for (const group of perSpec) checks.push(...group);

    const catalog = resolveDesktopConnectorCatalog();
    const catalogUnavailable =
      catalog.source === "builtin" && isEngineeringCatalogFreshnessEnforced();
    let capabilities: EngineeringCapability[] = [];
    if (!catalogUnavailable) {
      try {
        capabilities = await listCapabilities();
      } catch {
        capabilities = [];
      }
    }

    return {
      healthy: checks.every((check) => check.ok),
      checks,
      connected: getConnectedServers(),
      supported: listSupportedServers(),
      capabilities,
      catalog: {
        source: catalog.source,
        count: capabilities.length,
        ...(catalog.revision ? { revision: catalog.revision } : {}),
        ...(catalog.fetchedAt ? { fetchedAt: catalog.fetchedAt } : {}),
        stale: false,
      },
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return {
      healthy: false,
      checks: [{ name: "自检总流程", ok: false, level: "error", detail: message }],
      connected: getConnectedServers(),
      supported: listSupportedServers(),
      capabilities: [],
      catalog: { source: "builtin", count: 0, stale: false },
    };
  }
}

function platformCheck(): DiagnosticCheck {
  const isWindows = process.platform === "win32";
  return {
    name: "平台",
    ok: isWindows,
    level: isWindows ? "ok" : "error",
    detail: `当前平台：${process.platform}`,
    suggestion: isWindows
      ? undefined
      : "工程软件的 COM 与 MCP 接口几乎都只在 Windows 上可用。当前平台只能验证逻辑，无法真实连接。",
  };
}

async function pythonCheck(): Promise<DiagnosticCheck> {
  const { execFile } = await import("node:child_process");
  const runtimeDir = process.env.PYTHON_RUNTIME_DIR?.trim();
  const explicit = process.env.ZCODE_ENGINEERING_PYTHON?.trim() || process.env.PYTHON_EXECUTABLE?.trim();
  const interpreter = runtimeDir
    ? (process.platform === "win32" ? `${runtimeDir}\\python.exe` : `${runtimeDir}/bin/python3`)
    : explicit || (process.platform === "win32" ? "python" : "python3");

  return new Promise((resolve) => {
    execFile(interpreter, ["--version"], { timeout: 5000, windowsHide: true }, (error: unknown, stdout: string, stderr: string) => {
      if (error) {
        const msg = error instanceof Error ? error.message : String(error);
        resolve({
          name: "Python 解释器",
          ok: false,
          level: "error",
          detail: `未找到 ${interpreter}：${msg}`,
          suggestion: "工程脚本需要 Python。请配置 PYTHON_RUNTIME_DIR 指向内置便携 Python 目录，或安装系统 Python。",
        });
        return;
      }
      const version = (stdout || stderr).trim();
      resolve({
        name: "Python 解释器",
        ok: true,
        level: "ok",
        detail: `${interpreter} → ${version}`,
      });
    });
  });
}

function explicitExeCheck(exePath: string): DiagnosticCheck {
  const exists = existsSync(exePath);
  return {
    name: "指定的可执行文件",
    ok: exists,
    level: exists ? "ok" : "error",
    detail: exists ? `存在：${exePath}` : `不存在：${exePath}`,
    suggestion: exists ? undefined : "请确认路径与文件名，注意 Windows 路径分隔符。",
  };
}

async function desktopServerCheck(
  spec: { serverName: string } & DesktopServerSpec,
): Promise<DiagnosticCheck> {
  if (spec.progId) {
    return comServerCheck({ serverName: spec.serverName, productName: spec.productName, progId: spec.progId });
  }
  return localApiServerCheck(spec);
}

async function localApiServerCheck(
  spec: { serverName: string } & DesktopServerSpec,
): Promise<DiagnosticCheck> {
  const featurePaths = spec.featurePaths ?? [];
  const resolved = await resolveExecutable(
    {},
    {
      productName: spec.productName,
      exeName: spec.exeName,
      featurePaths,
      exeEnvVars: spec.exeEnvVars,
      rootEnvVars: spec.rootEnvVars,
    },
  );

  const remedy = spec.exeEnvVars?.length
    ? `设置环境变量 ${spec.exeEnvVars.join(" / ")}，或连接时传入 exePath`
    : "连接时传入 exePath";

  return {
    name: `安装位置 · ${spec.productName}`,
    ok: resolved !== undefined,
    level: resolved !== undefined ? "ok" : "missing",
    detail: resolved
      ? `找到可执行文件：${resolved.path}（来源：${resolved.source}）` + (spec.note ? `；${spec.note}` : "")
      : `按 exe 名 ${spec.exeName} 与环境变量探测，未找到安装位置。`,
    suggestion: resolved ? undefined : `安装 ${spec.productName} 后${remedy}，再重试；该软件经${spec.bridge}调用。`,
  };
}

async function comServerCheck(spec: {
  serverName: string;
  productName: string;
  progId: string;
}): Promise<DiagnosticCheck> {
  const registered = await isComProgIdRegistered(spec.progId);
  if (!registered) {
    return {
      name: `COM 注册 · ${spec.productName}`,
      ok: false,
      level: "missing",
      detail: `ProgID ${spec.progId} 未注册，未检测到安装。`,
      suggestion: `安装 ${spec.productName} 后重试；若已安装，确认其 COM 组件已注册。`,
    };
  }
  const exe = await resolveComProgIdExe(spec.progId);
  return {
    name: `COM 注册 · ${spec.productName}`,
    ok: true,
    level: "ok",
    detail: exe
      ? `ProgID ${spec.progId} 已注册，可执行文件 ${exe}`
      : `ProgID ${spec.progId} 已注册（进程内服务器，无独立 exe，Dispatch 时自动启动）。`,
  };
}

async function modelingCoreChecks(
  spec: { serverName: string } & DesktopServerSpec,
): Promise<DiagnosticCheck[]> {
  const checks: DiagnosticCheck[] = [];
  const featurePaths = spec.featurePaths ?? [];
  const exeRelative = spec.exeSubdir ? `${spec.exeSubdir}/${spec.exeName}` : spec.exeName;

  const roots = await candidateRoots({
    productName: spec.productName,
    exeName: exeRelative,
    featurePaths,
    exeEnvVars: spec.exeEnvVars,
    rootEnvVars: spec.rootEnvVars,
  });

  const exeRoots = roots.filter((r) => r.path.toLowerCase().endsWith(".exe"));
  const validRoots = [
    ...exeRoots,
    ...roots.filter((root) => !root.path.toLowerCase().endsWith(".exe") && isValidRoot(root.path, featurePaths)),
  ];

  checks.push({
    name: `安装发现 · ${spec.productName}`,
    ok: validRoots.length > 0,
    level: validRoots.length > 0 ? "ok" : "missing",
    detail:
      roots.length === 0
        ? "环境变量 / 注册表候选均未返回路径。"
        : `候选 ${roots.length} 个，通过校验 ${validRoots.length} 个。` +
          (validRoots[0] ? `首个可用：${validRoots[0].path}（来源：${validRoots[0].source}）` : ""),
    suggestion:
      validRoots.length > 0
        ? undefined
        : `安装 ${spec.productName} 或连接时显式传入 exePath${
            spec.exeEnvVars?.length ? `（也可设置环境变量 ${spec.exeEnvVars.join(" / ")}）` : ""
          }。`,
  });

  const first = validRoots[0];
  if (!first) return checks;

  const exe = first.path.toLowerCase().endsWith(".exe") ? first.path : `${first.path}/${exeRelative}`;
  const processes = await findProcessesByExecutable(exe);
  const firstProcess = processes[0];
  checks.push({
    name: `运行实例 · ${spec.productName}`,
    ok: processes.length > 0,
    level: processes.length > 0 ? "ok" : "missing",
    detail: processes.length > 0 ? `找到 ${processes.length} 个实例，首个 PID ${firstProcess?.pid}` : "未发现运行中的实例，连接时会尝试启动。",
  });

  if (firstProcess) {
    const port = await findMcpPortByPid(firstProcess.pid);
    checks.push({
      name: `MCP 端口 · ${spec.productName}`,
      ok: port !== undefined,
      level: port !== undefined ? "ok" : "missing",
      detail:
        port !== undefined
          ? `PID ${firstProcess.pid} 的监听端口 ${port} 可连接`
          : `PID ${firstProcess.pid} 未通过监听端口找到可连接 MCP（连接时还会优先尝试 PID 公式端口）。`,
    });
  }

  return checks;
}

export async function probePort(port: number, host = "127.0.0.1"): Promise<DiagnosticCheck> {
  const open = await isPortOpen(port, host);
  return {
    name: `端口 ${port}`,
    ok: open,
    detail: open ? `${host}:${port} 可连接` : `${host}:${port} 未监听`,
    suggestion: open ? undefined : "确认软件已启动且 MCP 服务已加载。",
  };
}
