import hljs from 'highlight.js/lib/core'
import bash from 'highlight.js/lib/languages/bash'
import css from 'highlight.js/lib/languages/css'
import scss from 'highlight.js/lib/languages/scss'
import less from 'highlight.js/lib/languages/less'
import javascript from 'highlight.js/lib/languages/javascript'
import typescript from 'highlight.js/lib/languages/typescript'
import json from 'highlight.js/lib/languages/json'
import python from 'highlight.js/lib/languages/python'
import sql from 'highlight.js/lib/languages/sql'
import xml from 'highlight.js/lib/languages/xml'
import yaml from 'highlight.js/lib/languages/yaml'
import ini from 'highlight.js/lib/languages/ini'
import c from 'highlight.js/lib/languages/c'
import cpp from 'highlight.js/lib/languages/cpp'
import csharp from 'highlight.js/lib/languages/csharp'
import java from 'highlight.js/lib/languages/java'
import go from 'highlight.js/lib/languages/go'
import rust from 'highlight.js/lib/languages/rust'
import ruby from 'highlight.js/lib/languages/ruby'
import php from 'highlight.js/lib/languages/php'
import swift from 'highlight.js/lib/languages/swift'
import kotlin from 'highlight.js/lib/languages/kotlin'
import dart from 'highlight.js/lib/languages/dart'
import lua from 'highlight.js/lib/languages/lua'
import r from 'highlight.js/lib/languages/r'
import matlab from 'highlight.js/lib/languages/matlab'
import perl from 'highlight.js/lib/languages/perl'
import scala from 'highlight.js/lib/languages/scala'
import dockerfile from 'highlight.js/lib/languages/dockerfile'
import markdown from 'highlight.js/lib/languages/markdown'
import diff from 'highlight.js/lib/languages/diff'
import graphql from 'highlight.js/lib/languages/graphql'
import powershell from 'highlight.js/lib/languages/powershell'
import makefile from 'highlight.js/lib/languages/makefile'
import cmake from 'highlight.js/lib/languages/cmake'
import lisp from 'highlight.js/lib/languages/lisp'
import clojure from 'highlight.js/lib/languages/clojure'
import elixir from 'highlight.js/lib/languages/elixir'
import erlang from 'highlight.js/lib/languages/erlang'
import haskell from 'highlight.js/lib/languages/haskell'
import objectivec from 'highlight.js/lib/languages/objectivec'
import vbnet from 'highlight.js/lib/languages/vbnet'
import protobuf from 'highlight.js/lib/languages/protobuf'
import nginx from 'highlight.js/lib/languages/nginx'
import apache from 'highlight.js/lib/languages/apache'
import groovy from 'highlight.js/lib/languages/groovy'
import julia from 'highlight.js/lib/languages/julia'
import handlebars from 'highlight.js/lib/languages/handlebars'

const languages = {
  bash, css, scss, less, javascript, typescript, json, python, sql, xml, yaml, ini,
  c, cpp, csharp, java, go, rust, ruby, php, swift, kotlin, dart, lua, r, matlab, perl,
  scala, dockerfile, markdown, diff, graphql, powershell, makefile, cmake, lisp, clojure,
  elixir, erlang, haskell, objectivec, vbnet, protobuf, nginx, apache, groovy, julia, handlebars,
}
type LanguageKey = keyof typeof languages
for (const [name, grammar] of Object.entries(languages)) hljs.registerLanguage(name, grammar)

const aliases: Record<string, LanguageKey> = {
  bash: 'bash', sh: 'bash', shell: 'bash', zsh: 'bash', shellscript: 'bash',
  css: 'css', scss: 'scss', less: 'less',
  js: 'javascript', jsx: 'javascript', javascript: 'javascript', mjs: 'javascript', cjs: 'javascript', node: 'javascript',
  json: 'json', jsonc: 'json', json5: 'json',
  py: 'python', python: 'python', python3: 'python',
  sql: 'sql', mysql: 'sql', postgresql: 'sql', postgres: 'sql', sqlite: 'sql',
  ts: 'typescript', tsx: 'typescript', typescript: 'typescript', mts: 'typescript', cts: 'typescript',
  html: 'xml', html5: 'xml', xml: 'xml', xhtml: 'xml', vue: 'xml', svelte: 'xml', svg: 'xml', xsl: 'xml', rss: 'xml', atom: 'xml',
  yml: 'yaml', yaml: 'yaml',
  ini: 'ini', toml: 'ini', conf: 'ini', dotenv: 'ini', env: 'ini', properties: 'ini',
  c: 'c', h: 'c',
  cpp: 'cpp', 'c++': 'cpp', cxx: 'cpp', cc: 'cpp', hpp: 'cpp', hh: 'cpp', hxx: 'cpp',
  csharp: 'csharp', 'c#': 'csharp', cs: 'csharp',
  java: 'java',
  go: 'go', golang: 'go',
  rust: 'rust', rs: 'rust',
  ruby: 'ruby', rb: 'ruby',
  php: 'php',
  swift: 'swift',
  kotlin: 'kotlin', kt: 'kotlin', kts: 'kotlin',
  dart: 'dart',
  lua: 'lua',
  r: 'r',
  matlab: 'matlab',
  perl: 'perl', pl: 'perl',
  scala: 'scala',
  dockerfile: 'dockerfile', docker: 'dockerfile',
  markdown: 'markdown', md: 'markdown',
  diff: 'diff', patch: 'diff',
  graphql: 'graphql', gql: 'graphql',
  powershell: 'powershell', ps1: 'powershell', pwsh: 'powershell',
  makefile: 'makefile', make: 'makefile', mk: 'makefile',
  cmake: 'cmake',
  lisp: 'lisp', cl: 'lisp',
  clojure: 'clojure', cljs: 'clojure',
  elixir: 'elixir', ex: 'elixir', exs: 'elixir',
  erlang: 'erlang', erl: 'erlang',
  haskell: 'haskell', hs: 'haskell',
  objectivec: 'objectivec', objc: 'objectivec', mm: 'objectivec',
  vbnet: 'vbnet', vb: 'vbnet', 'vb.net': 'vbnet',
  protobuf: 'protobuf', proto: 'protobuf',
  nginx: 'nginx',
  apache: 'apache',
  groovy: 'groovy', gradle: 'groovy',
  julia: 'julia', jl: 'julia',
  handlebars: 'handlebars', hbs: 'handlebars', mustache: 'handlebars',
}

export function highlightAssistantCode(code: string, language: string): string | null {
  const grammar = aliases[language.toLowerCase()]
  if (!grammar) return null
  try { return hljs.highlight(code, { language: grammar, ignoreIllegals: true }).value }
  catch { return null }
}
