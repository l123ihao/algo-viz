'use strict';

/* ================= 常量与状态 ================= */
const NS = 'http://www.w3.org/2000/svg';

const KEYWORDS = {
  python: 'False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' '),
  cpp: 'alignas alignof and asm auto bitand bitor bool break case catch char class const constexpr continue decltype default define delete do double else enum explicit extern false float for friend goto if include inline int long mutable namespace new noexcept not nullptr operator or private protected public register return short signed sizeof static struct swap switch template this throw true try typedef typeid typename union unsigned using vector virtual void volatile wchar_t while xor NULL size_t string'.split(' '),
  java: 'abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import instanceof int interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while true false null String Integer List ArrayList Arrays System'.split(' '),
};
const BUILTINS = {
  python: 'abs all any bool dict enumerate filter float format frozenset input int len list map max min next print range reversed round set sorted str sum tuple type zip'.split(' '),
};

const state = {
  templates: [],
  current: null,
  lang: 'python',
  run: null,
  playTimer: null,
};

const els = {
  list: document.getElementById('template-list'),
  code: document.getElementById('code'),
  highlight: document.getElementById('highlight'),
  gutter: document.getElementById('gutter'),
  nums: document.getElementById('nums'),
  target: document.getElementById('target'),
  nums2: document.getElementById('nums2'),
  btnRun: document.getElementById('btn-run'),
  btnBack: document.getElementById('btn-back'),
  btnStep: document.getElementById('btn-step'),
  btnPlay: document.getElementById('btn-play'),
  btnStop: document.getElementById('btn-stop'),
  btnRandNums: document.getElementById('btn-rand-nums'),
  btnRandTarget: document.getElementById('btn-rand-target'),
  btnRandNums2: document.getElementById('btn-rand-nums2'),
  status: document.getElementById('status'),
  canvas: document.getElementById('canvas'),
  floatLines: document.getElementById('float-lines'),
  vars: document.getElementById('vars'),
  log: document.getElementById('log'),
  langTag: document.getElementById('lang-tag'),
  speed: document.getElementById('speed'),
  speedVal: document.getElementById('speed-val'),
};

/* ================= 工具 ================= */
const $ = (sel) => document.querySelector(sel);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
  const res = await fetch(path, opts);
  return res.json();
}

function setStatus(text) { els.status.textContent = text; }
function log(text, cls) {
  const div = document.createElement('div');
  if (cls) div.className = cls;
  div.textContent = text;
  els.log.appendChild(div);
  els.log.scrollTop = els.log.scrollHeight;
}
function clearLog() { els.log.innerHTML = ''; }

function setButtons(running) {
  els.btnRun.disabled = running;
  els.btnStep.disabled = !running;
  els.btnPlay.disabled = !running;
  els.btnStop.disabled = !running;
  updateBackButton();
}
function updateBackButton() {
  const run = state.run;
  els.btnBack.disabled = !(run && run.cursor > 0);
}

/* ================= 随机数据生成 ================= */
function randInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}
function genRandomNums(count) {
  count = count || randInt(6, 10);
  const arr = [];
  for (let i = 0; i < count; i++) arr.push(randInt(1, 99));
  return arr;
}
function fillRandNums(inputEl) {
  const arr = genRandomNums();
  inputEl.value = arr.join(' ');
  log('[随机] 生成数组：' + arr.join(' '), 'ok');
}
function fillRandTarget() {
  const numsStr = els.nums.value.trim();
  if (!numsStr) { fillRandNums(els.nums); }
  const arr = els.nums.value.trim().split(/\s+/).map(Number).filter((n) => !isNaN(n));
  if (!arr.length) { els.target.value = String(randInt(1, 99)); return; }
  // 50% 概率从数组里选（保证能找到），50% 随机
  if (Math.random() < 0.5) {
    els.target.value = String(arr[randInt(0, arr.length - 1)]);
  } else {
    els.target.value = String(randInt(1, 99));
  }
  log('[随机] target = ' + els.target.value, 'ok');
}

