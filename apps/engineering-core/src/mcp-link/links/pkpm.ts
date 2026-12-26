/**
 * PKPM / SAUSG 系（构力系）HTTP MCP 连接实现。
 *
 * 关键规则（来自原厂 `common_tools` / `PKPMAgent.mcp_link` docstring 核实）：
 *   1. MCP 端口由 PID 公式推导（`pidToMcpPort`），探不通再走监听端口反查 + MCP initialize 确认。
 *   2. 注册表只写 `HKCU`、卸载项不写 `InstallLocation`，需从 `UninstallString` 反推目录；
 *      `DisplayVersion` 不是软件版本号，绝不据此判断版本。
 *   3. 文件布局：`<root>\Ribbon\PKPMMain.exe`（主程序启动器 `PKPM.exe` 在安装根目录）。
 *   4. `pkpmmcp` 默认启动参数 `-PMCAD`；STS / JCCAD 等子模块 `attachOnly` 只挂已运行进程。
 */

import { execFile } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";

import { BimBaseLink, type HttpMcpLinkConfig } from "./bimbase.js";
import type { CandidateRoot } from "../discovery.js";
import { extractExePath } from "../win-registry.js";

export interface PkpmLinkOptions {
  serverName: string;
  productName: string;
  host?: string;
  exeName?: string;
  exeSubdir?: string;
  defaultCmdArgs?: string[];
  connectMode?: "autoStart" | "attachOnly";
  defaultUrl?: string;
  fixedPort?: number;
  exeEnvVars?: string[];
  rootEnvVars?: string[];
  portWaitTimeoutMs?: number;
}

export class PkpmMcpLink extends BimBaseLink {
  constructor(options: PkpmLinkOptions) {
    const cfg: Partial<HttpMcpLinkConfig> = {
      serverName: options.serverName,
      productName: options.productName,
      host: options.host,
      exeName: options.exeName ?? "PKPMMain.exe",
      exeSubdir: options.exeSubdir ?? "Ribbon",
      featurePaths: [],
      defaultCmdArgs: options.defaultCmdArgs ?? ["-PMCAD"],
      connectMode: options.connectMode ?? "autoStart",
      defaultUrl: options.defaultUrl,
      fixedPort: options.fixedPort,
      exeEnvVars: options.exeEnvVars ?? ["PKPM_EXE_PATH", "PKPM_MAIN_EXE_PATH"],
      rootEnvVars: options.rootEnvVars ?? ["PKPM_HOME", "PKPM_ROOT"],
      portWaitTimeoutMs: options.portWaitTimeoutMs ?? 100_000,
    };
    super(cfg);
  }

  /** HKCU 卸载表 UninstallString 反推安装根（只读、全部异常降级为空数组）。 */
  protected override async resolveRegistryRoots(): Promise<CandidateRoot[]> {
    if (process.platform !== "win32") return [];
    try {
      return await readPkpmHkcuRoots();
    } catch {
      return [];
    }
  }
}

function regQuery(args: string[]): Promise<string> {
  return new Promise((resolve) => {
    execFile("reg", args, { windowsHide: true, timeout: 5_000 }, (error, stdout) => {
      resolve(error ? "" : stdout);
    });
  });
}

async function readPkpmHkcuRoots(): Promise<CandidateRoot[]> {
  const root = "HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall";
  const listing = await regQuery(["query", root]);
  const subkeys = listing
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.toLowerCase().startsWith(root.toLowerCase() + "\\"));

  const roots: CandidateRoot[] = [];
  for (const key of subkeys) {
    const detail = await regQuery(["query", key]);
    const nameMatch = detail.match(/DisplayName\s+REG_SZ\s+(.+)/i);
    const displayName = nameMatch?.[1]?.trim() ?? "";
    if (!/(PKPM|构力|SAUSG|绿色|节能)/i.test(displayName)) continue;

    const unMatch = detail.match(/UninstallString\s+REG_\w+\s+(.+)/i);
    const unStr = unMatch?.[1]?.trim();
    const unExe = unStr ? extractExePath(unStr) : undefined;
    if (!unExe) continue;

    let dir = dirname(unExe);
    for (let depth = 0; depth < 3; depth += 1) {
      if (existsSync(join(dir, "Ribbon", "PKPMMain.exe")) || existsSync(join(dir, "PKPM.exe"))) {
        roots.push({ path: dir, source: "uninstall-registry" });
        break;
      }
      dir = dirname(dir);
    }
  }
  return roots;
}
