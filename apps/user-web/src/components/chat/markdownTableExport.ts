const EXTENSIONS: Record<string, string> = {
  javascript: 'js', js: 'js', jsx: 'jsx', typescript: 'ts', ts: 'ts', tsx: 'tsx',
  python: 'py', py: 'py', bash: 'sh', sh: 'sh', shell: 'sh', powershell: 'ps1',
  json: 'json', jsonc: 'json', yaml: 'yml', yml: 'yml', toml: 'toml', ini: 'ini',
  css: 'css', scss: 'scss', less: 'less', html: 'html', xml: 'xml', vue: 'vue',
  sql: 'sql', go: 'go', rust: 'rs', java: 'java', kotlin: 'kt', swift: 'swift',
  c: 'c', cpp: 'cpp', 'c++': 'cpp', csharp: 'cs', 'c#': 'cs', cs: 'cs',
  ruby: 'rb', php: 'php', dart: 'dart', lua: 'lua', r: 'r', perl: 'pl',
  dockerfile: 'dockerfile', markdown: 'md', diff: 'diff', graphql: 'graphql',
  htmlbars: 'hbs', handlebars: 'hbs', makefile: 'mk', cmake: 'cmake',
}

export function codeFileExtension(language: string): string {
  return EXTENSIONS[language.trim().toLowerCase()] || 'txt'
}

function escapeCellText(value: string): string {
  return value.replace(/\s+/g, ' ').trim()
}

/** Converts table rows (row 0 = header) to a GFM Markdown table. */
export function markdownTableFromRows(rows: string[][]): string {
  const clean = rows.map(row => row.map(cell => escapeCellText(cell).replace(/\|/g, '\\|')))
  if (!clean.length) return ''
  const width = Math.max(...clean.map(row => row.length))
  const normalized = clean.map(row => Array.from({ length: width }, (_, i) => row[i] || ''))
  const lines = [
    `| ${normalized[0].join(' | ')} |`,
    `| ${Array.from({ length: width }, () => '---').join(' | ')} |`,
    ...normalized.slice(1).map(row => `| ${row.join(' | ')} |`),
  ]
  return lines.join('\n')
}

/** Escapes a CSV cell (RFC 4180 quoting + spreadsheet formula injection guard). */
export function escapeCsvCell(value: string): string {
  let text = value.replace(/\r\n?/g, '\n').trim()
  if (/^[=+\-@]/.test(text)) text = `'${text}`
  return `"${text.replace(/"/g, '""')}"`
}

export function csvFromRows(rows: string[][]): string {
  return `\uFEFF${rows.map(row => row.map(escapeCsvCell).join(',')).join('\r\n')}`
}

export function extractTableRows(table: HTMLTableElement): string[][] {
  return Array.from(table.rows).map(row =>
    Array.from(row.cells).map(cell => (cell.textContent || '').replace(/\s+/g, ' ').trim()),
  ).filter(row => row.some(Boolean))
}
