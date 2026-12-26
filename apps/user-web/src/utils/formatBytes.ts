export function formatBytes(bytes: number, digits = 1): string {
  const value = Number.isFinite(bytes) ? Math.max(0, bytes) : 0
  if (value < 1024) return `${Math.round(value)} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let size = value
  let unit = 'B'
  for (const next of units) {
    size /= 1024
    unit = next
    if (size < 1024) break
  }
  const fixed = size >= 100 ? size.toFixed(0) : size.toFixed(digits)
  return `${fixed} ${unit}`
}
