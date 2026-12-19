// 代码语法高亮（Python / C++ / Java），输出可直接 v-html 的 HTML 片段。
// tag 前缀 tok-*，配色在 styles/main.css 中定义。

const KEYWORDS = {
  python: 'False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' '),
  cpp: 'alignas alignof and asm auto bitand bitor bool break case catch char class const constexpr continue decltype default define delete do double else enum explicit extern false float for friend goto if include inline int long mutable namespace new noexcept not nullptr operator or private protected public register return short signed sizeof static struct swap switch template this throw true try typedef typeid typename union unsigned using vector virtual void volatile wchar_t while xor NULL size_t string'.split(' '),
  java: 'abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import instanceof int interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while true false null String Integer List ArrayList Arrays System'.split(' '),
}

const BUILTINS = {
  python: 'abs all any bool dict enumerate filter float format frozenset input int len list map max min next print range reversed round set sorted str sum tuple type zip'.split(' '),
}

const KW_SETS = {}
const BI_SETS = {}
for (const lang of Object.keys(KEYWORDS)) {
  KW_SETS[lang] = new Set(KEYWORDS[lang])
  BI_SETS[lang] = new Set(BUILTINS[lang] || [])
}

const PY_RE = /#[^\n]*|"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*\b/g
const C_RE = /\/\/[^\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*\b/g

function escapeHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

export function highlightLine(rawLine, lang) {
  const line = rawLine || ''
  const l = KEYWORDS[lang] ? lang : 'python'
  const kw = KW_SETS[l]
  const bi = BI_SETS[l]
  let html = ''
  let start = 0

  const push = (cls, text) => {
    if (!text) return
    html += cls ? `<span class="${cls}">${escapeHtml(text)}</span>` : escapeHtml(text)
  }

  // C++ / Java 预处理指令（#include 等）
  if (l === 'cpp' || l === 'java') {
    const m = /^(\s*)(#[ \t]*[A-Za-z_]\w*)/.exec(line)
    if (m) {
      push(null, m[1])
      push('tok-pre', m[2])
      start = m[0].length
    }
  }

  const rest = line.slice(start)
  const re = l === 'python' ? PY_RE : C_RE
  re.lastIndex = 0
  let last = 0
  let m
  while ((m = re.exec(rest)) !== null) {
    if (m.index > last) push(null, rest.slice(last, m.index))
    const tok = m[0]
    let cls = null
    if (tok.startsWith('#') || tok.startsWith('//')) cls = 'tok-com'
    else if (tok.startsWith('"') || tok.startsWith("'")) cls = 'tok-str'
    else if (/^\d/.test(tok)) cls = 'tok-num'
    else if (kw.has(tok)) cls = 'tok-key'
    else if (bi.has(tok)) cls = 'tok-built'
    else if (rest[m.index + tok.length] === '(') cls = 'tok-fn'
    push(cls, tok)
    last = m.index + tok.length
  }
  if (last < rest.length) push(null, rest.slice(last))
  return html
}
