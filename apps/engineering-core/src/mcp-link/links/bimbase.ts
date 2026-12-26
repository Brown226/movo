/**
 * HTTP MCP 型建模内核连接实现（BIMBase / PlantS 及通用 PID 端口推导族基类）。
 *
 * 端口解析顺序（PKPM / SAUSG / BIMBase 通用策略）：
 *   1. PID 公式端口 `pidToMcpPort(pid)` 优先做 TCP + MCP initialize 探测（单次短超时 3s）；
 *   2. 探不通回退 `port-lookup` 按 PID 反查 TCP 监听端口，逐个尝试 MCP initialize；
 *   3. 找到运行实例但端口未就绪时只轮询等待，绝不重复启动第二个软件实例。
 */

import { spawn } from "node:child_process";
import { copyFile, mkdir } from "node:fs/promises";
import { dirname, join as joinPath } from "node:path";

import { BaseMCPLink } from "../base.js";
import type { DiscoveryOverrides, InjectionResult } from "../types.js";
import { resolveExecutable, candidateRoots, isValidRoot, type CandidateRoot } from "../discovery.js";
import { openMcpSession, resolveMcpPortByPid, type McpSession } from "../session.js";
import { findProcessesByExecutable } from "../process-discovery.js";
import { sleep } from "../common.js";

export interface HttpMcpLinkConfig {
  serverName: string;
  host?: string;
  productName: string;
  exeName: string;
  featurePaths: string[];
  exeEnvVars?: string[];
  rootEnvVars?: string[];
  /** exe 相对安装根的子目录（如 PKPM 的 `Ribbon`）。 */
  exeSubdir?: string;
  /** 自动拉起时追加的默认命令行参数（如 PKPM 的 `-PMCAD`）。 */
  defaultCmdArgs?: string[];
  /** `autoStart`（缺省）或 `attachOnly`（只挂接已运行模块进程）。 */
  connectMode?: "autoStart" | "attachOnly";
  /** 固定 MCP URL（如 PKPM-CAE 的 http://localhost:18889/mcp）。 */
  defaultUrl?: string;
  /** 固定端口优先候选（如 18889）。 */
  fixedPort?: number;
  /** 冷启动端口等待上限（默认 100s）。 */
  portWaitTimeoutMs?: number;
  registryRoots?: () => Promise<CandidateRoot[]>;
}

const BIMBASE_DEFAULTS: HttpMcpLinkConfig = {
  serverName: "bimbase",
  productName: "BIMBase / PlantS",
  exeName: "BIMBase.exe",
  featurePaths: ["PlantSPythonEnv"],
  exeEnvVars: ["BIMBASE_EXE_PATH", "PLANTS_EXE_PATH"],
  rootEnvVars: ["BIMBASE_HOME", "BIMBASE_ROOT", "PLANTS_HOME", "PLANTS_ROOT"],
  connectMode: "autoStart",
};

export class BimBaseLink extends BaseMCPLink {
  protected readonly config: HttpMcpLinkConfig;
  protected session?: McpSession;
  protected runningPid?: number;
  protected launchedPid?: number;
  protected portResolver?: (pid?: number) => number | undefined;
  protected fixedUrl?: string;

  constructor(options: Partial<HttpMcpLinkConfig> & { serverName?: string; host?: string } = {}) {
    const merged: HttpMcpLinkConfig = {
      ...BIMBASE_DEFAULTS,
      ...options,
      serverName: options.serverName ?? BIMBASE_DEFAULTS.serverName,
      productName: options.productName ?? BIMBASE_DEFAULTS.productName,
      exeName: options.exeName ?? BIMBASE_DEFAULTS.exeName,
      featurePaths: options.featurePaths ?? BIMBASE_DEFAULTS.featurePaths,
    };
    super({ serverName: merged.serverName, host: options.host ?? merged.host });
    this.config = merged;
  }

