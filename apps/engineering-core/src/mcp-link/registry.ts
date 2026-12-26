/**
 * 工程连接注册表（MOVO 独立版）。
 *
 * 已移除 Reactor Server-V2 `engineeringConnectorSync.ts` 依赖：
 * 使用本地内置软件清单（建模内核 / PKPM 系 HTTP MCP / COM 系 / 本地 API 桌面软件），
 * 并支持宿主通过 `registerEngineeringLinkFactory` / `registerEngineeringLink` 扩展或注入连接实例。
 *
 * 约定：
 *   - 同一 server name 只允许一个活动实例，重复 connect 幂等。
 *   - 实例只存内存不落盘，进程重启后重建；失败原因一律返回中文字符串。
 */

import type { BaseMCPLink } from "./base.js";
import type { ConnectResult, DiscoveryOverrides } from "./types.js";
import { resolveApiCatalogPath } from "./api-catalog.js";
import { BimBaseLink } from "./links/bimbase.js";
import { PkpmMcpLink } from "./links/pkpm.js";
import { ComSoftwareLink } from "./links/com-software.js";

export type LinkFactory = () => BaseMCPLink;

export type EngineeringPortResolver = (serverName: string, pid?: number) => number | undefined;

let portResolver: EngineeringPortResolver | undefined;

export function setEngineeringPortResolver(resolver: EngineeringPortResolver | undefined): void {
  portResolver = resolver;
}

export function hasEngineeringPortResolver(): boolean {
  return portResolver !== undefined;
}

function bindPortResolver<T extends BaseMCPLink>(link: T, serverName: string): T {
  if (portResolver && link instanceof BimBaseLink) {
    link.setPortResolver((pid?: number) => portResolver?.(serverName, pid));
  }
  return link;
}

export interface DesktopServerSpec {
  productName: string;
  exeName: string;
  catalogId: string;
  progId?: string;
  featurePaths?: string[];
  exeEnvVars?: string[];
  rootEnvVars?: string[];
  bridge: "com" | "dotnet" | "http" | "ruby" | "python" | "mcp";
  skillDir?: string;
  starters?: string[];
  note?: string;
  hint?: string;
  /** HTTP MCP 内核专属扩展参数。 */
  pkpmFamily?: boolean;
  exeSubdir?: string;
  defaultCmdArgs?: string[];
  connectMode?: "autoStart" | "attachOnly";
  defaultUrl?: string;
  fixedPort?: number;
}

export type ComServerSpec = DesktopServerSpec;

/** 内置建模内核（BIMBase / PlantS 走 MCP HTTP 握手）。 */
export const MODELING_CORE_SPECS: Array<{ serverName: string } & DesktopServerSpec> = [
  {
    serverName: "bimbase",
    productName: "BIMBase / PlantS",
    exeName: "BIMBase.exe",
    catalogId: "",
    featurePaths: ["PlantSPythonEnv"],
    exeEnvVars: ["BIMBASE_EXE_PATH", "PLANTS_EXE_PATH"],
    rootEnvVars: ["BIMBASE_HOME", "BIMBASE_ROOT", "PLANTS_HOME", "PLANTS_ROOT"],
    bridge: "mcp",
    skillDir: "PlantS-Link",
    hint: "用 PlantS 建一段管道并导出模型。",
  },
];

/**
 * PKPM / SAUSG 系 HTTP MCP 连接器（PID 公式端口优先 + 监听端口兜底）。
 */
