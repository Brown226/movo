/**
 * 工程 MCP 本地提供者（仅在 `engineering` preset 的桌面本地会话中挂载）。
 *
 * 参考 `desktop-native/embedded-browser-provider.mjs` 的会话级 stdio MCP 挂载方式：
 * - 每个符合条件的 agent 会话拥有独立的 `createScope(ctx, agent)`，在其中拉起工程 MCP stdio 子进程；
 * - 会话销毁时通过 `agent.ctx.effect` 自动 dispose scope，关闭 stdio 通道并回收子进程；
 * - 审批完全交给 MOVO 原生权限/审批管线（`tools/pre-execute` 返回 `{ kind: 'ask' }`），
 *   不再在 MCP 进程内部弹确认，保证前端弹窗和审批日志统一。
 */
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import * as McpClient from '@deepseek-ai/dsh-mcp-client'
import { createScope } from '@deepseek-ai/dsh-scope'
import { ENGINEERING_PRESET_ID } from './persona.mjs'

export const name = 'askai-engineering-mcp-provider'
export const inject = ['tools', 'workingDirectory']

const SERVER_NAME = 'engineering'
const TOOL_PREFIX = `mcp__${SERVER_NAME}__`

const READ_ONLY_TOOLS = new Set([
  'list_engineering_software',
  'search_engineering_functions',
  'evaluate_engineering_evidence',
  'list_engineering_scripts',
  'read_engineering_script',
])

