import assert from 'node:assert/strict'
import MarkdownIt from 'markdown-it'
import { installMathMarkdown, renderKatex } from '../src/components/chat/mathMarkdown'
import { enhanceMarkdownTokens, installSafeInlineTags } from '../src/components/chat/markdownBlockExtras'
import { codeFileExtension, csvFromRows, markdownTableFromRows } from '../src/components/chat/markdownTableExport'
import { normalizeAssistantContent } from '../src/utils/assistantMarkdown'
import { highlightAssistantCode } from '../src/utils/assistantCodeHighlight'

const md = new MarkdownIt({ html: false, linkify: true, breaks: true })
installMathMarkdown(md)
installSafeInlineTags(md)

// 1. Block math: single-line, multi-line, \[...\]
const blockTokens = md.parse('$$\nE = mc^2\n$$\n\n$$a+b$$\n\n\\[ x^2 \\]\n', {})
const mathBlocks = blockTokens.filter(t => t.type === 'math_block').map(t => t.content)
assert.deepEqual(mathBlocks, ['E = mc^2', 'a+b', 'x^2'])
assert.match(renderKatex('E=mc^2', true), /class="katex/)

// 2. Inline math: $...$, \(...\), currency avoidance
const inline = md.parseInline('公式 $a^2+b^2=c^2$ 与 \\(x+1\\)，价格 $5 和 $10，整型 $2x+1$ 结尾', {})[0]
const mathInlines = (inline.children || []).filter(t => t.type === 'math_inline').map(t => t.content)
assert.deepEqual(mathInlines, ['a^2+b^2=c^2', 'x+1', '2x+1'])
const currencyOnly = md.parseInline('只谈价格 $5 和 $10 元', {})[0]
assert.equal((currencyOnly.children || []).filter(t => t.type === 'math_inline').length, 0)

// 3. Safe inline tags: whitelisted tags tokenized, attributes/scripts rejected
const safeInline = md.parseInline('<u>下划线</u> <mark>**高亮**</mark> <sup>2</sup> <script>alert(1)</script> <u onclick="x">坏</u> </u> <u>未闭合', {})[0]
const safeTags = (safeInline.children || []).filter(t => t.type === 'safe_tag')
assert.deepEqual(safeTags.map(t => t.tag), ['u', 'mark', 'sup'])
assert.equal(safeTags[1].children?.some(t => t.type === 'strong_open'), true)
const unsafeText = md.renderer.render([safeInline], {})
assert.ok(!unsafeText.includes('<u onclick') && !unsafeText.includes('<script>alert'))
assert.ok(!safeTags.some(t => t.content.includes('onclick')))

// 4. Task lists and GFM alerts
const taskTokens = enhanceMarkdownTokens(md.parse('- [ ] 待办\n- [x] 已完成\n', {}))
const taskMeta = taskTokens.filter(t => t.type === 'list_item_open').map(t => t.meta?.task)
assert.deepEqual(taskMeta, [false, true])
const taskInline = taskTokens.find(t => t.type === 'inline')
assert.equal(taskInline?.content, '待办')

const alertTokens = enhanceMarkdownTokens(md.parse('> [!WARNING]\n> 请注意风险\n\n> 普通引用\n', {}))
const alertBlockquote = alertTokens.find(t => t.type === 'blockquote_open')
assert.equal(alertBlockquote?.meta?.alert, 'warning')
const alertInline = alertTokens.find(t => t.type === 'inline')
assert.equal(alertInline?.content, '请注意风险')

// 5. Table export helpers (Markdown pipe escaping + CSV formula guard & BOM)
const mdTable = markdownTableFromRows([['名称', '备注'], ['A|B', 'line1\nline2']])
assert.ok(mdTable.includes('A\\|B') && mdTable.includes('line1 line2') && mdTable.includes('| --- | --- |'))
const csv = csvFromRows([['name', 'val'], ['=SUM(A1:A2)', '+cmd'], ['plain', '"quoted"']])
assert.equal(csv.charCodeAt(0), 0xfeff)
assert.ok(csv.includes('"\'=SUM(A1:A2)"') && csv.includes('"\'\+cmd"') && csv.includes('"""quoted"""'))

// 6. Code extensions & expanded syntax highlighting
assert.equal(codeFileExtension('rust'), 'rs')
assert.equal(codeFileExtension('typescript'), 'ts')
assert.equal(codeFileExtension('python'), 'py')
for (const [lang, code] of [['rust', 'fn main() { let x = 1; }'], ['go', 'package main\nfunc main() {}'], ['java', 'public class A {}'], ['cpp', 'int main() { return 0; }']] as const) {
  const html = highlightAssistantCode(code, lang)
  assert.ok(html && html.includes('hljs-'), `expected ${lang} highlight`)
}

// 7. Consecutive identical table rows / list items are NOT deduplicated
const dedupPreserved = normalizeAssistantContent('| 1 | a |\n| 1 | a |\n\n- 重复\n- 重复')
assert.equal(dedupPreserved.split('\n').filter(l => l === '| 1 | a |').length, 2)
assert.equal(dedupPreserved.split('\n').filter(l => l === '- 重复').length, 2)

console.log('markdown-extras tests passed')