export const PKPM_HTTP_MCP_SPECS: Array<{ serverName: string } & DesktopServerSpec> = [
  {
    serverName: "pkpmmcp",
    productName: "PKPM（主模型 PMCAD）",
    exeName: "PKPMMain.exe",
    exeSubdir: "Ribbon",
    catalogId: "",
    featurePaths: [],
    exeEnvVars: ["PKPM_EXE_PATH", "PKPM_MAIN_EXE_PATH"],
    rootEnvVars: ["PKPM_HOME", "PKPM_ROOT"],
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "autoStart",
    defaultCmdArgs: ["-PMCAD"],
    skillDir: "PKPM-Link",
    hint: "建一层框架并计算配筋。",
  },
  {
    serverName: "stsmcp",
    productName: "PKPM-STS 钢结构模块",
    exeName: "PKPMMain.exe",
    exeSubdir: "Ribbon",
    catalogId: "",
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "attachOnly",
    skillDir: "PKPM-Link",
    note: "只附着已运行的 STS 模块进程，不自动拉起。",
  },
  {
    serverName: "jccadmcp",
    productName: "PKPM-JCCAD 基础模块",
    exeName: "PKPMMain.exe",
    exeSubdir: "Ribbon",
    catalogId: "",
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "attachOnly",
    skillDir: "PKPM-Link",
    note: "只附着已运行的 JCCAD 模块进程，不自动拉起。",
  },
  {
    serverName: "ssgmcp",
    productName: "PKPM-SSG 模块",
    exeName: "PKPMMain.exe",
    exeSubdir: "Ribbon",
    catalogId: "",
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "attachOnly",
  },
  {
    serverName: "sausgmcp",
    productName: "SAUSG（构力系 MCP）",
    exeName: "PKPMMain.exe",
    exeSubdir: "Ribbon",
    catalogId: "",
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "attachOnly",
    note: "端口优先由进程 PID 公式推导，回退监听端口反查。",
  },
  {
    serverName: "sausg",
    productName: "SAUSG",
    exeName: "PKPMMain.exe",
    exeSubdir: "Ribbon",
    catalogId: "",
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "attachOnly",
    note: "sausgmcp 的别名入口。",
  },
  {
    serverName: "cae-mcp",
    productName: "PKPM-CAE 通用仿真",
    exeName: "PKPMCae.exe",
    catalogId: "",
    bridge: "mcp",
    pkpmFamily: true,
    connectMode: "attachOnly",
    defaultUrl: "http://127.0.0.1:18889/mcp",
    fixedPort: 18889,
    note: "默认连接 http://localhost:18889/mcp（固定端口 18889）。",
  },
];

export const COM_SERVER_SPECS: Record<string, DesktopServerSpec> = {
  sap2000: {
    productName: "SAP2000",
    exeName: "SAP2000.exe",
    progId: "CSI.SAP2000.API.SapObject",
    catalogId: "sap2000",
    bridge: "com",
    hint: "建一个三层框架并跑模态分析。",
  },
  etabs: {
    productName: "ETABS",
    exeName: "ETABS.exe",
    progId: "CSI.ETABS.API.ETABSObject",
    catalogId: "etabs",
    bridge: "com",
    hint: "按规范定义荷载工况并输出楼层剪力。",
  },
  autocad: {
    productName: "AutoCAD",
    exeName: "acad.exe",
    progId: "AutoCAD.Application",
    catalogId: "autocad",
    bridge: "com",
    hint: "把图纸里墙体所在的图层统一改名。",
  },
  rhino: {
    productName: "Rhino",
    exeName: "Rhino.exe",
    progId: "Rhino.Application",
    catalogId: "rhino",
    bridge: "com",
    hint: "用 RhinoScript 生成一版参数化曲面。",
  },
};

export const LOCAL_API_SERVER_SPECS: Record<string, DesktopServerSpec> = {
  tekla: {
    productName: "Tekla Structures",
    exeName: "TeklaStructures.exe",
    catalogId: "tekla",
    exeEnvVars: ["TEKLA_EXE_PATH"],
    rootEnvVars: ["TEKLA_HOME", "TEKLA_ROOT"],
    bridge: "dotnet",
    note: "只复用已运行且已打开模型的实例，不自动启动；API 为 .NET 程序集（Tekla.Structures），经 Python CLR 调用。",
    hint: "创建一个 H400×200 的梁柱节点。",
  },
  midas: {
    productName: "MIDAS Civil/Gen NX",
    exeName: "MidasCivil.exe",
    catalogId: "midas",
    exeEnvVars: ["MIDAS_EXE_PATH"],
    rootEnvVars: ["MIDAS_HOME", "MIDAS_ROOT"],
    bridge: "http",
    note: "MIDAS 走本地 HTTP API：在软件内「工具 → API → API Settings」配置 Base URL 与 MAPI-Key，连接由 Python 侧完成，不需要端口反查。",
    hint: "查一下当前模型的单位设置。",
  },
  sketchup: {
    productName: "SketchUp",
    exeName: "SketchUp.exe",
    catalogId: "sketchup",
    exeEnvVars: ["SKETCHUP_EXE_PATH"],
    rootEnvVars: ["SKETCHUP_HOME", "SKETCHUP_ROOT"],
    bridge: "ruby",
    note: "经 SketchUp 内插件桥调用 Ruby API；首次连接会自动安装插件，已开着的 SketchUp 需重启一次才连得上。",
    hint: "按尺寸批量生成一组家具组件。",
  },
  staadpro: {
    productName: "STAAD.Pro",
    exeName: "STAADPro.exe",
    catalogId: "staadpro",
    exeEnvVars: ["STAADPRO_EXE_PATH"],
    rootEnvVars: ["STAADPRO_HOME", "STAADPRO_ROOT"],
    bridge: "com",
    note: "经 OpenSTAAD COM（openstaadpy）调用；只挂接已运行并打开模型的实例，不自动启动、不代开文件。",
    hint: "建一个钢框架并做承载力验算。",
  },
  abaqus: {
    productName: "Abaqus",
    exeName: "abaqus.exe",
    catalogId: "abaqus",
    exeEnvVars: ["ABAQUS_EXE_PATH"],
    rootEnvVars: ["ABAQUS_HOME", "ABAQUS_ROOT"],
    bridge: "python",
    note: "通过 Abaqus 自带 Python 连接；启动器随版本改名（如 abq2024.exe），建议用 exePath 或 ABAQUS_EXE_PATH 指定。",
    hint: "提交一个静力分析作业并提取最大应力。",
  },
};

