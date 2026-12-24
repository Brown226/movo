import MarkdownIt from 'markdown-it'
import { defineComponent, h, isVNode, type PropType, type VNodeChild } from 'vue'
import type Token from 'markdown-it/lib/token.mjs'
import AssistantSvgBlock from './AssistantSvgBlock.vue'
import { installAssistantSvgBlocks } from './assistantSvgMarkdown'
import AssistantVisualBlock from './AssistantVisualBlock.vue'
import AssistantDiagram from './charts/AssistantDiagram.vue'
import { diagramFencePending } from './charts/diagramFence'
import MarkdownImage from './MarkdownImage.vue'
import { installMathMarkdown, renderKatex } from './mathMarkdown'
import { enhanceMarkdownTokens, installSafeInlineTags } from './markdownBlockExtras'
import { codeFileExtension, csvFromRows, extractTableRows, markdownTableFromRows } from './markdownTableExport'
import { parseVisualBlock } from './assistantVisualBlocks'
import { normalizeAssistantContent, workspaceFileReference } from '../../utils/assistantMarkdown'
import { t } from '../../composables/i18n'
import { citationReference } from '../../features/execution-v3/domain/evidenceCitations'
import { highlightAssistantCode } from '../../utils/assistantCodeHighlight'
import { copyTextToClipboard } from '../../utils/copyTextToClipboard'
import { saveBlobDownload } from '../../utils/desktopResources'
import 'katex/dist/katex.min.css'

const parser = new MarkdownIt({ html: false, linkify: true, breaks: true, typographer: false })
installAssistantSvgBlocks(parser)
installMathMarkdown(parser)
installSafeInlineTags(parser)
parser.validateLink = value => Boolean(safeUrl(value)) || value.startsWith('sandbox:/') || !/^[a-z][a-z0-9+.-]*:/i.test(value)
const allowedTags = new Set([
  'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'ul', 'ol', 'li',
  'table', 'thead', 'tbody', 'tr', 'th', 'td', 'em', 'strong', 's',
  'u', 'mark', 'sup', 'sub', 'kbd', 'small',
])

type RenderProps = { fileReferences: boolean; artifactPaths: Record<string, string> }
type BlockProps = RenderProps & { streaming: boolean; sourceLines: string[] }
type Frame = {
  tag: string
  attrs: Record<string, unknown>
  children: VNodeChild[]
  task?: boolean
  alert?: string
}

function highlightedCode(source: string, language: string): VNodeChild[] {
  const highlighted = highlightAssistantCode(source, language)
  if (!highlighted || typeof DOMParser === 'undefined') return [source]
  const document = new DOMParser().parseFromString(`<body>${highlighted}</body>`, 'text/html')
  const visit = (node: ChildNode): VNodeChild => {
    if (node.nodeType === 3) return node.textContent || ''
    if (node instanceof HTMLElement && node.tagName === 'SPAN') {
      const name = [...node.classList].find(value => /^hljs-[a-z-]+$/.test(value))
      if (name) return h('span', { class: name }, [...node.childNodes].map(visit))
    }
    return node.textContent || ''
  }
  return [...document.body.childNodes].map(visit)
}

function safeUrl(raw: string): string | null {
  try {
    const url = new URL(raw)
    return ['http:', 'https:'].includes(url.protocol) ? url.href : null
  } catch { return null }
}

function resolveArtifact(target: string, artifactPaths: Record<string, string>): string | null {
  if (Object.prototype.hasOwnProperty.call(artifactPaths, target)) return artifactPaths[target]
  if (!target.startsWith('sandbox:')) return null
  try {
    const clean = decodeURIComponent(target.slice('sandbox:'.length)).replace(/^\/+/, '')
    if (Object.prototype.hasOwnProperty.call(artifactPaths, clean)) return artifactPaths[clean]
    const name = clean.split('/').at(-1) || ''
    if (name && Object.prototype.hasOwnProperty.call(artifactPaths, name)) return artifactPaths[name]
  } catch { /* malformed URI escape: fall through to plain label */ }
  return null
}

function svgIcon(children: VNodeChild[], attrs: Record<string, unknown> = {}) {
  return h('svg', {
    viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.8,
    'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', ...attrs,
  }, children)
}

const copyIcon = () => [
  h('rect', { x: 8, y: 8, width: 11, height: 11, rx: 2 }),
  h('path', { d: 'M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3' }),
]
const checkPath = () => h('path', { d: 'm5 12 4 4L19 6' })

