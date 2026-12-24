import type MarkdownIt from 'markdown-it'
import type Token from 'markdown-it/lib/token.mjs'

const SAFE_INLINE_TAGS = 'u|mark|sup|sub|kbd|small'
const ALERT_KINDS = ['NOTE', 'TIP', 'IMPORTANT', 'WARNING', 'CAUTION'] as const
type AlertKind = (typeof ALERT_KINDS)[number]

/** Only balanced, attribute-less formatting tags are allowed; all other HTML stays escaped. */
export function installSafeInlineTags(parser: MarkdownIt): void {
  parser.inline.ruler.before('html_inline', 'safe_inline_tag', (state, silent) => {
    const match = new RegExp(`^(${SAFE_INLINE_TAGS})>`, 'i').exec(state.src.slice(state.pos + 1, state.posMax))
    if (!match || state.src[state.pos] !== '<') return false
    const tag = match[1].toLowerCase()
    const openLength = match[0].length + 1
    const closeTag = `</${tag}>`
    const innerStart = state.pos + openLength
    const innerEnd = state.src.indexOf(closeTag, innerStart)
    if (innerEnd < innerStart) return false
    if (!silent) {
      const token = state.push('safe_tag', tag, 0)
      token.tag = tag
      token.content = state.src.slice(innerStart, innerEnd)
      const children: Token[] = []
      state.md.inline.parse(token.content, state.md, state.env, children)
      token.children = children
    }
    state.pos = innerEnd + closeTag.length
    return true
  })
}

function stripInlinePrefix(inline: Token, length: number): void {
  inline.content = inline.content.slice(length)
  const children = inline.children || []
  let remaining = length
  while (children.length && remaining > 0) {
    const first = children[0]
    if (first.type !== 'text') break
    const text = first.content || ''
    if (text.length <= remaining) {
      remaining -= text.length
      children.shift()
    } else {
      first.content = text.slice(remaining)
      remaining = 0
    }
  }
  while (children.length && (children[0].type === 'softbreak' || children[0].type === 'hardbreak')) children.shift()
  if (children[0]?.type === 'text') children[0].content = children[0].content.replace(/^[ \t]+/, '')
}

function findFirstInline(tokens: Token[], start: number, openType: string, closeType: string): number {
  let depth = 0
  for (let i = start; i < tokens.length; i += 1) {
    const type = tokens[i].type
    if (type === openType) depth += 1
    else if (type === closeType) {
      depth -= 1
      if (depth <= 0) return -1
    }
    if (type === 'inline') return i
  }
  return -1
}

export function enhanceMarkdownTokens(tokens: Token[]): Token[] {
  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i]
    if (token.type === 'list_item_open') {
      // Only inspect the item's own first paragraph (stop at nested lists).
      let inlineIndex = -1
      for (let j = i + 1; j < tokens.length; j += 1) {
        const t = tokens[j].type
        if (t === 'list_item_close' || t === 'bullet_list_open' || t === 'ordered_list_open') break
        if (t === 'inline') { inlineIndex = j; break }
      }
      if (inlineIndex >= 0) {
        const inline = tokens[inlineIndex]
        const match = /^\[([ xX])\](?:[ \t]+|\n+|$)/.exec(inline.content)
        if (match) {
          const checked = match[1].toLowerCase() === 'x'
          token.meta = { ...(token.meta || {}), task: checked }
          token.attrJoin('class', 'task-list-item')
          stripInlinePrefix(inline, match[0].length)
        }
      }
    } else if (token.type === 'blockquote_open') {
      const inlineIndex = findFirstInline(tokens, i + 1, 'blockquote_open', 'blockquote_close')
      if (inlineIndex < 0) continue
      const inline = tokens[inlineIndex]
      const match = /^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\](?:[ \t]*(?:\n[ \t]*)?)?/i.exec(inline.content)
      if (!match) continue
      const kind = match[1].toUpperCase() as AlertKind
      token.meta = { ...(token.meta || {}), alert: kind.toLowerCase() }
      token.attrJoin('class', `assistant-alert assistant-alert-${kind.toLowerCase()}`)
      stripInlinePrefix(inline, match[0].length)
      const hasContent = (inline.children || []).some(c => c.type !== 'text' || Boolean(c.content.trim()))
      if (!hasContent && tokens[inlineIndex - 1]?.type === 'paragraph_open' && tokens[inlineIndex + 1]?.type === 'paragraph_close') {
        tokens.splice(inlineIndex - 1, 3)
        i -= 1
      }
    }
  }
  return tokens
}
