import katex from 'katex'
import type MarkdownIt from 'markdown-it'

function escapedAt(source: string, index: number): boolean {
  let slashes = 0
  for (let i = index - 1; i >= 0 && source[i] === '\\'; i -= 1) slashes += 1
  return slashes % 2 === 1
}

/** Renders model-provided LaTeX to KaTeX HTML with trust disabled and macro limits. */
export function renderKatex(source: string, displayMode: boolean): string {
  try {
    return katex.renderToString(source.trim(), {
      displayMode,
      throwOnError: false,
      strict: 'ignore',
      trust: false,
      output: 'html',
      maxSize: 50,
      maxExpand: 100,
    })
  } catch {
    const escaped = source.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    return `<code class="katex-error">${escaped}</code>`
  }
}

export function installMathMarkdown(parser: MarkdownIt): void {
  // Block $$...$$ and \[...\]
  parser.block.ruler.before('fence', 'math_block', (state, startLine, endLine, silent) => {
    if (state.sCount[startLine] - state.blkIndent >= 4) return false
    const start = state.bMarks[startLine] + state.tShift[startLine]
    const max = state.eMarks[startLine]
    const firstLine = state.src.slice(start, max)
    let open = ''
    let close = ''
    if (firstLine.startsWith('$$')) { open = '$$'; close = '$$' }
    else if (firstLine.startsWith('\\[')) { open = '\\['; close = '\\]' }
    else return false

    // Single-line block: $$E=mc^2$$ or \[ E=mc^2 \]
    const lastClose = firstLine.lastIndexOf(close)
    if (lastClose > open.length && firstLine.slice(lastClose + close.length).trim() === '') {
      if (silent) return true
      const token = state.push('math_block', 'math', 0)
      token.block = true
      token.content = firstLine.slice(open.length, lastClose).trim()
      token.map = [startLine, startLine + 1]
      token.markup = open
      state.line = startLine + 1
      return true
    }

    let closingLine = -1
    for (let line = startLine + 1; line < endLine; line += 1) {
      const lineText = state.src.slice(state.bMarks[line] + state.tShift[line], state.eMarks[line])
      const idx = lineText.lastIndexOf(close)
      if (idx >= 0 && lineText.slice(idx + close.length).trim() === '') {
        closingLine = line
        break
      }
    }
    if (closingLine < 0) return false
    if (silent) return true
    const parts: string[] = []
    for (let line = startLine; line <= closingLine; line += 1) {
      const lineStart = state.bMarks[line] + state.tShift[line]
      const lineEnd = state.eMarks[line]
      let lineText = state.src.slice(lineStart, lineEnd)
      if (line === startLine) lineText = lineText.slice(open.length)
      if (line === closingLine) lineText = lineText.slice(0, lineText.lastIndexOf(close))
      parts.push(lineText)
    }
    const token = state.push('math_block', 'math', 0)
    token.block = true
    token.content = parts.join('\n').trim()
    token.map = [startLine, closingLine + 1]
    token.markup = open
    state.line = closingLine + 1
    return true
  }, { alt: ['paragraph', 'reference', 'blockquote'] })

  // Inline $...$ — avoids currency patterns like "$5 和 $10" or "$5.00".
  parser.inline.ruler.before('escape', 'math_inline_dollar', (state, silent) => {
    const start = state.pos
    if (state.src[start] !== '$' || state.src[start + 1] === '$') return false
    const next = state.src[start + 1]
    if (!next || /\s/.test(next)) return false
    const openingIsDigit = /[0-9]/.test(next)
    for (let pos = start + 1; pos < state.posMax; pos += 1) {
      const char = state.src[pos]
      if (char === '\n') return false
      if (char === '\\') { pos += 1; continue }
      if (char !== '$' || escapedAt(state.src, pos)) continue
      const prev = state.src[pos - 1]
      const after = state.src[pos + 1] || ''
      if (/\s/.test(prev) || after === '$' || /[0-9]/.test(after)) continue
      const content = state.src.slice(start + 1, pos)
      if (!content.trim()) return false
      if (openingIsDigit && /\s/.test(content)) return false
      if (!silent) {
        const token = state.push('math_inline', 'math', 0)
        token.content = content
        token.markup = '$'
      }
      state.pos = pos + 1
      return true
    }
    return false
  })

  // Inline \(...\)
  parser.inline.ruler.before('escape', 'math_inline_paren', (state, silent) => {
    const start = state.pos
    if (!state.src.startsWith('\\(', start)) return false
    for (let pos = start + 2; pos < state.posMax - 1; pos += 1) {
      if (state.src[pos] === '\n' && state.src[pos + 1] === '\n') return false
      if (state.src.startsWith('\\)', pos) && !escapedAt(state.src, pos)) {
        const content = state.src.slice(start + 2, pos)
        if (!content.trim()) return false
        if (!silent) {
          const token = state.push('math_inline', 'math', 0)
          token.content = content
          token.markup = '\\('
        }
        state.pos = pos + 2
        return true
      }
    }
    return false
  })
}