function flashButtonLabel(button: HTMLButtonElement, label: string) {
  const span = button.querySelector<HTMLElement>('.assistant-btn-label')
  if (!span) return
  if (!button.dataset.originalLabel) button.dataset.originalLabel = span.textContent || ''
  span.textContent = label
  button.dataset.copied = 'true'
  window.setTimeout(() => {
    span.textContent = button.dataset.originalLabel || ''
    delete button.dataset.originalLabel
    delete button.dataset.copied
  }, 1600)
}

async function handleCopyCode(button: HTMLButtonElement, code: string) {
  try {
    await copyTextToClipboard(code)
    button.dataset.copied = 'true'
    button.setAttribute('aria-label', t('legacy.copied'))
    button.title = t('legacy.copied')
    window.setTimeout(() => {
      delete button.dataset.copied
      button.setAttribute('aria-label', t('chat.copy_code'))
      button.title = t('chat.copy_code')
    }, 1800)
  } catch {
    button.title = t('chat.code_copy_failed')
  }
}

function handleWrapCode(event: MouseEvent) {
  const button = event.currentTarget as HTMLButtonElement | null
  const block = button?.closest('.assistant-code-block')
  if (!button || !block) return
  const wrapped = block.classList.toggle('is-wrapped')
  button.setAttribute('aria-pressed', String(wrapped))
  button.dataset.active = wrapped ? 'true' : 'false'
}

async function handleDownloadCode(language: string, code: string) {
  await saveBlobDownload(new Blob([code], { type: 'text/plain;charset=utf-8' }), `code.${codeFileExtension(language)}`)
}

function alertIcon(kind: string): VNodeChild {
  if (kind === 'tip') return svgIcon([h('path', { d: 'M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.2 1 2V17h6v-.3c0-.8.4-1.5 1-2A7 7 0 0 0 12 2z' })])
  if (kind === 'warning' || kind === 'caution') return svgIcon([h('path', { d: 'M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01' })])
  if (kind === 'important') return svgIcon([h('circle', { cx: 12, cy: 12, r: 9 }), h('path', { d: 'M12 8v4M12 16h.01' })])
  return svgIcon([h('circle', { cx: 12, cy: 12, r: 9 }), h('path', { d: 'M12 16v-4M12 8h.01' })])
}

function alertLabel(kind: string): string {
  return t(`chat.alert_${kind}`)
}

function inline(tokens: Token[], props: RenderProps): VNodeChild[] {
  const roots: VNodeChild[] = []
  const stack: Array<{ tag: string; attrs: Record<string, unknown>; children: VNodeChild[] }> = []
  const append = (child: VNodeChild) => (stack.at(-1)?.children || roots).push(child)
  for (const token of tokens) {
    if (token.type === 'text') { append(token.content); continue }
    if (token.type === 'softbreak' || token.type === 'hardbreak') { append(h('br')); continue }
    if (token.type === 'math_inline') {
      append(h('span', { class: 'assistant-math-inline', innerHTML: renderKatex(token.content, false) }))
      continue
    }
    if (token.type === 'safe_tag') {
      append(h(token.tag, {}, inline(token.children || [], props)))
      continue
    }
    if (token.type === 'code_inline') {
      const artifact = resolveArtifact(token.content, props.artifactPaths)
      if (artifact) {
        append(h('button', { type: 'button', 'data-artifact-path': artifact, class: 'assistant-inline-code assistant-file-reference' }, token.content))
        continue
      }
      const path = props.fileReferences ? workspaceFileReference(token.content) : null
      append(h('code', { class: path ? 'assistant-inline-code assistant-file-reference' : 'assistant-inline-code', ...(path ? { 'data-workspace-file': path, role: 'button', tabindex: 0 } : {}) }, token.content))
      continue
    }
    if (token.type === 'image') {
      const src = safeUrl(token.attrGet('src') || '')
      if (src) append(h(MarkdownImage, { src, alt: token.content }))
      else append(token.content)
      continue
    }
    if (token.nesting === 1) {
      const tag = token.type === 'link_open' ? 'a' : token.tag
      if (tag === 'a') {
        const target = token.attrGet('href') || ''
        const citation = citationReference(target)
        if (citation) {
          stack.push({ tag: 'button', attrs: { type: 'button', 'data-knowledge-citation': citation, class: 'inline-flex rounded bg-blue-50 px-1 text-xs font-medium text-blue-600', 'aria-label': t('evidence.open_source') }, children: [] })
          continue
        }
        const href = safeUrl(target)
        const artifact = resolveArtifact(target, props.artifactPaths)
        const filePath = !href && !artifact && props.fileReferences ? workspaceFileReference(target) : null
        if (href) stack.push({ tag: 'a', attrs: { href, title: href, target: '_blank', rel: 'noopener noreferrer nofollow' }, children: [] })
        else if (artifact) stack.push({ tag: 'button', attrs: { type: 'button', 'data-artifact-path': artifact, class: 'assistant-inline-link' }, children: [] })
        else if (filePath) stack.push({ tag: 'span', attrs: { class: 'assistant-file-reference', 'data-workspace-file': filePath, role: 'button', tabindex: 0 }, children: [] })
        else stack.push({ tag: 'span', attrs: {}, children: [] })
      } else if (allowedTags.has(tag)) {
        stack.push({ tag, attrs: {}, children: [] })
      }
      continue
    }
    if (token.nesting === -1) {
      const frame = stack.pop()
      if (frame) append(h(frame.tag, frame.attrs, frame.children))
    }
  }
  return roots
}