// 极端破坏系统/磁盘的操作硬拦截（即使 full 权限也不放行）。
const FORBIDDEN_PATTERNS = [
  /\bformat\s+[a-zA-Z]:/i,
  /\bdel\s+\/[fsq]\S*\s+\/s\s+[a-zA-Z]:\\/i,
  /\bRemove-Item\b[^\r\n]*-Recurse[^\r\n]*[A-Za-z]:\\(?:\s*["']?\s*$|["']?\s*-)/i,
  /\bshutil\.rmtree\s*\(\s*['"][a-zA-Z]:[\\/]+['"]\s*\)/i,
  /\bos\.system\s*\(\s*['"][^'"]*\bshutdown\b/i,
]

const ENGINEERING_TOOL_GUIDANCE = [
  'Engineering Execution Guidance:',
  '- 本会话为工程专用会话。`mcp__engineering__*` 工具在用户本机执行 Python 代码与工程软件 API，而非云端容器。',
  '- 开始操作本机专业软件前先调 `mcp__engineering__list_engineering_software` 或直接 `mcp__engineering__connect_engineering_software` 确认软件状态。',
  '- 编写 API 调用脚本前先通过 `mcp__engineering__search_engineering_functions` 核对函数签名，切勿臆造函数。',
  '- 默认脚本超时 300 秒，可在参数 `timeoutMs` 调整；返回 `worker_reset: true` 时表示 Python 解释器已重启、内存变量已清空。',
  '- 对返回 `True` 或成功的脚本结果，如有建模/修改动作请再回读关键数据验证。',
].join('\n')

function resolveMcpServerPath(config) {
  if (typeof config.mcpServerPath === 'string' && config.mcpServerPath.trim()) return config.mcpServerPath.trim()
  if (process.env.ENGINEERING_MCP_SERVER_PATH) return process.env.ENGINEERING_MCP_SERVER_PATH
  return resolve(dirname(fileURLToPath(import.meta.url)), 'generated', 'engineering-mcp-server.mjs')
}

function isEngineeringAgent(agent) {
  return agent?.session?.header?.agentPreset === ENGINEERING_PRESET_ID
}

function checkForbiddenCode(code) {
  if (typeof code !== 'string') return ''
  for (const pattern of FORBIDDEN_PATTERNS) {
    if (pattern.test(code)) return '脚本包含高危系统破坏指令，已被安全策略拦截'
  }
  return ''
}

export function apply(ctx, config = {}) {
  const workingDirectory = ctx.get('workingDirectory')
  const mcpServerPath = resolveMcpServerPath(config)
  const toolCallTimeoutMs = Number(config.toolCallTimeoutMs) > 0 ? Number(config.toolCallTimeoutMs) : 330_000
  const clients = new Map()

  ctx.on('agent/created', ({ agent }) => {
    if (!isEngineeringAgent(agent)) return
    const state = { status: 'connecting', readyPromise: null }
    clients.set(agent, state)

    let scope
    state.readyPromise = (async () => {
      scope = createScope(ctx, agent)
      agent.ctx.effect(() => async () => {
        clients.delete(agent)
        try { await scope.dispose() } catch { /* best-effort teardown */ }
      }, `${SERVER_NAME}.mcp-scope`)

      // 显式展开 process.env，确保子进程继承 PATH / SYSTEMROOT / TEMP 等 Windows 必需环境变量。
      const env = {
        ...process.env,
        ELECTRON_RUN_AS_NODE: '1',
        ENGINEERING_ASSUME_YES: '1',
      }
      const pythonRuntimeDir = config.pythonRuntimeDir || process.env.PYTHON_RUNTIME_DIR
      const pythonExecutable = config.pythonExecutable || process.env.PYTHON_EXECUTABLE
      const skillsDir = config.skillsDir || process.env.ENGINEERING_SKILLS_DIR
      if (pythonRuntimeDir) env.PYTHON_RUNTIME_DIR = pythonRuntimeDir
      if (pythonExecutable) env.PYTHON_EXECUTABLE = pythonExecutable
      if (skillsDir) env.ENGINEERING_SKILLS_DIR = skillsDir

      let cwd
      if (workingDirectory) {
        cwd = await workingDirectory.ensure(agent, agent.session?.signal)
      }

      await scope.ctx.plugin(McpClient, McpClient.Config({
        transport: 'stdio',
        serverName: SERVER_NAME,
        command: process.execPath,
        args: [mcpServerPath],
        cwd: cwd || process.cwd(),
        ...(Object.keys(env).length ? { env } : {}),
        toolCallTimeoutMs,
        failOnStartupError: true,
        reconnect: { enabled: false },
      }))
      state.status = 'ready'
    })()

    state.readyPromise.catch((error) => {
      state.status = 'error'
      state.errorMessage = String(error?.message || error)
    })
  }, { prepend: true })

  ctx.on('tools/pre-execute', async (exec, next) => {
    if (!exec.name.startsWith(TOOL_PREFIX)) return next()

    const state = exec.agent ? clients.get(exec.agent) : undefined
    if (!state || state.status === 'error') {
      return { kind: 'deny', reason: state?.errorMessage || '工程工具仅在就绪的工程会话中可用' }
    }
    if (state.status !== 'ready') {
      try { await state.readyPromise } catch {}
      if (state.status !== 'ready') {
        return { kind: 'deny', reason: state.errorMessage || '工程 MCP 服务启动失败或仍在初始化' }
      }
    }

    const bareName = exec.name.slice(TOOL_PREFIX.length)
    const args = exec.arguments && typeof exec.arguments === 'object' ? exec.arguments : {}
    const forbidden = checkForbiddenCode(args.code)
    if (forbidden) return { kind: 'deny', reason: forbidden }

    if (READ_ONLY_TOOLS.has(bareName)) return { kind: 'allow' }

    // 统一交回 DSH 审批管线处理（会话 approvalPolicy 为 never / danger-full-access 时由 DSH 自动放行）。
    return {
      kind: 'ask',
      reason: `工程操作「${bareName}」将在用户本机执行，请确认是否允许`,
    }
  })

  ctx.on('system-prompt/assemble', async (_assembly, { agent }, next) => {
    const assembly = await next()
    if (!agent || clients.get(agent)?.status !== 'ready') return assembly
    return {
      ...assembly,
      sections: [
        ...assembly.sections,
        { name: 'deployment:engineering-tool-guidance', order: 86, text: ENGINEERING_TOOL_GUIDANCE },
      ],
    }
  })
}
