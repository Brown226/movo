<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { NButton, NInput, NSelect, NTag, NPopconfirm } from 'naive-ui'
import PythonCodeEditor from '../PythonCodeEditor.vue'
import { copyTextToClipboard } from '../../utils/copyTextToClipboard'
import {
  getEngineeringBridge,
  type DiagnosticsReport,
  type ScriptItem,
  type ScriptMeta,
  type SoftwareCheckItem,
} from './workbenchBridge'

const props = defineProps<{
  userId?: string
  mainId?: string
  loggedIn?: boolean
  openConversation?: (id: string) => void
}>()

const bridge = computed(() => {
  try { return getEngineeringBridge() } catch { return null }
})

const diagnostics = ref<DiagnosticsReport | null>(null)
const diagLoading = ref(false)
const diagError = ref('')

const scripts = ref<ScriptMeta[]>([])
const activeId = ref<string | null>(null)
const editName = ref('')
const editServer = ref('default')
const editCode = ref('')
const dirty = ref(false)
const saving = ref(false)
const searchText = ref('')

const notice = ref<{ text: string; kind: 'success' | 'error' | 'info' } | null>(null)
let noticeTimer: ReturnType<typeof setTimeout> | null = null
function notify(text: string, kind: 'success' | 'error' | 'info' = 'success') {
  notice.value = { text, kind }
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.value = null }, 4000)
}

const serverOptions = [
  { label: '纯 Python / Office 计算书（无需特定软件）', value: 'default' },
  { label: 'AutoCAD / CAD（pyautocad / COM）', value: 'autocad' },
  { label: 'PKPM 本体建模（pkpmmcp）', value: 'pkpmmcp' },
  { label: 'PKPM STS 结构计算（stsmcp）', value: 'stsmcp' },
  { label: 'PKPM-CAE 有限元分析（cae-mcp）', value: 'cae-mcp' },
]

const filteredScripts = computed(() => {
  const q = searchText.value.trim().toLowerCase()
  if (!q) return scripts.value
  return scripts.value.filter(s => s.name.toLowerCase().includes(q) || s.server.toLowerCase().includes(q))
})

const statusTone = (item: SoftwareCheckItem): { color: string; bg: string; label: string } => {
  if (item.running) return { color: '#15803d', bg: 'rgba(34,197,94,0.12)', label: '运行中' }
  if (item.installed) return { color: '#1d4ed8', bg: 'rgba(59,130,246,0.10)', label: '已安装未运行' }
  return { color: '#64748b', bg: 'rgba(148,163,184,0.12)', label: '未安装（不影响其他功能）' }
}

async function refreshDiagnostics() {
  if (!bridge.value) {
    diagError.value = '当前环境不是桌面工程客户端，无法读取本机软件状态。'
    return
  }
  diagLoading.value = true
  diagError.value = ''
  try {
    diagnostics.value = await bridge.value.diagnose()
  } catch (e) {
    diagError.value = e instanceof Error ? e.message : String(e)
  } finally {
    diagLoading.value = false
  }
}

async function loadScriptList() {
  if (!bridge.value) return
  try {
    scripts.value = await bridge.value.scriptsList()
  } catch (e) {
    notify('读取脚本列表失败：' + (e instanceof Error ? e.message : String(e)), 'error')
  }
}

function applyItem(item: ScriptItem) {
  activeId.value = item.id
  editName.value = item.name
  editServer.value = item.server
  editCode.value = item.code
  dirty.value = false
}

async function openScript(id: string) {
  if (!bridge.value) return
  if (dirty.value && activeId.value) {
    const ok = await saveCurrent(true)
    if (!ok) return
  }
  try {
    const item = await bridge.value.scriptRead(id)
    applyItem(item)
  } catch (e) {
    notify('打开脚本失败：' + (e instanceof Error ? e.message : String(e)), 'error')
  }
}

async function createScript() {
  if (!bridge.value) return
  if (dirty.value && activeId.value) await saveCurrent(true)
  try {
    const item = await bridge.value.scriptCreate({
      name: '新建工程脚本',
      server: 'default',
      code: '# 在此编写工程 Python 代码\n# 提示：计算结果请使用 print() 输出\nprint("Hello Engineering")\n',
    })
    await loadScriptList()
    applyItem(item)
    notify('已创建新脚本')
  } catch (e) {
    notify('新建失败：' + (e instanceof Error ? e.message : String(e)), 'error')
  }
}