function renderTable(tableNode: VNodeChild): VNodeChild {
  const findTable = (event: Event): HTMLTableElement | null => {
    const el = event.currentTarget instanceof Element ? event.currentTarget : null
    return el?.closest('.assistant-table-block')?.querySelector('table') || null
  }
  return h('div', { class: 'assistant-table-block' }, [
    h('div', { class: 'assistant-table-toolbar' }, [
      h('button', {
        type: 'button', class: 'assistant-table-btn assistant-table-copy', title: t('chat.table_copy_md'),
        onClick: async (event: MouseEvent) => {
          const button = event.currentTarget as HTMLButtonElement
          const table = findTable(event)
          if (!table) return
          try {
            await copyTextToClipboard(markdownTableFromRows(extractTableRows(table)))
            flashButtonLabel(button, t('legacy.copied'))
          } catch { /* clipboard permission denied: leave label unchanged */ }
        },
      }, [
        svgIcon([...copyIcon()]),
        h('span', { class: 'assistant-btn-label' }, t('chat.table_copy_md')),
      ]),
      h('button', {
        type: 'button', class: 'assistant-table-btn assistant-table-csv', title: t('chat.table_download_csv'),
        onClick: async (event: MouseEvent) => {
          const table = findTable(event)
          if (!table) return
          await saveBlobDownload(new Blob([csvFromRows(extractTableRows(table))], { type: 'text/csv;charset=utf-8' }), 'table.csv')
        },
      }, [
        svgIcon([h('path', { d: 'M12 3v12m0 0 4-4m-4 4-4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2' })]),
        h('span', { class: 'assistant-btn-label' }, t('chat.table_download_csv')),
      ]),
    ]),
    h('div', { class: 'assistant-table-scroll', role: 'region', tabindex: 0, 'aria-label': t('chat.table') }, [tableNode]),
  ])
}

function renderCodeBlock(source: string, language: string): VNodeChild {
  return h('div', { class: 'assistant-code-block', 'data-language': language }, [
    h('div', { class: 'assistant-code-header' }, [
      h('span', { class: 'assistant-code-language' }, language.toUpperCase()),
      h('div', { class: 'assistant-code-actions' }, [
        h('button', {
          class: 'assistant-code-btn assistant-code-wrap', type: 'button', 'aria-pressed': 'false',
          'aria-label': t('chat.code_wrap'), title: t('chat.code_wrap'), onClick: handleWrapCode,
        }, [svgIcon([h('path', { d: 'M3 6h18M3 12h15a3 3 0 1 1 0 6h-4m4 0-2-2m2 2-2 2M3 18h7' })])]),
        h('button', {
          class: 'assistant-code-btn assistant-code-download', type: 'button',
          'aria-label': t('chat.code_download'), title: t('chat.code_download'),
          onClick: () => handleDownloadCode(language, source).catch(() => {}),
        }, [svgIcon([h('path', { d: 'M12 3v12m0 0 4-4m-4 4-4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2' })])]),
        h('button', {
          class: 'assistant-code-btn assistant-code-copy', type: 'button',
          'aria-label': t('chat.copy_code'), title: t('chat.copy_code'),
          onClick: (event: MouseEvent) => handleCopyCode(event.currentTarget as HTMLButtonElement, source),
        }, [
          svgIcon(copyIcon(), { class: 'assistant-code-copy-icon' }),
          svgIcon([checkPath()], { class: 'assistant-code-check-icon' }),
        ]),
      ]),
    ]),
    h('div', { class: 'assistant-code-scroll' }, [h('pre', { class: 'assistant-code-content' }, [h('code', highlightedCode(source, language))])]),
  ])
}