export function listComServerSpecs(): Array<{ serverName: string } & DesktopServerSpec> {
  return Object.entries(COM_SERVER_SPECS).map(([serverName, spec]) => ({ serverName, ...spec }));
}

const extraSpecs = new Map<string, { serverName: string } & DesktopServerSpec>();
const customFactories = new Map<string, LinkFactory>();
const activeLinks = new Map<string, BaseMCPLink>();

function listBuiltinDesktopSpecs(): Array<{ serverName: string } & DesktopServerSpec> {
  const specs = [
    ...MODELING_CORE_SPECS,
    ...PKPM_HTTP_MCP_SPECS,
    ...listComServerSpecs(),
    ...Object.entries(LOCAL_API_SERVER_SPECS).map(([serverName, spec]) => ({ serverName, ...spec })),
  ];
  for (const entry of extraSpecs.values()) {
    if (!specs.some((s) => s.serverName === entry.serverName)) specs.push(entry);
  }
  return specs;
}

export interface DesktopConnectorCatalog {
  specs: Array<{ serverName: string } & DesktopServerSpec>;
  source: "server" | "builtin";
  revision?: string;
  fetchedAt?: string;
}

export function resolveDesktopConnectorCatalog(): DesktopConnectorCatalog {
  return { specs: listBuiltinDesktopSpecs(), source: "builtin" };
}

export function listDesktopServerSpecs(): Array<{ serverName: string } & DesktopServerSpec> {
  return listBuiltinDesktopSpecs();
}

const BRIDGE_LABELS: Record<DesktopServerSpec["bridge"], string> = {
  com: "COM",
  dotnet: ".NET",
  http: "本地 HTTP API",
  ruby: "Ruby 插件",
  python: "自带 Python",
  mcp: "MCP",
};

let cachedFactories: Record<string, LinkFactory> | undefined;
let cachedSpecSignature = "";

function specSignature(): string {
  return [...extraSpecs.keys()].sort().join("|") + "#" + [...customFactories.keys()].sort().join("|");
}

function linkFactories(): Record<string, LinkFactory> {
  const sig = specSignature();
  if (cachedFactories && cachedSpecSignature === sig) return cachedFactories;

  const map: Record<string, LinkFactory> = {};
  for (const spec of listBuiltinDesktopSpecs()) {
    map[spec.serverName] = spec.bridge === "mcp"
      ? () =>
          bindPortResolver(
            spec.pkpmFamily
              ? new PkpmMcpLink({
                  serverName: spec.serverName,
                  productName: spec.productName,
                  exeName: spec.exeName,
                  exeSubdir: spec.exeSubdir,
                  defaultCmdArgs: spec.defaultCmdArgs,
                  connectMode: spec.connectMode,
                  defaultUrl: spec.defaultUrl,
                  fixedPort: spec.fixedPort,
                  exeEnvVars: spec.exeEnvVars,
                  rootEnvVars: spec.rootEnvVars,
                })
              : new BimBaseLink({
                  serverName: spec.serverName,
                  productName: spec.productName,
                  exeName: spec.exeName,
                  featurePaths: spec.featurePaths ?? [],
                  exeEnvVars: spec.exeEnvVars,
                  rootEnvVars: spec.rootEnvVars,
                  connectMode: spec.connectMode,
                  defaultCmdArgs: spec.defaultCmdArgs,
                  defaultUrl: spec.defaultUrl,
                  fixedPort: spec.fixedPort,
                }),
            spec.serverName,
          )
      : () =>
          new ComSoftwareLink({
            serverName: spec.serverName,
            productName: spec.productName,
            exeName: spec.exeName,
            featurePaths: spec.featurePaths ?? [],
            exeEnvVars: spec.exeEnvVars,
            rootEnvVars: spec.rootEnvVars,
            windowsOnly: true,
            progId: spec.progId,
            bridgeLabel: BRIDGE_LABELS[spec.bridge],
            note: spec.note,
            catalog: { id: spec.catalogId, path: resolveApiCatalogPath(spec.catalogId) },
          });
  }
  for (const [name, factory] of customFactories.entries()) {
    map[name] = factory;
  }
  cachedFactories = map;
  cachedSpecSignature = sig;
  return map;
}

