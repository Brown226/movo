import { ipcMain, shell, type BrowserWindow } from 'electron'
import { EngineeringScriptStore } from './engineering_script_store'
import { probePythonRuntime } from './python_runtime'
import { collectEngineeringDiagnostics } from './engineering_diagnostics'
import { EngineeringScriptRunner } from './script_runner'

export interface EngineeringIpcOptions {
  userDataDir: string
  pythonRuntimeDir: string | null
}

export function registerEngineeringIpc(window: BrowserWindow, options: EngineeringIpcOptions): () => void {
  const store = new EngineeringScriptStore(`${options.userDataDir}/engineering/scripts`)
  let pythonDir = options.pythonRuntimeDir

  ipcMain.handle('engineering:status', async () => {
    const probe = await probePythonRuntime(pythonDir)
    return {
      pythonDir,
      pythonOk: probe.ok,
      pythonVersion: probe.pythonVersion || '',
      detail: probe.detail,
    }
  })
  ipcMain.handle('engineering:probe-python', async () => probePythonRuntime(pythonDir))
  ipcMain.handle('engineering:set-python-dir', async (_event, dir: string | null) => {
    pythonDir = typeof dir === 'string' && dir.trim() ? dir.trim() : pythonDir
    if (pythonDir) process.env.PYTHON_RUNTIME_DIR = pythonDir
    return { pythonDir }
  })
  ipcMain.handle('engineering:diagnose', () => collectEngineeringDiagnostics(pythonDir))

  ipcMain.handle('engineering:scripts-list', () => store.list())
  ipcMain.handle('engineering:script-read', (_e, input: { id: string }) => store.read(input?.id))
  ipcMain.handle('engineering:script-create', (_e, input: { name: string; server?: string; code?: string }) =>
    store.create({ name: input?.name, server: input?.server, code: input?.code }))
  ipcMain.handle('engineering:script-update', (_e, input: { id: string; name?: string; server?: string; code?: string }) =>
    store.update(input?.id, { name: input?.name, server: input?.server, code: input?.code }))
  ipcMain.handle('engineering:script-delete', (_e, input: { id: string }) => store.delete(input?.id))
  const scriptRunner = new EngineeringScriptRunner(() => pythonDir, store.getStorageDir())
  ipcMain.handle('engineering:run-script', (_e, input: { code: string; timeoutMs?: number }) =>
    scriptRunner.start(input || { code: '' }, {
      onEvent: (event) => { if (!window.isDestroyed()) window.webContents.send('engineering:script-output', event) },
    }))
  ipcMain.handle('engineering:cancel-script', (_e, input: { runId: string }) => scriptRunner.cancel(String(input?.runId || '')))
  ipcMain.handle('engineering:open-scripts-folder', () => shell.openPath(store.getStorageDir()))

  return () => {
    for (const ch of [
      'engineering:status', 'engineering:probe-python', 'engineering:set-python-dir',
      'engineering:diagnose', 'engineering:scripts-list', 'engineering:script-read',
      'engineering:script-create', 'engineering:script-update', 'engineering:script-delete',
      'engineering:open-scripts-folder', 'engineering:run-script', 'engineering:cancel-script',
    ]) {
      ipcMain.removeHandler(ch)
    }
    scriptRunner.cancelAll()
    void window
  }
}
