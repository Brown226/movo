import { resolve } from 'node:path'
import { NATIVE_COMPACTION_CONFIG } from '../official-host/compaction-config.mjs'

export const ENGINEERING_PRESET_ID = 'engineering'
export const ENGINEERING_PRESET_LABEL = '工程助手'

export function buildEngineeringPresetRow({ askaiPresetRoot }) {
  const srcRoot = resolve(askaiPresetRoot, '..', '..', 'src')
  return {
    id: `preset-${ENGINEERING_PRESET_ID}`,
    name: '@deepseek-ai/dsh-agent-preset',
    config: {
      id: ENGINEERING_PRESET_ID,
      name: ENGINEERING_PRESET_LABEL,
      description: '连接并驱动本机专业工程软件、执行常驻 Python 工程脚本与生成工程计算书',
      order: 1,
      plugins: [
        {
          id: 'askai-engineering-persona',
          name: resolve(srcRoot, 'engineering', 'persona.mjs'),
        },
        {
          id: 'agent-instructions',
          name: '@deepseek-ai/dsh-agent-instructions',
          config: { maxBytes: 65536 },
        },
        { id: 'time-context', name: '@deepseek-ai/dsh-time-context' },
        {
          id: 'tool-bash',
          name: '@deepseek-ai/dsh-tool-bash',
          disabled: process.platform === 'win32',
        },
        {
          id: 'tool-pwsh',
          name: '@deepseek-ai/dsh-tool-pwsh',
          disabled: process.platform !== 'win32',
        },
        {
          id: 'tool-fs',
          name: '@deepseek-ai/dsh-tool-fs',
          config: { applyPatch: false },
        },
        {
          id: 'tool-fs-search',
          name: '@deepseek-ai/dsh-tool-fs-search',
          config: { sampleOverCapGlobResults: false },
        },
        { id: 'tool-jobs', name: '@deepseek-ai/dsh-tool-jobs' },
        { id: 'skill-filesystem', name: '@deepseek-ai/dsh-skill-filesystem' },
        { id: 'tool-skill', name: '@deepseek-ai/dsh-tool-skill' },
        {
          id: 'compaction',
          name: 'cordis:group',
          group: true,
          isolate: {
            compaction: true,
            toolResultPruner: true,
          },
          config: [
            {
              id: 'compaction-basic',
              name: '@deepseek-ai/dsh-compaction-basic',
              config: { ...NATIVE_COMPACTION_CONFIG },
            },
            { id: 'command-compact', name: '@deepseek-ai/dsh-command-compact' },
            {
              id: 'tool-result-pruner',
              name: '@deepseek-ai/dsh-compaction-tool-result-pruner',
              config: { thresholdChars: 8192, headChars: 4096, tailChars: 1024 },
            },
          ],
        },
        {
          id: 'delegation',
          name: 'cordis:group',
          group: true,
          isolate: { workflowEngine: true },
          config: [
            {
              id: 'tool-subagent-control',
              name: '@deepseek-ai/dsh-tool-subagent-control',
              config: { interrupt: false },
            },
            {
              id: 'tool-subagent',
              name: '@deepseek-ai/dsh-tool-subagent',
              config: {
                provider: 'spawn',
                toolName: 'subagent',
                modelSelection: true,
                modelDiscovery: true,
              },
            },
          ],
        },
        { id: 'tool-ask-user', name: '@deepseek-ai/dsh-tool-ask-user' },
        { id: 'tool-todo', name: '@deepseek-ai/dsh-tool-todo', config: { allowParallelInProgress: true } },
        {
          id: 'tool-web',
          name: '@deepseek-ai/dsh-tool-web',
          config: { fetch: true, searchMaxResults: 8, searchTimeoutMs: 60000 },
        },
        { id: 'present', name: '@deepseek-ai/dsh-tool-present', config: { maxFiles: 8 } },
        { id: 'tool-document', name: '@deepseek-ai/dsh-tool-document' },
        {
          id: 'askai-engineering-mcp-provider',
          name: resolve(srcRoot, 'engineering', 'engineering-mcp-provider.mjs'),
        },
      ],
    },
  }
}