/* ================= 模板列表 ================= */
async function loadTemplates() {
  state.templates = await api('/api/templates');
  const groups = { python: [], cpp: [], java: [] };
  for (const t of state.templates) {
    if (t.lang === 'cpp') groups.cpp.push(t);
    else if (t.lang === 'java') groups.java.push(t);
    else groups.python.push(t);
  }
  const names = { python: 'Python', cpp: 'C++', java: 'Java' };
  for (const g of ['python', 'cpp', 'java']) {
    if (!groups[g].length) continue;
    const title = document.createElement('div');
    title.className = 'tpl-group';
    title.textContent = names[g];
    els.list.appendChild(title);
    for (const t of groups[g]) {
      const div = document.createElement('div');
      div.className = 'tpl-item';
      div.textContent = t.name.replace(/^(Python|C\+\+|Java) - /, '');
      div.onclick = () => selectTemplate(t);
      els.list.appendChild(div);
      t._el = div;
    }
  }
  if (state.templates.length) selectTemplate(state.templates[0]);
}

function selectTemplate(t) {
  state.current = t;
  state.lang = t.lang;
  for (const x of state.templates) x._el.classList.toggle('active', x === t);
  els.code.value = t.code;
  els.nums.value = t.nums;
  els.target.value = t.target;
  els.nums2.value = t.nums2 || '';
  els.langTag.textContent = t.lang;
  refreshEditor();
  clearSvg();
  setStatus('已载入：' + t.name);
  clearLog();
  log('[就绪] ' + t.name + '（' + (t.lang === 'python' ? '真执行' : '真执行/模拟') + '）', 'ok');
}