  protected async startMcpServer(options: DiscoveryOverrides): Promise<number | true | string> {
    if (this.config.defaultUrl) {
      try {
        const url = new URL(this.config.defaultUrl);
        this.fixedUrl = this.config.defaultUrl;
        return Number(url.port || (url.protocol === "https:" ? 443 : 80));
      } catch {
        return `配置的 MCP URL 无效：${this.config.defaultUrl}`;
      }
    }

    const exeRelativeName = this.config.exeSubdir
      ? `${this.config.exeSubdir.replace(/[\\/]+$/, "")}/${this.config.exeName}`
      : this.config.exeName;

    const resolved = await resolveExecutable(options, {
      productName: this.config.productName,
      exeName: exeRelativeName,
      featurePaths: this.config.featurePaths,
      exeEnvVars: this.config.exeEnvVars,
      rootEnvVars: this.config.rootEnvVars,
      registryRoots: () => this.resolveRegistryRoots(),
      verifiedPath: () => this.verifiedExePath,
    });

    // PKPM 等软件安装根可能是 <root>，但 exe 在 <root>/Ribbon 下，或者 UninstallString 指向卸载器：
    // resolveExecutable 找不到时补充一次候选根直接探测。
    const exePath = resolved?.path ?? (await this.findExeFromCandidateRoots(exeRelativeName));
    if (!exePath) {
      if (this.config.connectMode === "attachOnly") {
        return `${this.config.productName} 未检测到安装路径且当前仅允许附着运行实例（attachOnly），请先手动启动并打开对应模块，或传入 exePath。`;
      }
      return (
        `未能自动定位 ${this.config.productName}。请先启动软件，` +
        `或在连接时传入 exePath（如 connect_engineering_software(server='${this.serverName}', exePath='D:/.../${this.config.exeName}')）。`
      );
    }

    this.verifiedExePath = exePath;

    const running = await this.findRunningInstance(exePath);
    if (running.running) {
      if (running.port !== undefined) return running.port;
      if (this.runningPid !== undefined) {
        const waited = await this.waitForPidMcpPort(this.runningPid, this.config.portWaitTimeoutMs ?? 100_000);
        if (waited !== undefined) return waited;
      }
      return (
        `已检测到 ${this.config.productName} 正在运行，但未能取得可用的 MCP 服务端口（已优先尝试 PID 公式端口并做 initialize 握手，随后回退监听端口扫描）。` +
        "请确认软件已进入主界面、内嵌 MCP 服务已加载后重试（未重复启动第二个实例）。"
      );
    }

    if (this.config.connectMode === "attachOnly") {
      return (
        `${this.config.productName} 仅支持挂接已运行的实例（attachOnly），当前未检测到进程。` +
        `请先在软件界面手动打开对应模块后再连接，或调用方先手动启动 ${this.config.exeName}。`
      );
    }

    const project = await this.resolveProjectPath(options, exePath);
    const launchError = this.launch(exePath, project, options.workDir);
    if (launchError) return launchError;

    const port = await this.resolveMcpPortAfterLaunch();
    if (port === undefined) {
      return `已启动 ${this.config.productName}，但未能在约定时间内取得并完成握手确认的 MCP 服务端口。`;
    }
    return port;
  }

  protected async connectMcp(timeoutMs: number): Promise<InjectionResult | string> {
    const url = this.fixedUrl ?? (this.port !== undefined ? `http://${this.host}:${this.port}/mcp` : undefined);
    if (!url) return "尚未确定 MCP 服务端口，无法握手。";

    const session = await openMcpSession({ url, timeoutMs });
    if (typeof session === "string") return session;

    let tools;
    try {
      tools = await session.listTools();
    } catch (error) {
      await session.close();
      return `已连上 MCP 服务，但拉取工具清单失败：${error instanceof Error ? error.message : String(error)}`;
    }

    this.session = session;
    return this.prepareInjection(this.serverName, tools);
  }

  currentSession(): McpSession | undefined {
    return this.session;
  }

  disconnect(): void {
    void this.session?.close();
    this.session = undefined;
    this.connected = false;
    this.verifiedExePath = undefined;
  }

  protected async resolveRegistryRoots(): Promise<CandidateRoot[]> {
    if (this.config.registryRoots) {
      try {
        return await this.config.registryRoots();
      } catch {
        return [];
      }
    }
    if (process.platform !== "win32") return [];
    try {
      const { readRegistryRoots } = await import("../win-registry.js");
      return await readRegistryRoots();
    } catch {
      return [];
    }
  }

