/**
 * 准备随桌面包分发的便携 CPython 3.12 运行时（纯公开运行时 + 公开 PyPI 依赖，绝不复制任何第三方专有 .pyd）。
 *
 * 用法：
 *   node scripts/prepare-python-runtime.mjs [--source-dir <已解压 CPython 3.12 目录>]
 *   或设置环境变量 PYTHON_RUNTIME_SOURCE_DIR。
 *
 * 未指定源目录时，优先探测本机常见的 Python 3.12 运行时目录；否则从 python.org 下载官方 Windows x64 可安装 ZIP 发行包。
 */
import { spawnSync } from 'node:child_process'
import { copyFileSync, cpSync, createWriteStream, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { resolve, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import https from 'node:https'

const desktopRoot = resolve(fileURLToPath(new URL('..', import.meta.url)))
const repoRoot = resolve(desktopRoot, '..', '..')
const targetDir = resolve(desktopRoot, 'build', 'python-runtime')
const reqFile = resolve(repoRoot, 'apps', 'engineering-core', 'requirements-runtime.txt')

function parseArg(flag) {
  const i = process.argv.indexOf(flag)
  return i >= 0 ? process.argv[i + 1] : undefined
}

function downloadFile(url, dest, redirects = 5) {
  return new Promise((res, rej) => {
    https.get(url, (r) => {
      if (r.statusCode >= 300 && r.statusCode < 400 && r.headers.location && redirects > 0) {
        r.resume()
        return res(downloadFile(r.headers.location, dest, redirects - 1))
      }
      if (r.statusCode !== 200) return rej(new Error(`Download failed HTTP ${r.statusCode}: ${url}`))
      const out = createWriteStream(dest)
      r.pipe(out)
      out.on('finish', () => out.close(() => res(dest)))
    }).on('error', rej)
  })
}

function findPipPython() {
  const candidates = [
    process.env.PYTHON_HOST_BOOTSTRAP,
    'C:/Program Files/Python313/python.exe',
    'C:/Program Files/Python312/python.exe',
  ].filter(Boolean)
  return candidates.find((p) => existsSync(p))
}

async function main() {
  const explicit = parseArg('--source-dir') || process.env.PYTHON_RUNTIME_SOURCE_DIR
  const defaultSourceCandidates = [
    explicit,
    process.env.PYTHON_RUNTIME_DIR,
    // 本机开发环境已有的公开 CPython 3.12.8 运行时目录（只读取其 python.exe/Lib/DLLs 标准运行时文件）
    'D:/Program Files/PKPM Agent/resources/backend/prebuilt/uv_python/cpython-3.12.8-windows-x86_64-none',
    'C:/Python312',
  ].filter(Boolean)

  let sourceDir = defaultSourceCandidates.find((p) => existsSync(join(p, 'python.exe')))

  if (!sourceDir) {
    const version = '3.12.8'
    const zipPath = resolve(desktopRoot, 'build', `python-${version}-embed.zip`)
    mkdirSync(resolve(desktopRoot, 'build'), { recursive: true })
    const url = `https://www.python.org/ftp/python/${version}/python-${version}-embed-amd64.zip`
    console.log('[python-runtime] downloading', url)
    await downloadFile(url, zipPath)
    sourceDir = resolve(desktopRoot, 'build', `python-src-${version}`)
    rmSync(sourceDir, { recursive: true, force: true })
    mkdirSync(sourceDir, { recursive: true })
    run('powershell.exe', ['-NoProfile', '-Command', `Expand-Archive -Path "${zipPath}" -DestinationPath "${sourceDir}" -Force`], desktopRoot)
  }

  if (!existsSync(join(targetDir, 'python.exe')) || process.argv.includes('--force')) {
    console.log(`[python-runtime] copying CPython runtime ${sourceDir} -> ${targetDir}`)
    rmSync(targetDir, { recursive: true, force: true })
    mkdirSync(targetDir, { recursive: true })
    // 只复制标准 CPython 运行时子目录和文件，严禁整目录递归复制未知第三方专有文件
    for (const entry of readdirSync(sourceDir)) {
      if (entry === '.venv' || entry === 'site-packages' || entry.endsWith('.whl')) continue
      cpSync(join(sourceDir, entry), join(targetDir, entry), { recursive: true, force: true })
    }
  }

  // 用目标 Python 3.12 自带的 ensurepip 离线引导 pip，确保安装的是 cp312 编译轮（ABI 匹配，绝不借用宿主 3.13 pip）
  const targetPy = join(targetDir, 'python.exe')
  const marker = join(targetDir, '.runtime-deps-stamp')
  const expectedStamp = String(statSync(reqFile).mtimeMs)
  if (!existsSync(marker) || readFileSync(marker, 'utf8') !== expectedStamp) {
    // 直接用标准库 ensurepip/_bundled 内置的 pip wheel 通过 PYTHONPATH 运行 pip install --target（不污染运行时、无需预装 pip，--target 不受 PEP668 限制）
    const bundledDir = join(targetDir, 'Lib', 'ensurepip', '_bundled')
    const pipWhl = readdirSync(bundledDir).find((f) => /^pip-.*\.whl$/i.test(f))
    if (!pipWhl) throw new Error('Bundled pip wheel not found under Lib/ensurepip/_bundled')
    const pipWhlPath = join(bundledDir, pipWhl)
    const sitePackages = join(targetDir, 'Lib', 'site-packages')
    mkdirSync(sitePackages, { recursive: true })
    console.log('[python-runtime] installing public wheels with bundled pip into', sitePackages)
    runWithEnv(targetPy, [
      '-B', '-m', 'pip', 'install', '--disable-pip-version-check', '--no-warn-script-location',
      '--index-url', process.env.PYPI_INDEX_URL || 'https://mirrors.aliyun.com/pypi/simple/',
      '--timeout', '60', '--retries', '3',
      '--target', sitePackages, '--upgrade', '-r', reqFile,
    ], desktopRoot, { PYTHONPATH: pipWhlPath, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' })

    cleanPycache(sitePackages)
    writeFileSync(marker, expectedStamp, 'utf8')
  }

  // 移除 embeddable 分发自带的 ._pth（存在时会禁用标准 site 机制导致 Lib/site-packages 不被加载！）
  for (const f of readdirSync(targetDir)) {
    if (/python\d+\._pth$/i.test(f)) {
      console.log(`[python-runtime] removing ${f} so Lib/site-packages resolves normally`)
      rmSync(join(targetDir, f))
    }
  }

  // 冒烟验证：全部核心包导入测试
  const smokeCode = [
    'import sys, pydantic, docx, pptx, openpyxl, lxml, latex2mathml, pypdf, numpy, PIL',
    'import win32com.client, comtypes',
    'print("RUNTIME_OK", sys.version.split()[0])',
  ].join('\n')
  run(join(targetDir, 'python.exe'), ['-I', '-B', '-X', 'utf8', '-c', smokeCode], targetDir)
  console.log('[python-runtime] READY:', targetDir)
}

function runWithEnv(cmd, args, cwd, extraEnv) {
  const r = spawnSync(cmd, args, { cwd, stdio: 'inherit', shell: false, env: { ...process.env, ...extraEnv } })
  if (r.status !== 0) {
    console.error(`[python-runtime] command failed (${r.status}): ${cmd} ${args.join(' ')}`)
    process.exit(r.status ?? 1)
  }
}

function run(cmd, args, cwd) {
  const r = spawnSync(cmd, args, { cwd, stdio: 'inherit', shell: false })
  if (r.status !== 0) {
    console.error(`[python-runtime] command failed (${r.status}): ${cmd} ${args.join(' ')}`)
    process.exit(r.status ?? 1)
  }
}

function cleanPycache(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, entry.name)
    if (entry.isDirectory()) {
      if (entry.name === '__pycache__') rmSync(p, { recursive: true, force: true })
      else cleanPycache(p)
    }
  }
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
