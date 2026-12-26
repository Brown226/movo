/**
 * `@huashu/engineering-core` 对外出口。
 */

export type { ConnectResult, DiscoveryOverrides, InjectionResult, McpCapabilitySnapshot } from "./mcp-link/types.js";
export type { McpServerConfig } from "./types.js";

export { isPortOpen, waitForPort, sleep } from "./mcp-link/common.js";
export { BaseMCPLink } from "./mcp-link/base.js";
export { resolveExecutable, candidateRoots, isValidRoot } from "./mcp-link/discovery.js";
export type { DiscoverySource, CandidateRoot, ResolvedExecutable } from "./mcp-link/discovery.js";
export { buildBriefing } from "./mcp-link/briefing.js";

export {
  convertTools,
  toCapabilitySnapshot,
  toInjectionResult,
  findFunctionsByCategory,
  searchFunctions as searchGeneratedFunctions,
  UNGROUPED,
} from "./mcp-link/injection.js";
export type { McpToolDescriptor, GeneratedFunction, ConversionResult } from "./mcp-link/injection.js";

export { functionSearch } from "./mcp-link/function-search.js";
export type {
  FunctionSearchAction,
  FunctionSearchRequest,
  FunctionSearchResult,
} from "./mcp-link/function-search.js";

export {
  PythonWorkerPool,
  BOOTSTRAP,
  RESULT_PREFIX,
  TIMEOUT_RESET_MESSAGE,
  DEFAULT_TIMEOUT_MS,
  DEFAULT_MAX_WORKERS,
} from "./executor/python-pool.js";
export type { PythonWorkerOptions, PythonRunRequest, PythonRunResult } from "./executor/types.js";
export {
  renderInjectionStubs,
  renderInjectionPreamble,
  renderEngineeringHelpers,
  safeParamName,
} from "./executor/inject-stubs.js";
export { renderHostBridge, startHostBridge, bridgeDirName } from "./executor/host-bridge.js";

export { EngineeringExecutor } from "./executor/engineering-executor.js";
export type {
  EngineeringRunRequest,
  EngineeringRunResult,
  EngineeringExecutorOptions,
} from "./executor/engineering-executor.js";

export {
  HttpMcpSession,
  openMcpSession,
  pidToMcpPort,
  probeMcpInitialize,
  resolveMcpPortByPid,
} from "./mcp-link/session.js";
export type { McpSession, McpSessionOptions, ConnectSessionOptions } from "./mcp-link/session.js";
export { findMcpPortByPid, findListeningPortsByPid, rankCandidatePorts } from "./mcp-link/port-lookup.js";
export { findProcessesByExecutable } from "./mcp-link/process-discovery.js";

export {
  MODELING_CORE_SPECS,
  PKPM_HTTP_MCP_SPECS,
  COM_SERVER_SPECS,
  LOCAL_API_SERVER_SPECS,
  listDesktopServerSpecs,
  listSupportedServers,
  connectToServer,
  disconnectServer,
  disconnectAll,
  isServerConnected,
  getActiveLink,
  getConnectedServers,
  registerEngineeringLink,
  registerEngineeringLinkFactory,
  unregisterEngineeringLink,
} from "./mcp-link/registry.js";
export type { DesktopServerSpec } from "./mcp-link/registry.js";

export { BimBaseLink } from "./mcp-link/links/bimbase.js";
export { PkpmMcpLink } from "./mcp-link/links/pkpm.js";
export { ComSoftwareLink } from "./mcp-link/links/com-software.js";
export { loadApiCatalogTools, resolveApiCatalogPath, clearApiCatalogCache } from "./mcp-link/api-catalog.js";
export { listCapabilities } from "./mcp-link/capabilities.js";
export type { EngineeringCapability } from "./mcp-link/capabilities.js";
export { diagnose, probePort } from "./mcp-link/diagnostics.js";
export type { DiagnosticCheck, DiagnosticReport, DiagnoseOptions } from "./mcp-link/diagnostics.js";

export {
  REQUIRED_SPEC_FIELDS,
  preflightSpec,
  describePreflight,
  evaluateEvidence,
  describeVerdict,
  verifiedRun,
  extractCriteria,
} from "./determinism/index.js";
export type {
  AcceptanceCriterion,
  AnalysisSpec,
  EvidenceVerdict,
  PreflightResult,
} from "./determinism/index.js";

export {
  compactMessages,
  findSafeCutoff,
  atomicGroupStarts,
  DEFAULT_TAIL_KEEP,
} from "./context/compaction.js";
export { classifyTool, decidePermission, describeDecision } from "./permission/permission.js";
export type { PermissionMode, DangerLevel, PermissionDecision } from "./permission/permission.js";

export { ENGINEERING_TOOLS, invokeEngineeringTool } from "./tools.js";
export type { EngineeringTool, EngineeringToolCall, EngineeringToolResult } from "./tools.js";
export { listMcpTools, callMcpTool } from "./mcp-adapter.js";
export type { McpToolDefinition, McpToolResult } from "./mcp-adapter.js";
export { startEngineeringMcpServer, engineeringMcpServerConfig } from "./mcp-server.js";
export {
  builtinEngineeringSkillsRoot,
  setEngineeringSkillsRoot,
  listBuiltinEngineeringSkills,
} from "./skills/builtin-skills.js";
