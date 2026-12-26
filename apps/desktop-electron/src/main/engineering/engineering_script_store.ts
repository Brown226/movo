import { randomBytes } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, unlinkSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

export interface EngineeringScriptMeta {
  id: string
  name: string
  server: string
  createdAt: string
  updatedAt: string
}

export interface EngineeringScriptItem extends EngineeringScriptMeta {
  code: string
}

interface ScriptIndexFile {
  version: 1
  items: EngineeringScriptMeta[]
}

const MAX_CODE_CHARS = 512 * 1024
const MAX_NAME_CHARS = 80
const ID_PATTERN = /^[a-zA-Z0-9]{8,40}$/

function atomicWriteFileSync(filePath: string, content: string): void {
  const tmp = `${filePath}.tmp-${process.pid}-${randomBytes(3).toString('hex')}`
  writeFileSync(tmp, content, 'utf8')
  renameSync(tmp, filePath)
}

/**
 * 本地工程脚本库存储。
 * 安全设计：脚本文件一律以随机内部 ID 命名为 `<id>.py`，绝不使用用户输入的文件名拼接磁盘路径，
 * 从根本上杜绝 `../` 路径穿越。
 */
export class EngineeringScriptStore {
  constructor(private readonly rootDir: string) {
    mkdirSync(this.rootDir, { recursive: true })
  }

  private get indexPath(): string { return join(this.rootDir, 'index.json') }

  private assertValidId(id: unknown): string {
    const s = String(id ?? '')
    if (!ID_PATTERN.test(s)) throw new Error('非法脚本 ID')
    return s
  }

  private cleanName(name: unknown): string {
    const cleaned = String(name ?? '').replace(/[\r\n\t]/g, ' ').trim().slice(0, MAX_NAME_CHARS)
    return cleaned || '未命名脚本'
  }

  private cleanServer(server: unknown): string {
    const s = String(server ?? '').trim().slice(0, 64)
    return s || 'default'
  }

  private cleanCode(code: unknown): string {
    const s = String(code ?? '')
    if (s.length > MAX_CODE_CHARS) throw new Error(`脚本内容超过 ${MAX_CODE_CHARS / 1024} KB 上限`)
    return s
  }

  private scriptFile(id: string): string {
    return join(this.rootDir, `${this.assertValidId(id)}.py`)
  }

  private readIndex(): EngineeringScriptMeta[] {
    if (!existsSync(this.indexPath)) return this.rebuildIndex()
    try {
      const parsed = JSON.parse(readFileSync(this.indexPath, 'utf8')) as ScriptIndexFile
      if (!Array.isArray(parsed.items)) return this.rebuildIndex()
      const valid = parsed.items.filter(it => it && typeof it.id === 'string' && ID_PATTERN.test(it.id) && existsSync(this.scriptFile(it.id)))
      return valid
    } catch {
      return this.rebuildIndex()
    }
  }

  private rebuildIndex(): EngineeringScriptMeta[] {
    let files: string[] = []
    try {
      files = readdirSync(this.rootDir).filter(f => /^[a-zA-Z0-9]{8,40}\.py$/.test(f))
    } catch {
      return []
    }
    const now = new Date().toISOString()
    const items: EngineeringScriptMeta[] = files.map(file => {
      const id = file.replace(/\.py$/, '')
      return { id, name: id, server: 'default', createdAt: now, updatedAt: now }
    })
    this.writeIndex(items)
    return items
  }

  private writeIndex(items: EngineeringScriptMeta[]): void {
    const payload: ScriptIndexFile = { version: 1, items }
    atomicWriteFileSync(this.indexPath, JSON.stringify(payload, null, 2))
  }

  list(): EngineeringScriptMeta[] {
    return [...this.readIndex()].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
  }

  read(id: string): EngineeringScriptItem {
    const safeId = this.assertValidId(id)
    const meta = this.readIndex().find(it => it.id === safeId)
    if (!meta) throw new Error('脚本不存在或已被删除')
    return { ...meta, code: readFileSync(this.scriptFile(safeId), 'utf8') }
  }

  create(input: { name: string; server?: string; code?: string }): EngineeringScriptItem {
    const now = new Date().toISOString()
    const id = randomBytes(8).toString('hex')
    const meta: EngineeringScriptMeta = {
      id,
      name: this.cleanName(input.name),
      server: this.cleanServer(input.server),
      createdAt: now,
      updatedAt: now,
    }
    const code = this.cleanCode(input.code ?? '')
    atomicWriteFileSync(this.scriptFile(id), code)
    const items = this.readIndex()
    items.push(meta)
    this.writeIndex(items)
    return { ...meta, code }
  }

  update(id: string, patch: { name?: string; server?: string; code?: string }): EngineeringScriptItem {
    const safeId = this.assertValidId(id)
    const items = this.readIndex()
    const idx = items.findIndex(it => it.id === safeId)
    if (idx === -1) throw new Error('脚本不存在或已被删除')
    const current = items[idx]
    const next: EngineeringScriptMeta = {
      ...current,
      ...(patch.name !== undefined ? { name: this.cleanName(patch.name) } : {}),
      ...(patch.server !== undefined ? { server: this.cleanServer(patch.server) } : {}),
      updatedAt: new Date().toISOString(),
    }
    const code = patch.code !== undefined
      ? this.cleanCode(patch.code)
      : readFileSync(this.scriptFile(safeId), 'utf8')
    atomicWriteFileSync(this.scriptFile(safeId), code)
    items[idx] = next
    this.writeIndex(items)
    return { ...next, code }
  }

  delete(id: string): boolean {
    const safeId = this.assertValidId(id)
    const items = this.readIndex()
    const filtered = items.filter(it => it.id !== safeId)
    if (filtered.length === items.length) return false
    const file = this.scriptFile(safeId)
    if (existsSync(file)) unlinkSync(file)
    this.writeIndex(filtered)
    return true
  }

  getStorageDir(): string {
    return this.rootDir
  }
}