  private async findExeFromCandidateRoots(exeRelativeName: string): Promise<string | undefined> {
    try {
      const roots = await candidateRoots({
        productName: this.config.productName,
        exeName: this.config.exeName,
        featurePaths: this.config.featurePaths,
        exeEnvVars: this.config.exeEnvVars,
        rootEnvVars: this.config.rootEnvVars,
        registryRoots: () => this.resolveRegistryRoots(),
        verifiedPath: () => this.verifiedExePath,
      });
      for (const root of roots) {
        if (root.path.toLowerCase().endsWith(".exe")) continue;
        if (!isValidRoot(root.path, this.config.featurePaths)) continue;
        const candidate = joinPath(root.path, exeRelativeName);
        try {
          const { existsSync } = await import("node:fs");
          if (existsSync(candidate)) return candidate;
        } catch {
          // 忽略单路径异常
        }
      }
    } catch {
      // 忽略
    }
    return undefined;
  }

  protected async findRunningInstance(
    exePath: string,
  ): Promise<{ running: boolean; port?: number }> {
    const processes = await findProcessesByExecutable(exePath);
    if (processes.length === 0) return { running: false };
    const first = processes[0];
    if (!first) return { running: false };
    this.runningPid = first.pid;
    return { running: true, port: await this.readMcpPortForPid(first.pid) };
  }

  /** 单轮端口解析：PID 公式优先 + 监听端口反查兜底 + MCP initialize 确认。 */
  protected async readMcpPortForPid(pid: number): Promise<number | undefined> {
    return await resolveMcpPortByPid(pid, {
      host: this.host,
      handshakeTimeoutMs: 3_000,
      fixedPort: this.config.fixedPort,
      waitTimeoutMs: 0,
    });
  }

  protected async waitForPidMcpPort(pid: number, timeoutMs: number): Promise<number | undefined> {
    return await resolveMcpPortByPid(pid, {
      host: this.host,
      handshakeTimeoutMs: 3_000,
      fixedPort: this.config.fixedPort,
      waitTimeoutMs: timeoutMs,
      pollIntervalMs: 500,
    });
  }

  private async resolveProjectPath(
    options: DiscoveryOverrides,
    exePath: string,
  ): Promise<string | undefined> {
    if (options.projectPath) return options.projectPath;
    if (options.workDir) return options.workDir;
    // 非 .p3d 体系（如 PKPM 无显式工程路径）允许不带工程参数拉起。
    return exePath.toLowerCase().endsWith("bimbase.exe") ? undefined : undefined;
  }

  protected launch(exePath: string, projectPath?: string, workDir?: string): string | undefined {
    try {
      const args: string[] = [];
      if (projectPath && projectPath.toLowerCase().endsWith(".p3d")) args.push(projectPath);
      if (this.config.defaultCmdArgs?.length) args.push(...this.config.defaultCmdArgs);

      const child = spawn(exePath, args, {
        detached: true,
        stdio: "ignore",
        windowsHide: false,
        ...(workDir ? { cwd: workDir } : {}),
      });
      child.on("error", () => undefined);
      child.unref();
      this.launchedPid = child.pid;
      return undefined;
    } catch (error) {
      return `启动 ${this.config.productName} 失败：${error instanceof Error ? error.message : String(error)}`;
    }
  }

  protected async resolveMcpPortAfterLaunch(): Promise<number | undefined> {
    const injected = this.portResolver?.(this.launchedPid);
    if (injected !== undefined) return injected;
    if (this.launchedPid === undefined) return undefined;
    return await this.waitForPidMcpPort(this.launchedPid, this.config.portWaitTimeoutMs ?? 100_000);
  }

  setPortResolver(resolver: (pid?: number) => number | undefined): void {
    this.portResolver = resolver;
  }

  /** 辅助等待工具导出兼容。 */
  protected async delay(ms: number): Promise<void> {
    await sleep(ms);
  }
}
