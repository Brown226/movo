/** 桌面主进程暴露的工程工作台 IPC 桥接类型与安全包装（仅在 Electron 桌面端可用）。 */

export interface PythonStatusInfo {
  pythonDir: string | null
  pythonOk: boolean
  pythonVersion: string
  detail: string
}

export interface SoftwareCheckItem {
  id: string
  label: string
  installed: boolean
  running: boolean
  pids: number[]
  channel: 'http-mcp' | 'com' | 'office-ooxml'
  bridge: string
  note: string
}

export interface DiagnosticsReport {
  checkedAt: string
  python: { configuredDir: string | null; ok: boolean; pythonVersion?: string; detail: string }
  software: SoftwareCheckItem[]
}

export interface ScriptMeta {
  id: string
  name: string
  server: string
  createdAt: string
  updatedAt: string
}

export interface ScriptItem extends ScriptMeta {
  code: string
}

export interface ScriptOutputEvent {
  runId: string
  type: 'stdout' | 'stderr' | 'exit'
  data?: string
  exitCode?: number | null
  error?: string
}

interface EngineeringBridge {
  status: () => Promise<PythonStatusInfo>
  diagnose: () => Promise<DiagnosticsReport>
  scriptsList: () => Promise<ScriptMeta[]>
  scriptRead: (id: string) => Promise<ScriptItem>
  scriptCreate: (input: { name: string; server?: string; code?: string }) => Promise<ScriptItem>
  scriptUpdate: (input: { id: string; name?: string; server?: string; code?: string }) => Promise<ScriptItem>
  scriptDelete: (id: string) => Promise<boolean>
  openScriptsFolder: () => Promise<string>
  runScript: (input: { code: string; timeoutMs?: number }) => Promise<{ runId: string }>
  cancelScript: (runId: string) => Promise<boolean>
  onScriptOutput: (listener: (event: ScriptOutputEvent) => void) => () => void
}

export function getEngineeringBridge(): EngineeringBridge {
  const b = (window as unknown as { __ASKAI_ELECTRON__?: { engineering?: EngineeringBridge } }).__ASKAI_ELECTRON__?.engineering
  if (!b) throw new Error('工程工作台仅可在工程桌面客户端中使用')
  return b
}