async function saveCurrent(silent = false): Promise<boolean> {
  if (!bridge.value || !activeId.value) return false
  saving.value = true
  try {
    const item = await bridge.value.scriptUpdate({
      id: activeId.value,
      name: editName.value,
      server: editServer.value,
      code: editCode.value,
    })
    dirty.value = false
    await loadScriptList()
    if (!silent) notify('脚本已保存')
    return true
  } catch (e) {
    notify('保存失败：' + (e instanceof Error ? e.message : String(e)), 'error')
    return false
  } finally {
    saving.value = false
  }
}

async function deleteScript(id: string) {
  if (!bridge.value) return
  try {
    await bridge.value.scriptDelete(id)
    if (activeId.value === id) {
      activeId.value = null
      editName.value = ''
      editCode.value = ''
      editServer.value = 'default'
      dirty.value = false
    }
    await loadScriptList()
    notify('脚本已删除')
  } catch (e) {
    notify('删除失败：' + (e instanceof Error ? e.message : String(e)), 'error')
  }
}

async function openFolder() {
  if (!bridge.value) return
  await bridge.value.openScriptsFolder()
}

// ---------------- 本地试跑 ----------------
const running = ref(false)
const consoleText = ref('')
const consoleRef = ref<HTMLElement | null>(null)
let currentRunId = ''
let unsubscribeOutput: (() => void) | null = null

function appendConsole(text: string) {
  if (consoleText.value.length > 200_000) consoleText.value = consoleText.value.slice(-150_000)
  consoleText.value += text
  requestAnimationFrame(() => {
    if (consoleRef.value) consoleRef.value.scrollTop = consoleRef.value.scrollHeight
  })
}

async function runLocal() {
  if (!bridge.value || running.value) return
  consoleText.value = ''
  appendConsole('> 开始本地试跑（独立 Python 进程，实时输出）...\n')
  running.value = true
  currentRunId = ''
  try {
    const res = await bridge.value.runScript({ code: editCode.value, timeoutMs: 120_000 })
    currentRunId = res.runId
  } catch (e) {
    running.value = false
    appendConsole('> 启动失败：' + (e instanceof Error ? e.message : String(e)) + '\n')
  }
}

async function cancelRun() {
  if (!bridge.value || !currentRunId) return
  await bridge.value.cancelScript(currentRunId)
}

async function copyPrompt() {
  if (!editCode.value.trim()) {
    notify('脚本内容为空', 'info')
    return
  }
  const prompt = [
    `请在本机工程环境中执行以下${serverLabel(editServer.value)} Python 脚本，并回读关键结果向我确认执行情况：`,
    '',
    '```python',
    editCode.value,
    '```',
  ].join('\n')
  try {
    await copyTextToClipboard(prompt)
    notify('已复制提示词：请回到工程会话中粘贴发送（由 AI 在工程环境执行并自动审批确认）')
  } catch {
    notify('复制失败，请手动复制脚本内容', 'error')
  }
}

function serverLabel(val: string): string {
  return serverOptions.find(o => o.value === val)?.label || val
}

onMounted(() => {
  void refreshDiagnostics()
  void loadScriptList()
  if (bridge.value) {
    unsubscribeOutput = bridge.value.onScriptOutput((ev) => {
      if (ev.runId !== currentRunId) return
      if (ev.type === 'stdout' && ev.data) appendConsole(ev.data)
      else if (ev.type === 'stderr' && ev.data) appendConsole('[stderr] ' + ev.data)
      else if (ev.type === 'exit') {
        running.value = false
        if (ev.error) appendConsole('\n> ' + ev.error + '\n')
        appendConsole(`\n> 执行结束（退出码 ${ev.exitCode ?? '—'}）\n`)
        currentRunId = ''
      }
    })
  }
})

onBeforeUnmount(() => {
  if (unsubscribeOutput) unsubscribeOutput()
  if (noticeTimer) clearTimeout(noticeTimer)
})
</script>