function renderTokens(tokens: Token[], props: BlockProps): VNodeChild[] {
  const roots: VNodeChild[] = []
  const stack: Frame[] = []
  let currentHeading = ''
  let pendingHeading = ''
  const append = (child: VNodeChild) => (stack.at(-1)?.children || roots).push(child)
  for (const token of tokens) {
    if (token.hidden) continue
    if (token.type === 'inline') {
      if (/^h[1-6]$/.test(stack.at(-1)?.tag || '')) pendingHeading = token.content
      for (const child of inline(token.children || [], props)) append(child)
      continue
    }
    if (token.type === 'math_block') {
      append(h('div', { class: 'assistant-math-block' }, [
        h('div', { class: 'assistant-math-body', innerHTML: renderKatex(token.content, true) }),
      ]))
      continue
    }
    if (token.type === 'assistant_svg') { append(h(AssistantSvgBlock, { source: token.content })); continue }
    if (token.type === 'fence' || token.type === 'code_block') {
      const language = (token.info || '').trim().split(/\s+/)[0]?.toLowerCase() || 'text'
      if (language === 'svg' && /<\/svg\s*>\s*$/i.test(token.content)) {
        append(h(AssistantSvgBlock, { source: token.content })); continue
      }
      if (language === 'movo-visual') {
        const block = parseVisualBlock(token.content, currentHeading)
        if (block) { append(h(AssistantVisualBlock, { block })); continue }
      }
      if (language === 'mermaid' || language === 'echarts' || language === 'chart') {
        const closingLine = props.sourceLines[(token.map?.[1] || 0) - 1] || ''
        append(h(AssistantDiagram, { key: `diagram-${token.map?.[0]}`, kind: language, source: token.content, pending: diagramFencePending(token.markup, closingLine, props.streaming) }))
        continue
      }
      append(renderCodeBlock(token.content.replace(/\n$/, ''), language))
      continue
    }
    if (token.type === 'hr') { append(h('hr')); continue }
    if (token.nesting === 1 && allowedTags.has(token.tag)) {
      const attrs: Record<string, unknown> = {}
      if (token.tag === 'ol' && token.attrGet('start')) attrs.start = token.attrGet('start')
      if (token.tag === 'th' || token.tag === 'td') {
        const style = token.attrGet('style') || ''
        const align = /text-align:\s*(left|center|right)/i.exec(style)?.[1]?.toLowerCase()
        if (align) attrs.style = `text-align:${align}`
      }
      const cls = token.attrGet('class')
      if (cls) attrs.class = cls
      const task = typeof token.meta?.task === 'boolean' ? token.meta.task as boolean : undefined
      const alert = typeof token.meta?.alert === 'string' ? token.meta.alert as string : undefined
      stack.push({ tag: token.tag, attrs, children: [], task, alert })
      continue
    }
    if (token.nesting === -1 && allowedTags.has(token.tag)) {
      const frame = stack.pop()
      if (frame) {
        if (frame.tag === 'li' && frame.task !== undefined) {
          const checkbox = h('input', {
            type: 'checkbox', class: 'task-list-checkbox', checked: frame.task, disabled: true,
            'aria-label': frame.task ? t('chat.task_done') : t('chat.task_pending'),
          })
          const first = frame.children[0]
          if (isVNode(first) && first.type === 'p' && Array.isArray(first.children)) first.children.unshift(checkbox)
          else frame.children.unshift(checkbox)
        }
        if (frame.tag === 'blockquote' && frame.alert) {
          frame.children.unshift(h('div', { class: 'assistant-alert-title' }, [alertIcon(frame.alert), h('span', alertLabel(frame.alert))]))
        }
        const node = h(frame.tag, frame.attrs, frame.children)
        append(frame.tag === 'table' ? renderTable(node) : node)
      }
      if (/^h[1-6]$/.test(token.tag)) {
        currentHeading = pendingHeading
        pendingHeading = ''
      }
    }
  }
  return roots
}

export default defineComponent({
  name: 'AssistantMarkdownTree',
  props: {
    content: { type: String, required: true },
    streaming: { type: Boolean, default: false },
    fileReferences: { type: Boolean, default: false },
    artifactPaths: { type: Object as PropType<Record<string, string>>, default: () => ({}) },
  },
  setup(props) {
    return () => {
      const source = normalizeAssistantContent(props.content)
      const tokens = enhanceMarkdownTokens(parser.parse(source, {}))
      return h('div', { class: 'assistant-markdown-tree' }, renderTokens(tokens, { ...props, sourceLines: source.split('\n') }))
    }
  },
})