/* ================= 代码编辑器 ================= */
function highlightLine(line, lang) {
  const protect = [];
  const push = (html) => { protect.push(html); return '\u0000' + (protect.length - 1) + '\u0000'; };
  let s = escapeHtml(line);
  // 注释
  s = s.replace(/(#[^\n]*|\/\/[^\n]*)/, (m) => push('<span class="tok-com">' + m + '</span>'));
  // 字符串
  s = s.replace(/("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')/g, (m) => push('<span class="tok-str">' + m + '</span>'));
  // 数字
  s = s.replace(/\b(\d+(?:\.\d+)?)\b/g, (m) => push('<span class="tok-num">' + m + '</span>'));
  // 关键字
  const kws = KEYWORDS[lang] || [];
  if (kws.length) {
    s = s.replace(new RegExp('\\b(' + kws.join('|') + ')\\b', 'g'),
      (m) => push('<span class="tok-key">' + m + '</span>'));
  }
  // 内置
  const bts = BUILTINS[lang] || [];
  if (bts.length) {
    s = s.replace(new RegExp('\\b(' + bts.join('|') + ')\\b', 'g'),
      (m) => push('<span class="tok-built">' + m + '</span>'));
  }
  // 函数名
  s = s.replace(/\b([A-Za-z_]\w*)(?=\s*\()/g, (m) => push('<span class="tok-fn">' + m + '</span>'));
  // 还原占位符
  s = s.replace(/\u0000(\d+)\u0000/g, (m, i) => protect[+i]);
  return s;
}

function refreshEditor() {
  const code = els.code.value;
  const lines = code.split('\n');
  const html = lines.map((l, i) =>
    '<div class="line" data-line="' + (i + 1) + '">' + (highlightLine(l, state.lang) || '&nbsp;') + '</div>'
  ).join('');
  els.highlight.innerHTML = html;
  els.gutter.innerHTML = lines.map((_, i) => i + 1).join('<br>');
  syncScroll();
}

function highlightCodeLine(lineno) {
  const prev = els.highlight.querySelector('.current-line');
  if (prev) prev.classList.remove('current-line');
  const div = els.highlight.querySelector('[data-line="' + lineno + '"]');
  if (div) {
    div.classList.add('current-line');
    div.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
}

function syncScroll() {
  els.highlight.scrollTop = els.code.scrollTop;
  els.highlight.scrollLeft = els.code.scrollLeft;
  els.gutter.scrollTop = els.code.scrollTop;
}

els.code.addEventListener('scroll', syncScroll);
els.code.addEventListener('input', () => {
  refreshEditor();
  if (state.run) return;         // 运行中编辑器锁定
});
els.speed.addEventListener('input', () => {
  els.speedVal.textContent = (els.speed.value / 1000).toFixed(2) + 's';
});

/* ================= SVG 渲染 ================= */
function svgEl(name, attrs, text) {
  const node = document.createElementNS(NS, name);
  for (const k in attrs) node.setAttribute(k, attrs[k]);
  if (text !== undefined) node.textContent = text;
  return node;
}
function clearSvg() {
  els.canvas.innerHTML = '';
  els.floatLines.textContent = '';
}

function renderEvent(evt) {
  if (evt.render) renderState(evt.render);
  if (evt.variables) renderVars(evt.variables);
  if (evt.type === 'line') {
    const lineno = state.run && state.run.line_map
      ? (state.run.line_map[evt.lineno] || evt.lineno) : evt.lineno;
    highlightCodeLine(lineno);
    setStatus('第 ' + (evt.seq + 1) + ' 步 — 黄色高亮行 = 下一步将要执行');
  }
}

function renderState(st) {
  clearSvg();
  els.floatLines.textContent = (st.float_lines || []).join('    ');
  const hasCallStack = st.call_stack && st.call_stack.length;
  const viewBottom = hasCallStack ? 330 : 420;
  if (st.kind === 'array') renderArray(st.arr, st.pointers, st.highlight, 40);
  else if (st.kind === 'linked_list') renderChains(st.chains, st.pointers, false);
  else if (st.kind === 'linked_list_two') renderChains(st.chains, st.pointers, true);
  else if (st.kind === 'stack') renderStack(st.stack, viewBottom - 30);
  else if (st.kind === 'array_stack') {
    renderArray(st.arr, st.pointers, st.highlight, 20);
    renderStack(st.stack, viewBottom - 30, 220);
  } else {
    els.canvas.appendChild(svgEl('text', { x: 410, y: 210, 'text-anchor': 'middle', fill: '#7c8db0', 'font-size': 16 }, '当前没有可绘制的数组 / 链表 / 栈'));
  }
  if (hasCallStack) renderCallStack(st.call_stack, viewBottom);
}

function renderCallStack(callStack, yTop) {
  const n = callStack.length;
  els.canvas.appendChild(svgEl('text', {
    x: 20, y: yTop + 6, 'text-anchor': 'start',
    fill: '#7c8db0', 'font-size': 12, 'font-weight': 'bold',
  }, '递归调用栈（深度 ' + n + '，栈顶在右）'));
  const frameH = 44;
  const frameY = yTop + 14;
  const maxFrames = 12;
  const display = callStack.slice(-maxFrames);
  const frameW = Math.min(120, Math.max(56, (780) / display.length));
  const gap = 6;
  const totalW = display.length * frameW + (display.length - 1) * gap;
  const x0 = Math.max(20, (820 - totalW) / 2);
  display.forEach((frame, i) => {
    const x = x0 + i * (frameW + gap);
    const isTop = i === display.length - 1;
    const args = frame.args || {};
    const argStr = Object.keys(args).map((k) => k + '=' + JSON.stringify(args[k])).join(', ');
    els.canvas.appendChild(svgEl('rect', {
      x, y: frameY, width: frameW, height: frameH, rx: 6,
      fill: isTop ? '#1a3a5c' : '#0f1729',
      stroke: isTop ? '#4fc3f7' : '#2c3d61', 'stroke-width': 2,
    }));
    els.canvas.appendChild(svgEl('text', {
      x: x + frameW / 2, y: frameY + 18, 'text-anchor': 'middle',
      fill: isTop ? '#4fc3f7' : '#7c8db0', 'font-size': 10, 'font-family': 'Consolas', 'font-weight': 'bold',
    }, 'solve'));
    const text = argStr.length > 14 ? argStr.substring(0, 13) + '…' : argStr;
    els.canvas.appendChild(svgEl('text', {
      x: x + frameW / 2, y: frameY + 34, 'text-anchor': 'middle',
      fill: '#dbe4f3', 'font-size': 11, 'font-family': 'Consolas',
    }, text || '()'));
    if (isTop) {
      els.canvas.appendChild(svgEl('text', {
        x: x + frameW / 2, y: frameY - 4, 'text-anchor': 'middle',
        fill: '#4fc3f7', 'font-size': 10, 'font-weight': 'bold',
      }, '▲ 当前'));
    }
  });
}

function renderArray(arr, pointers, highlight, yTop) {
  const n = arr.length;
  if (!n) {
    els.canvas.appendChild(svgEl('text', { x: 410, y: yTop + 40, 'text-anchor': 'middle', fill: '#7c8db0', 'font-size': 16 }, '数组为空'));
    return;
  }
  const margin = 36, gap = 6;
  const boxW = Math.max(18, Math.min(88, (820 - 2 * margin - (n - 1) * gap) / n));
  const boxH = 48;
  const totalW = n * boxW + (n - 1) * gap;
  const x0 = (820 - totalW) / 2;
  const hl = new Set(highlight || []);
  for (let i = 0; i < n; i++) {
    const x = x0 + i * (boxW + gap);
    const isHl = hl.has(i);
    els.canvas.appendChild(svgEl('rect', {
      x, y: yTop, width: boxW, height: boxH, rx: 8,
      fill: isHl ? '#3a2f10' : '#0f1729',
      stroke: isHl ? '#e0a800' : '#2c3d61', 'stroke-width': 2,
    }));
    els.canvas.appendChild(svgEl('text', {
      x: x + boxW / 2, y: yTop + boxH / 2 + 5, 'text-anchor': 'middle',
      fill: '#dbe4f3', 'font-size': boxW < 34 ? 12 : 15, 'font-family': 'Consolas',
      'font-weight': 'bold',
    }, String(arr[i])));
    els.canvas.appendChild(svgEl('text', {
      x: x + boxW / 2, y: yTop + boxH + 16, 'text-anchor': 'middle',
      fill: '#4d5e80', 'font-size': 11, 'font-family': 'Consolas',
    }, String(i)));
  }
  // 指针
  const byIndex = {};
  for (const p of (pointers || [])) {
    const [name, idx, color] = p;
    if (idx < 0 || idx >= n) continue;
    (byIndex[idx] = byIndex[idx] || []).push({ name, color });
  }
  const arrowBase = yTop + boxH + 30;
  for (const idx in byIndex) {
    const x = x0 + (+idx) * (boxW + gap) + boxW / 2;
    byIndex[idx].forEach((p, k) => {
      const startX = x + (k - (byIndex[idx].length - 1) / 2) * 26;
      const endY = arrowBase + 14;
      els.canvas.appendChild(svgEl('line', {
        x1: startX, y1: arrowBase, x2: x, y2: endY,
        stroke: p.color, 'stroke-width': 2,
        'marker-end': 'url(#arrow-' + p.color.replace('#', '') + ')',
      }));
      els.canvas.appendChild(svgEl('text', {
        x: startX, y: endY + 16, 'text-anchor': 'middle',
        fill: p.color, 'font-size': 12, 'font-family': 'Consolas', 'font-weight': 'bold',
      }, p.name));
    });
  }
}

function ensureMarkers(colors) {
  const defs = els.canvas.querySelector('defs') || (() => {
    const d = svgEl('defs', {}); els.canvas.appendChild(d); return d;
  })();
  for (const c of colors) {
    const id = 'arrow-' + c.replace('#', '');
    if (!defs.querySelector('#' + id)) {
      const mk = svgEl('marker', { id, markerWidth: 8, markerHeight: 8, refX: 6, refY: 3, orient: 'auto' });
      mk.appendChild(svgEl('path', { d: 'M0,0 L0,6 L7,3 z', fill: c }));
      defs.appendChild(mk);
    }
  }
}

function renderChains(chains, pointers, twoRows) {
  ensureMarkers((pointers || []).map((p) => p.color));
  const rows = twoRows ? 2 : 1;
  chains.forEach((chain, ci) => {
    const values = chain.values || [];
    const yTop = rows === 1 ? 60 : (ci === 0 ? 40 : 230);
    renderChain(chain, yTop, ci);
  });
  // 指针箭头
  for (const p of (pointers || [])) {
    const chain = chains.find((c) => c.name === p.chain);
    if (!chain || !chain.values.length) continue;
    const yTop = rows === 1 ? 60 : (chains[0].name === p.chain ? 40 : 230);
    const boxW = 56, gap = 46;
    const totalW = chain.values.length * boxW + (chain.values.length - 1) * gap;
    const x0 = Math.max(20, (820 - totalW) / 2);
    const cx = x0 + p.index * (boxW + gap) + boxW / 2;
    const arrowY = yTop - 10;
    const k = pointers.indexOf(p);
    const startY = arrowY - (k % 3) * 18;
    els.canvas.appendChild(svgEl('line', {
      x1: cx, y1: startY, x2: cx, y2: arrowY,
      stroke: p.color, 'stroke-width': 2,
      'marker-end': 'url(#arrow-' + p.color.replace('#', '') + ')',
    }));
    els.canvas.appendChild(svgEl('text', {
      x: cx, y: startY - 6, 'text-anchor': 'middle',
      fill: p.color, 'font-size': 11, 'font-family': 'Consolas', 'font-weight': 'bold',
    }, p.name));
  }
}

function renderChain(chain, yTop, ci) {
  const values = chain.values || [];
  els.canvas.appendChild(svgEl('text', {
    x: 410, y: yTop - 12, 'text-anchor': 'middle',
    fill: '#7c8db0', 'font-size': 12, 'font-family': 'Consolas', 'font-weight': 'bold',
  }, chain.name));
  if (!values.length) {
    els.canvas.appendChild(svgEl('text', {
      x: 410, y: yTop + 22, 'text-anchor': 'middle',
      fill: '#7c8db0', 'font-size': 13,
    }, chain.name + ' = None'));
    return;
  }
  const boxW = 56, boxH = 42, gap = 46;
  const totalW = values.length * boxW + (values.length - 1) * gap;
  const x0 = Math.max(20, (820 - totalW) / 2);
  const y = yTop + 8;
  for (let i = 0; i < values.length; i++) {
    const x = x0 + i * (boxW + gap);
    els.canvas.appendChild(svgEl('rect', {
      x, y, width: boxW, height: boxH, rx: 8,
      fill: '#0f1729', stroke: '#2c3d61', 'stroke-width': 2,
    }));
    els.canvas.appendChild(svgEl('text', {
      x: x + boxW / 2, y: y + boxH / 2 + 5, 'text-anchor': 'middle',
      fill: '#dbe4f3', 'font-size': 13, 'font-family': 'Consolas', 'font-weight': 'bold',
    }, String(values[i])));
    if (i < values.length - 1) {
      els.canvas.appendChild(svgEl('line', {
        x1: x + boxW + 4, y1: y + boxH / 2,
        x2: x + boxW + gap - 4, y2: y + boxH / 2,
        stroke: '#4d5e80', 'stroke-width': 2,
        'marker-end': 'url(#arrow-4d5e80)',
      }));
    }
  }
}

function renderStack(stack, bottomY, topY) {
  topY = topY || 30;
  const n = stack.length;
  els.canvas.appendChild(svgEl('text', {
    x: 410, y: topY, 'text-anchor': 'middle',
    fill: '#7c8db0', 'font-size': 13, 'font-weight': 'bold',
  }, '栈（栈顶在上，' + n + ' 个元素）'));
  if (!n) {
    els.canvas.appendChild(svgEl('text', {
      x: 410, y: (topY + bottomY) / 2, 'text-anchor': 'middle',
      fill: '#7c8db0', 'font-size': 14,
    }, '栈为空'));
    return;
  }
  const boxW = 150, gap = 6;
  const boxH = Math.max(20, Math.min(40, (bottomY - topY - 40) / n - gap));
  const totalH = n * boxH + (n - 1) * gap;
  const x0 = 410 - boxW / 2;
  const yStart = bottomY - totalH;
  for (let i = 0; i < n; i++) {
    const idx = n - 1 - i;
    const y = yStart + i * (boxH + gap);
    const isTop = idx === n - 1;
    els.canvas.appendChild(svgEl('rect', {
      x: x0, y, width: boxW, height: boxH, rx: 6,
      fill: isTop ? '#10263f' : '#0f1729',
      stroke: isTop ? '#1565c0' : '#2c3d61', 'stroke-width': 2,
    }));
    els.canvas.appendChild(svgEl('text', {
      x: x0 + boxW / 2, y: y + boxH / 2 + 5, 'text-anchor': 'middle',
      fill: '#dbe4f3', 'font-size': 13, 'font-family': 'Consolas', 'font-weight': 'bold',
    }, stack[idx] + ' [' + idx + ']'));
    if (isTop) {
      els.canvas.appendChild(svgEl('text', {
        x: x0 + boxW + 14, y: y + boxH / 2 + 5, 'text-anchor': 'start',
        fill: '#60a5fa', 'font-size': 12, 'font-weight': 'bold',
      }, '栈顶'));
    }
  }
}

function renderVars(vars) {
  els.vars.innerHTML = '';
  if (!vars || !vars.length) { els.vars.textContent = '—'; return; }
  for (const v of vars) {
    const chip = document.createElement('span');
    chip.className = 'var-chip';
    const b = document.createElement('b');
    b.textContent = v.name;
    chip.appendChild(b);
    chip.appendChild(document.createTextNode(' = ' + v.value));
    els.vars.appendChild(chip);
  }
}

/* ================= 运行控制（cursor + allEvents，支持回退） ================= */
async function runCode() {
  if (state.run && !state.run.finished) {
    log('正在运行中，请先停止', 'err');
    return;
  }
  clearLog();
  clearSvg();
  els.vars.textContent = '—';
  const res = await api('/api/run', {
    template: state.current ? state.current.name : null,
    code: els.code.value,
    nums: els.nums.value.trim(),
    target: els.target.value.trim(),
    nums2: els.nums2.value.trim(),
  });
  if (res.error) { log(res.error, 'err'); setStatus('运行出错'); return; }
  state.run = {
    run_id: res.run_id, mode: res.mode, line_map: res.line_map,
    allEvents: [], cursor: -1, lastSeq: -1,
    finished: false, autoFirst: true,
  };
  setButtons(true);
  setStatus('运行中…');
  log('[开始] 正在运行…（' + (res.mode === 'native' ? '真执行录制回放' : '逐步执行') + '）', 'ok');
  pollEvents();
}

async function pollEvents() {
  const run = state.run;
  if (!run || run.finished) return;
  let data;
  try {
    data = await api('/api/events?run_id=' + run.run_id + '&after=' + run.lastSeq);
  } catch (e) { return; }
  if (data.events && data.events.length) {
    run.allEvents.push(...data.events);
    run.lastSeq = data.next_after;
    if (run.autoFirst && run.allEvents.length) {
      run.autoFirst = false;
      advanceCursor();
    }
  }
  if (data.finished) run.finished = true;
  else if (!run.finished) setTimeout(pollEvents, 120);
}

function logEvent(evt) {
  if (evt.type === 'line') {
    log('[第 ' + (evt.seq + 1) + ' 步] 高亮第 ' + evt.lineno + ' 行');
  } else if (evt.type === 'done') {
    const r = evt.result;
    log('[完成] ' + (r === null || r === undefined ? '执行完成' : '返回值 = ' + JSON.stringify(r)), 'ok');
    setStatus(r === null || r === undefined ? '执行完成' : '执行完成，返回值 = ' + JSON.stringify(r));
  } else if (evt.type === 'error') {
    log('[出错] ' + evt.message, 'err');
    setStatus('运行出错');
  } else if (evt.type === 'stopped') {
    log('[停止] 已手动停止');
    setStatus('已停止');
  }
}

function advanceCursor() {
  const run = state.run;
  if (!run) return;
  if (run.cursor >= run.allEvents.length - 1) {
    if (run.finished) finishRun();
    return;
  }
  run.cursor++;
  const evt = run.allEvents[run.cursor];
  renderEvent(evt);
  logEvent(evt);
  updateBackButton();
  if (evt.type === 'done' || evt.type === 'error' || evt.type === 'stopped') {
    finishRun();
  }
}

function stepBack() {
  const run = state.run;
  if (!run || run.cursor <= 0) return;
  // 回退时停止自动播放
  stopPlay();
  run.cursor--;
  const evt = run.allEvents[run.cursor];
  renderEvent(evt);
  logEvent(evt);
  setStatus('已回退到第 ' + (run.cursor + 1) + ' 步（共 ' + run.allEvents.length + ' 步）');
  updateBackButton();
  // 回退后，如果还没执行完，允许继续下一步
  if (!run.finished || run.cursor < run.allEvents.length - 1) {
    els.btnStep.disabled = false;
    els.btnPlay.disabled = false;
  }
}

async function stepOnce() {
  const run = state.run;
  if (!run) return;
  // 还有未显示的事件，直接推进
  if (run.cursor < run.allEvents.length - 1) {
    advanceCursor();
    return;
  }
  // 没有更多事件了
  if (run.finished) { finishRun(); return; }
  // python 模式需要 step 放行一行
  if (run.mode === 'python') {
    await api('/api/step', { run_id: run.run_id });
    for (let i = 0; i < 24 && run.cursor >= run.allEvents.length - 1 && !run.finished; i++) {
      await sleep(50);
      await pollEvents();
    }
    if (run.cursor < run.allEvents.length - 1) advanceCursor();
    else if (run.finished) finishRun();
  }
}

function finishRun() {
  stopPlay();
  setButtons(false);
  if (state.run) state.run.finished = true;
  // 执行完后，如果有历史事件，上一步按钮仍可用
  updateBackButton();
  if (state.run && state.run.cursor > 0) {
    els.btnStep.disabled = false;
    els.btnPlay.disabled = false;
  }
}

function stopRun() {
  const run = state.run;
  if (!run) return;
  stopPlay();
  api('/api/stop', { run_id: run.run_id });
  run.finished = true;
  setButtons(false);
  setStatus('已停止');
  updateBackButton();
  if (run.cursor > 0) {
    els.btnStep.disabled = false;
    els.btnPlay.disabled = false;
  }
}

function togglePlay() {
  const run = state.run;
  if (!run) return;
  if (state.playTimer) { stopPlay(); return; }
  els.btnPlay.textContent = '暂停播放';
  const delay = Math.max(80, parseInt(els.speed.value || '500'));
  const tick = async () => {
    if (!state.playTimer) return;
    await stepOnce();
    if (state.run && state.run.finished && state.run.cursor >= state.run.allEvents.length - 1) {
      stopPlay(); return;
    }
    state.playTimer = setTimeout(tick, delay);
  };
  state.playTimer = setTimeout(tick, 100);
}
function stopPlay() {
  if (state.playTimer) { clearTimeout(state.playTimer); state.playTimer = null; }
  els.btnPlay.textContent = '自动播放';
}

/* ================= 事件绑定与启动 ================= */
els.btnRun.onclick = runCode;
els.btnBack.onclick = stepBack;
els.btnStep.onclick = stepOnce;
els.btnPlay.onclick = togglePlay;
els.btnStop.onclick = stopRun;
els.btnRandNums.onclick = () => fillRandNums(els.nums);
els.btnRandNums2.onclick = () => fillRandNums(els.nums2);
els.btnRandTarget.onclick = fillRandTarget;
els.code.addEventListener('input', () => {
  if (state.run && !state.run.finished) {
    log('运行期间代码已锁定', 'err');
    els.code.value = els.code._lastLocked || els.code.value;
  }
  refreshEditor();
});

loadTemplates();