<template>
  <div class="eng-workbench">
    <header class="eng-header">
      <div>
        <h1 class="eng-title">工程工作台</h1>
        <p class="eng-subtitle">本机工程软件状态监测与 Python 工程脚本库（脚本在此试跑验证后，可复制给 AI 在工程会话中批量执行）</p>
      </div>
      <div class="eng-header-actions">
        <NButton size="small" :loading="diagLoading" @click="refreshDiagnostics">刷新本机状态</NButton>
        <NButton size="small" @click="openFolder">打开脚本目录</NButton>
      </div>
    </header>

    <div v-if="notice" class="eng-notice" :class="'is-' + notice.kind">{{ notice.text }}</div>
    <div v-if="diagError" class="eng-notice is-error">{{ diagError }}</div>

    <!-- 上半区：运行环境与软件连接状态 -->
    <section class="eng-cards-section">
      <div v-if="diagnostics" class="eng-card-grid">
        <div class="eng-card eng-card-python" :class="diagnostics.python.ok ? 'is-ok' : 'is-warn'">
          <div class="eng-card-top">
            <span class="eng-card-name">内置 Python 运行时</span>
            <NTag size="small" :type="diagnostics.python.ok ? 'success' : 'warning'">
              {{ diagnostics.python.ok ? '就绪' : '未就绪' }}
            </NTag>
          </div>
          <div class="eng-card-line">{{ diagnostics.python.pythonVersion ? '版本 ' + diagnostics.python.pythonVersion : diagnostics.python.detail }}</div>
          <div class="eng-card-note">{{ diagnostics.python.detail }}</div>
        </div>

        <div v-for="item in diagnostics.software" :key="item.id" class="eng-card">
          <div class="eng-card-top">
            <span class="eng-card-name">{{ item.label }}</span>
            <span class="eng-badge" :style="{ color: statusTone(item).color, background: statusTone(item).bg }">{{ statusTone(item).label }}</span>
          </div>
          <div class="eng-card-line">{{ item.bridge }}</div>
          <div class="eng-card-note">{{ item.note }}</div>
        </div>
      </div>
      <div v-else class="eng-loading-placeholder">{{ diagLoading ? '正在检测本机运行环境与工程软件...' : '暂无诊断数据' }}</div>
    </section>

    <!-- 下半区：脚本库 -->
    <section class="eng-library">
      <aside class="eng-list-pane">
        <div class="eng-list-head">
          <NInput v-model:value="searchText" size="small" placeholder="搜索脚本名称..." clearable />
          <NButton size="small" type="primary" @click="createScript">新建</NButton>
        </div>
        <div class="eng-script-list">
          <div
            v-for="s in filteredScripts"
            :key="s.id"
            class="eng-script-item"
            :class="{ 'is-active': s.id === activeId }"
            @click="openScript(s.id)"
          >
            <div class="eng-script-name">{{ s.name }}</div>
            <div class="eng-script-meta">{{ s.server }} · {{ (s.updatedAt || '').slice(0, 10) }}</div>
          </div>
          <div v-if="!filteredScripts.length" class="eng-list-empty">暂无脚本，点击右上角「新建」开始沉淀常用模板。</div>
        </div>
      </aside>

      <div class="eng-editor-pane">
        <template v-if="activeId">
          <div class="eng-editor-toolbar">
            <NInput v-model:value="editName" size="small" class="eng-name-input" placeholder="脚本名称" @update:value="dirty = true" />
            <NSelect v-model:value="editServer" size="small" :options="serverOptions" class="eng-server-select" @update:value="dirty = true" />
          </div>
          <div class="eng-editor-box">
            <PythonCodeEditor :model-value="editCode" placeholder="# 输入 Python 代码..." @update:model-value="editCode = $event; dirty = true" />
          </div>
          <div class="eng-editor-actions">
            <div class="eng-actions-left">
              <NButton size="small" type="primary" :loading="saving" @click="saveCurrent(false)">{{ dirty ? '保存（有未保存更改）' : '保存' }}</NButton>
              <NButton size="small" type="success" :disabled="running" @click="runLocal">本地试跑</NButton>
              <NButton v-if="running" size="small" type="warning" @click="cancelRun">停止运行</NButton>
              <NButton size="small" @click="copyPrompt">复制给 AI 执行</NButton>
            </div>
            <NPopconfirm @positive-click="deleteScript(activeId!)">
              <template #trigger>
                <NButton size="small" type="error" quaternary>删除</NButton>
              </template>
              确定删除该脚本？此操作不可恢复。
            </NPopconfirm>
          </div>
          <div class="eng-console-wrap">
            <div class="eng-console-title">本地试跑输出（内置 Python 直接运行，不加载外部软件连接；验证建模 API 请用「复制给 AI 执行」）</div>
            <pre ref="consoleRef" class="eng-console">{{ consoleText || '点击「本地试跑」查看 Python 输出结果...' }}</pre>
          </div>
        </template>
        <div v-else class="eng-empty-editor">
          <div class="eng-empty-inner">
            <h3>选择或新建一个工程脚本</h3>
            <p>在这里可以编写、本地试跑并管理可复用的 Python 工程脚本；需要 AI 帮你调用 PKPM / AutoCAD 等软件接口时，点击「复制给 AI 执行」发送到工程会话。</p>
            <NButton type="primary" size="small" @click="createScript">立即新建第一个脚本</NButton>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.eng-workbench {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 24px 32px;
  background: #f8fafc;
  color: #1e293b;
}
.eng-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.eng-title { margin: 0; font-size: 20px; font-weight: 700; color: #0f172a; }
.eng-subtitle { margin: 6px 0 0; font-size: 13px; color: #64748b; }
.eng-header-actions { display: flex; gap: 8px; }
.eng-notice { margin-top: 12px; padding: 8px 12px; border-radius: 6px; font-size: 13px; }
.eng-notice.is-success { background: #dcfce7; color: #166534; }
.eng-notice.is-error { background: #fee2e2; color: #b91c1c; }
.eng-notice.is-info { background: #e0f2fe; color: #0369a1; }

.eng-cards-section { margin-top: 18px; }
.eng-card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
.eng-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 14px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04); }
.eng-card.is-ok { border-color: #86efac; }
.eng-card.is-warn { border-color: #fcd34d; }
.eng-card-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.eng-card-name { font-size: 14px; font-weight: 600; color: #0f172a; }
.eng-badge { font-size: 11px; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.eng-card-line { margin-top: 8px; font-size: 12px; color: #334155; line-height: 1.5; }
.eng-card-note { margin-top: 4px; font-size: 11px; color: #94a3b8; line-height: 1.4; word-break: break-all; }
.eng-loading-placeholder { padding: 20px; color: #64748b; font-size: 13px; }

.eng-library { margin-top: 20px; display: flex; gap: 14px; height: 680px; min-height: 520px; }
.eng-list-pane { width: 270px; flex-shrink: 0; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; display: flex; flex-direction: column; overflow: hidden; }
.eng-list-head { padding: 10px; display: flex; gap: 8px; border-bottom: 1px solid #f1f5f9; }
.eng-script-list { flex: 1; overflow-y: auto; padding: 6px; }
.eng-script-item { padding: 10px 10px; border-radius: 6px; cursor: pointer; margin-bottom: 4px; border: 1px solid transparent; }
.eng-script-item:hover { background: #f1f5f9; }
.eng-script-item.is-active { background: #eff6ff; border-color: #bfdbfe; }
.eng-script-name { font-size: 13px; font-weight: 600; color: #1e293b; }
.eng-script-meta { margin-top: 4px; font-size: 11px; color: #94a3b8; }
.eng-list-empty { padding: 16px 10px; font-size: 12px; color: #94a3b8; line-height: 1.6; }

.eng-editor-pane { flex: 1; min-width: 0; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; display: flex; flex-direction: column; overflow: hidden; }
.eng-editor-toolbar { padding: 10px 12px; display: flex; gap: 10px; border-bottom: 1px solid #f1f5f9; }
.eng-name-input { width: 240px; flex-shrink: 0; }
.eng-server-select { flex: 1; min-width: 0; }
.eng-editor-box { height: 300px; flex-shrink: 0; border-bottom: 1px solid #e2e8f0; background: #0f172a; }
.eng-editor-box :deep(.python-code-editor) { height: 300px; }
.eng-editor-actions { padding: 8px 12px; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.eng-actions-left { display: flex; gap: 8px; flex-wrap: wrap; }
.eng-console-wrap { flex: 1; min-height: 0; display: flex; flex-direction: column; border-top: 1px solid #f1f5f9; }
.eng-console-title { padding: 6px 12px; font-size: 11px; color: #64748b; background: #f8fafc; border-bottom: 1px solid #e2e8f0; }
.eng-console { flex: 1; margin: 0; padding: 10px 12px; overflow: auto; background: #0f172a; color: #e2e8f0; font-family: Consolas, Menlo, monospace; font-size: 12px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.eng-empty-editor { flex: 1; display: flex; align-items: center; justify-content: center; }
.eng-empty-inner { max-width: 460px; text-align: center; color: #64748b; }
.eng-empty-inner h3 { margin: 0 0 8px; color: #1e293b; font-size: 16px; }
.eng-empty-inner p { font-size: 13px; line-height: 1.7; margin: 0 0 16px; }
</style>