export function invalidateEngineeringFactories(): void {
  cachedFactories = undefined;
}

export function reconcileEngineeringConnections(): string[] {
  const allowed = new Set(listDesktopServerSpecs().map((s) => s.serverName));
  for (const name of customFactories.keys()) allowed.add(name);
  const dropped: string[] = [];
  for (const serverName of [...activeLinks.keys()]) {
    if (!allowed.has(serverName) && disconnectServer(serverName)) dropped.push(serverName);
  }
  return dropped;
}

let freshnessEnforced = false;

export function setEngineeringCatalogFreshnessEnforced(enforced: boolean): void {
  freshnessEnforced = enforced;
}

export function isEngineeringCatalogFreshnessEnforced(): boolean {
  return freshnessEnforced;
}

/** 扩展一个软件规格及可选自定义工厂（宿主集成或测试注入用）。 */
export function registerEngineeringLinkFactory(
  serverName: string,
  factory: LinkFactory,
  spec?: Partial<DesktopServerSpec>,
): void {
  customFactories.set(serverName, factory);
  if (spec) {
    extraSpecs.set(serverName, {
      serverName,
      productName: spec.productName ?? serverName,
      exeName: spec.exeName ?? "unknown.exe",
      catalogId: spec.catalogId ?? "",
      bridge: spec.bridge ?? "mcp",
      ...spec,
    });
  }
  invalidateEngineeringFactories();
}

/** 直接注入一个已连接的 link 实例（测试或宿主预建会话用）。 */
export function registerEngineeringLink(
  serverName: string,
  link: BaseMCPLink,
  spec?: Partial<DesktopServerSpec>,
): void {
  registerEngineeringLinkFactory(serverName, () => link, spec);
  activeLinks.set(serverName, link);
}

export function unregisterEngineeringLink(serverName: string): void {
  if (activeLinks.get(serverName)) disconnectServer(serverName);
  customFactories.delete(serverName);
  extraSpecs.delete(serverName);
  invalidateEngineeringFactories();
}

export function listSupportedServers(): string[] {
  return Object.keys(linkFactories());
}

export async function connectToServer(
  serverName: string,
  options: DiscoveryOverrides = {},
): Promise<ConnectResult> {
  const factory = linkFactories()[serverName];
  if (!factory) {
    return `不支持的服务：${serverName}。可用：${listSupportedServers().join("、")}`;
  }

  const existing = activeLinks.get(serverName);
  if (existing?.isConnected()) return true;

  const link = existing ?? factory();
  activeLinks.set(serverName, link);
  try {
    const result = await link.connect(options);
    if (result !== true) {
      activeLinks.delete(serverName);
      return result;
    }
    return true;
  } catch (error) {
    activeLinks.delete(serverName);
    return `连接 ${serverName} 异常：${error instanceof Error ? error.message : String(error)}`;
  }
}

export function disconnectServer(serverName: string): boolean {
  const link = activeLinks.get(serverName);
  if (!link) return false;
  try {
    link.disconnect();
  } catch {
    // 忽略断开异常
  }
  activeLinks.delete(serverName);
  return true;
}

export function isServerConnected(serverName: string): boolean {
  return activeLinks.get(serverName)?.isConnected() ?? false;
}

export function getActiveLink(serverName: string): BaseMCPLink | undefined {
  const link = activeLinks.get(serverName);
  if (!link) return undefined;
  if (!linkFactories()[serverName]) {
    disconnectServer(serverName);
    return undefined;
  }
  return link;
}

export function getActiveLinks(): Record<string, BaseMCPLink> {
  return Object.fromEntries(activeLinks);
}

export function getConnectedServers(): string[] {
  return [...activeLinks.entries()].filter(([, link]) => link.isConnected()).map(([name]) => name);
}

export function disconnectAll(): void {
  for (const [name] of [...activeLinks.keys()]) disconnectServer(name);
}
