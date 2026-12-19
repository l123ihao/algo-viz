// 工作台全局状态与调试可视化逻辑（单例 store，无需额外状态库）。
// 事件来源：POST /api/run 启动一次执行；GET /api/events 轮询取事件；
// Python 模式：/api/step 单步放行、/api/continue 运行到下一个断点（非断点行照常记录事件）；
// 所有事件缓存到 allEvents，支持上一步、时间轴任意跳转与变量/数组变化高亮。

import { reactive } from 'vue'
import { api, initBackend, getBaseUrl, getBackendInfo, hasElectronBridge } from '../api'

export const state = reactive({
  activeTab: 'workspace',
  // 引擎
  backendOk: false,
  backendError: '',
  engine: null,
  // 模板与编辑区
  templates: [],
  current: null,
  lang: 'python',
  code: '',
  nums: '',
  target: '',
  nums2: '',
  // 调试 / 运行状态
  running: false,
  playing: false,
  continuing: false,
  canBack: false,
  canStep: false,
  canPlay: false,
  canContinue: false,
  speed: 500,
  statusText: '就绪',
  statusType: 'info',
  // 断点与时间轴
  breakpoints: [],
  cursor: -1,
  totalSteps: 0,
  // 当前帧渲染数据
  renderState: { kind: 'empty' },
  variables: [],
  varChanges: [],
  arrayChanges: [],
  floatLines: [],
  currentLine: 0,
  logs: [],
})

const MAX_LOGS = 300
let run = null
let playTimer = null
let runSeq = 0
let inited = false

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const randInt = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min

export function pushLog(text, cls) {
  state.logs.push({ text, cls: cls || '' })
  if (state.logs.length > MAX_LOGS) state.logs.splice(0, state.logs.length - MAX_LOGS)
}

export function setStatus(text, type) {
  state.statusText = text
  state.statusType = type || 'info'
}

function refreshControls() {
  const r = run
  const cont = !!(r && r.continuing)
  state.running = !!r && !r.finished
  state.continuing = cont
  state.cursor = r ? r.cursor : -1
  state.totalSteps = r ? r.allEvents.length : 0
  state.canBack = !!r && !cont && r.cursor > 0
  state.canStep = !!r && !cont && (r.cursor < r.allEvents.length - 1 || (!r.finished && r.mode === 'python'))
  state.canPlay = state.canStep
  state.canContinue = !!r && !cont && (
    r.cursor < r.allEvents.length - 1 || !r.finished
  )
}

function stopPlay() {
  if (playTimer) {
    clearTimeout(playTimer)
    playTimer = null
  }
  state.playing = false
}

function abortRun() {
  stopPlay()
  const r = run
  run = null
  state.running = false
  state.continuing = false
  if (r && !r.finished) {
    api('/api/stop', { run_id: r.run_id }).catch(() => {})
  }
  refreshControls()
}

/* ---------------- 初始化 / 引擎信息 ---------------- */

export async function init() {
  if (inited) return
  inited = true
  await initBackend()
  const info = getBackendInfo()
  if (hasElectronBridge()) {
    state.backendOk = !!(info && info.url)
    state.backendError = info && info.error ? info.error : ''
  } else {
    // 纯浏览器开发：没有 Electron 桥，尝试同源 /api（Vite 代理）
    try {
      const st = await api('/api/status')
      state.engine = st
      state.backendOk = true
    } catch (e) {
      state.backendOk = false
      state.backendError = '未连接到本地 Python 引擎（请先运行 python web_server.py）'
    }
  }
  if (state.backendOk) {
    try {
      await refreshEngineInfo()
    } catch (e) { /* 忽略状态查询失败 */ }
    try {
      await loadTemplates()
    } catch (e) {
      pushLog('加载模板失败：' + e.message, 'err')
      setStatus('模板加载失败', 'danger')
    }
  } else {
    setStatus('引擎未连接', 'danger')
    pushLog(state.backendError || '未连接到 Python 引擎，请检查本机 Python 3 环境', 'err')
  }
  if (typeof window !== 'undefined') window.__ALGO_BACKEND__ = getBaseUrl()
}

export async function refreshEngineInfo() {
  if (!state.backendOk) return null
  const st = await api('/api/status')
  state.engine = st
  return st
}

export async function loadTemplates() {
  const list = await api('/api/templates')
  state.templates = Array.isArray(list) ? list : []
  if (!state.current && state.templates.length) {
    // 默认载入「二分查找」，打开即可看到可执行演示
    const preferred = state.templates.find((t) => t.name === 'Python - 二分查找') || state.templates[0]
    selectTemplate(preferred)
  }
}

/* ---------------- 模板选择 ---------------- */

export function resetView() {
  state.renderState = { kind: 'empty' }
  state.variables = []
  state.varChanges = []
  state.arrayChanges = []
  state.floatLines = []
  state.currentLine = 0
}

export function selectTemplate(t) {
  if (!t) return
  abortRun()
  state.current = t
  state.lang = t.lang || 'python'
  state.code = t.code || ''
  state.nums = t.nums != null ? String(t.nums) : ''
  state.target = t.target != null ? String(t.target) : ''
  state.nums2 = t.nums2 != null ? String(t.nums2) : ''
  state.breakpoints = []
  state.logs = []
  resetView()
  setStatus('已载入：' + t.name, 'info')
  pushLog(`[就绪] ${t.name}（${state.lang === 'python' ? '真执行' : '真执行 / 模拟回退'}）`, 'ok')
  refreshControls()
}

/* ---------------- 断点 ---------------- */

export function toggleBreakpoint(lineno) {
  if (!lineno) return
  const idx = state.breakpoints.indexOf(lineno)
  if (idx >= 0) {
    state.breakpoints.splice(idx, 1)
    pushLog(`[断点] 取消第 ${lineno} 行`, 'warn')
  } else {
    state.breakpoints = [...state.breakpoints, lineno].sort((a, b) => a - b)
    pushLog(`[断点] 设置第 ${lineno} 行`, 'warn')
  }
}

export function clearBreakpoints() {
  if (!state.breakpoints.length) return
  state.breakpoints = []
  pushLog('[断点] 已清空全部断点', 'warn')
}

/* ---------------- 随机数据 ---------------- */

export function randNums(field) {
  const key = field === 'nums2' ? 'nums2' : 'nums'
  const count = randInt(6, 10)
  const arr = Array.from({ length: count }, () => randInt(1, 99))
  state[key] = arr.join(' ')
  pushLog(`[随机] ${key} = ${state[key]}`, 'ok')
}

export function randTarget() {
  if (!String(state.nums || '').trim()) randNums('nums')
  const arr = String(state.nums).trim().split(/\s+/).map(Number).filter((n) => !isNaN(n))
  if (!arr.length) {
    state.target = String(randInt(1, 99))
  } else if (Math.random() < 0.5) {
    state.target = String(arr[randInt(0, arr.length - 1)])
  } else {
    state.target = String(randInt(1, 99))
  }
  pushLog('[随机] target = ' + state.target, 'ok')
}

/* ---------------- 运行与回放 ---------------- */

export async function runCode() {
  if (run && !run.finished) {
    pushLog('正在运行中，请先停止', 'err')
    return
  }
  abortRun()
  if (!state.backendOk) {
    pushLog('引擎未连接：' + (state.backendError || '未找到 Python 3'), 'err')
    setStatus('引擎未连接', 'danger')
    return
  }
  state.logs = []
  resetView()
  const hasBreakpoints = state.breakpoints.length > 0
  setStatus(hasBreakpoints ? '运行中（将在断点处暂停）…' : '运行中…', 'warning')

  let res
  try {
    res = await api('/api/run', {
      template: state.current ? state.current.name : null,
      code: state.code,
      nums: String(state.nums == null ? '' : state.nums).trim(),
      target: String(state.target == null ? '' : state.target).trim(),
      nums2: String(state.nums2 == null ? '' : state.nums2).trim(),
      breakpoints: [...state.breakpoints],
    })
  } catch (e) {
    pushLog('启动失败：' + e.message, 'err')
    setStatus('启动失败', 'danger')
    return
  }
  if (res && res.error) {
    pushLog(res.error, 'err')
    setStatus('运行出错', 'danger')
    return
  }
  const r = {
    id: ++runSeq,
    run_id: res.run_id,
    mode: res.mode,
    line_map: res.line_map || null,
    allEvents: [],
    cursor: -1,
    lastSeq: -1,
    finished: false,
    // 设了断点：先“继续”执行到第一个断点（后端跳过非断点行但仍记录事件）
    continuing: hasBreakpoints,
    autoFirst: !hasBreakpoints,
  }
  run = r
  pushLog(
    `[开始] 正在运行…（${res.mode === 'native' ? '真执行录制回放' : '逐步执行'}${
      hasBreakpoints ? '，断点 ' + state.breakpoints.join(' / ') + ' 行' : ''}）`,
    'ok',
  )
  refreshControls()
  pollLoop(r)
}

async function pollLoop(r) {
  while (run === r && !r.finished) {
    await fetchOnce(r)
    if (run !== r || r.finished) break
    await sleep(100)
  }
  if (run === r) refreshControls()
}

async function fetchOnce(r) {
  try {
    const data = await api(`/api/events?run_id=${r.run_id}&after=${r.lastSeq}`)
    if (run !== r) return
    const fresh = (data.events && data.events.length) ? data.events : []
    if (fresh.length) {
      r.allEvents.push(...fresh)
      r.lastSeq = data.next_after != null ? data.next_after : r.lastSeq
      if (r.continuing) {
        // 在新增事件里寻找第一个“暂停点”：命中断点的行事件，或终态事件
        const start = r.allEvents.length - fresh.length
        let hit = -1
        for (let i = start; i < r.allEvents.length; i++) {
          const e = r.allEvents[i]
          if (e.type === 'done' || e.type === 'error' || e.type === 'stopped') { hit = i; break }
          if (e.type === 'line' && state.breakpoints.includes(displayLine(r, e.lineno))) { hit = i; break }
        }
        if (hit >= 0) {
          r.continuing = false
          r.autoFirst = false
          // 被跳过的历史事件里的 print 输出仍要显示在输出面板
          for (let i = start; i < hit; i++) logStdout(r.allEvents[i].stdout)
          const evt = r.allEvents[hit]
          const atBp = evt.type === 'line'
          stopAt(r, hit, atBp ? 'breakpoint' : 'end')
        } else {
          // 尚未到断点：游标跟随最新事件（不渲染，避免闪烁），到断点后再停在精确位置
          for (let i = start; i < r.allEvents.length; i++) logStdout(r.allEvents[i].stdout)
          r.cursor = r.allEvents.length - 1
          refreshControls()
        }
      } else if (r.autoFirst && r.allEvents.length) {
        r.autoFirst = false
        advanceCursor(r)
      }
    }
    if (data.finished) {
      r.finished = true
      if (r.continuing) r.continuing = false
      refreshControls()
    }
  } catch (e) { /* 网络抖动，下一轮重试 */ }
  setTimeout(() => { if (run === r) refreshControls() }, 0)
}

function displayLine(r, lineno) {
  if (r && r.line_map) {
    const mapped = r.line_map[lineno] != null ? r.line_map[lineno] : r.line_map[String(lineno)]
    if (mapped != null) return mapped
  }
  return lineno
}

/* ---------------- 变化检测（调试可视化） ---------------- */

function computeVarChanges(prevEvt, curEvt) {
  if (!prevEvt || !curEvt) return []
  const before = {}
  for (const v of prevEvt.variables || []) before[v.name] = v.value
  const out = []
  for (const v of curEvt.variables || []) {
    if (!(v.name in before)) {
      out.push({ name: v.name, kind: 'new' })
      continue
    }
    if (before[v.name] === v.value) continue
    let kind = 'changed'
    const oldStr = String(before[v.name]).trim()
    const newStr = String(v.value).trim()
    if (/^-?\d+(\.\d+)?$/.test(oldStr) && /^-?\d+(\.\d+)?$/.test(newStr)) {
      kind = Number(newStr) > Number(oldStr) ? 'up' : 'down'
    }
    out.push({ name: v.name, kind })
  }
  return out
}

function computeArrayChanges(prevEvt, curEvt) {
  const p = prevEvt && prevEvt.render
  const c = curEvt && curEvt.render
  if (!p || !c) return []
  const kinds = ['array', 'array_stack']
  if (!kinds.includes(p.kind) || !kinds.includes(c.kind)) return []
  if (p.arr_name && c.arr_name && p.arr_name !== c.arr_name) return []
  const a = p.arr || []
  const b = c.arr || []
  if (a.length !== b.length) return []
  const out = []
  for (let i = 0; i < b.length; i++) {
    if (a[i] !== b[i]) out.push(i)
  }
  return out
}

/** 渲染历史/当前事件，并计算相对上一步的变量 / 数组变化。返回事件对象。 */
function renderAt(r, idx) {
  const evt = r.allEvents[idx]
  if (!evt) return null
  const prevEvt = idx > 0 ? r.allEvents[idx - 1] : null
  if (evt.render) {
    state.renderState = evt.render
    state.floatLines = evt.render.float_lines || []
  }
  if (evt.variables) {
    state.variables = evt.variables
    state.varChanges = computeVarChanges(prevEvt, evt)
  }
  state.arrayChanges = computeArrayChanges(prevEvt, evt)
  if (evt.type === 'line' || evt.type === 'call') {
    state.currentLine = displayLine(r, evt.lineno)
  }
  return evt
}

function fmtArgValue(v) {
  if (v && typeof v === 'object') {
    if (v.__kind__ === 'binary_tree') return '<树>'
    if (v.__kind__ === 'linked_list') return (v.values || []).join('->') || 'None'
  }
  return JSON.stringify(v)
}

function formatArgs(args) {
  if (!args) return ''
  return Object.keys(args).map((k) => k + '=' + fmtArgValue(args[k])).join(', ')
}

function logStdout(v) {
  if (!v) return
  const text = String(v).replace(/\n$/, '')
  if (!text) return
  pushLog(text, 'out')
}

function formatResultList(v) {
  const vals = v.values || []
  if (!vals.length) return 'None'
  if (vals.length > 12) return vals.slice(0, 12).join(' -> ') + ' -> ... -> None'
  return vals.join(' -> ') + ' -> None'
}

function formatResultItem(x) {
  if (x && typeof x === 'object') {
    if (x.__kind__ === 'linked_list') return formatResultList(x)
    if (x.__kind__ === 'binary_tree') return '<树>'
  }
  if (typeof x === 'string') return JSON.stringify(x)
  return String(x)
}

/** 把 done/return 的返回值转成人类可读文本（链表链、数组、标量；不暴露 __kind__ 原始 JSON）。 */
function formatResultValue(v) {
  if (v === null || v === undefined) return 'None'
  if (Array.isArray(v)) {
    const items = v.map(formatResultItem)
    return '[' + items.slice(0, 16).join(', ') + (items.length > 16 ? ', ...' : '') + ']'
  }
  if (typeof v === 'object') {
    if (v.__kind__ === 'linked_list') return formatResultList(v)
    if (v.__kind__ === 'binary_tree') return '<二叉树>'
    try { return JSON.stringify(v) } catch (e) { return String(v) }
  }
  if (typeof v === 'string') return v
  return String(v)
}

function logEvent(r, evt) {
  if (evt.stdout) logStdout(evt.stdout)
  if (evt.type === 'line') {
    pushLog(`[第 ${evt.seq + 1} 步] 高亮第 ${displayLine(r, evt.lineno)} 行`)
    setStatus(`第 ${evt.seq + 1} 步 — 黄色高亮行 = 下一步将要执行`, 'info')
  } else if (evt.type === 'call') {
    const a = formatArgs(evt.args)
    const depth = evt.call_stack ? evt.call_stack.length : 0
    pushLog(`[调用] ${evt.func}(${a}) · 深度 ${depth}`, 'call')
    setStatus(`调用 ${evt.func}(${a})`, 'info')
  } else if (evt.type === 'return') {
    const val = evt.result_text != null ? evt.result_text : formatResultValue(evt.result)
    pushLog(`[返回] ${evt.func} → ${val}`, 'ret')
    setStatus(`返回 ${evt.func} = ${val}`, 'info')
  } else if (evt.type === 'done') {
    const result = evt.result
    const hasResult = result !== null && result !== undefined
    const resultText = hasResult ? formatResultValue(result) : ''
    pushLog('[完成] ' + (hasResult ? '返回值 = ' + resultText : '执行完成'), 'ok')
    setStatus(hasResult ? '执行完成，返回值 = ' + resultText : '执行完成', 'success')
  } else if (evt.type === 'error') {
    pushLog('[出错] ' + evt.message, 'err')
    setStatus('运行出错', 'danger')
  } else if (evt.type === 'stopped') {
    pushLog('[停止] 已手动停止')
    setStatus('已停止', 'info')
  }
}

/** 停在指定事件：reason = breakpoint（断点暂停）/ end（终态）/ step（普通单步） */
function stopAt(r, idx, reason) {
  r.cursor = idx
  const evt = renderAt(r, idx)
  if (!evt) return
  const terminal = evt.type === 'done' || evt.type === 'error' || evt.type === 'stopped'
  if (terminal) {
    logEvent(r, evt)
    finishRun()
    return
  }
  if (reason === 'breakpoint' && evt.type === 'line') {
    if (evt.stdout) logStdout(evt.stdout)
    const ln = displayLine(r, evt.lineno)
    setStatus(`已停在断点 · 第 ${idx + 1} 步（第 ${ln} 行）`, 'warning')
    pushLog(`[断点] 停在第 ${ln} 行（第 ${idx + 1} 步）`, 'warn')
  } else {
    logEvent(r, evt)
  }
  refreshControls()
}

function advanceCursor(r) {
  if (!r) return
  if (r.cursor >= r.allEvents.length - 1) {
    if (r.finished) finishRun()
    refreshControls()
    return
  }
  r.cursor++
  const evt = renderAt(r, r.cursor)
  if (!evt) return
  logEvent(r, evt)
  if (evt.type === 'done' || evt.type === 'error' || evt.type === 'stopped') {
    finishRun()
  }
  refreshControls()
}

export function finishRun() {
  stopPlay()
  if (run) run.finished = true
  refreshControls()
}

/** 时间轴跳转：跳到任意已记录的历史步骤（重放该步完整快照并重算变化高亮） */
export function jumpToStep(idx) {
  const r = run
  if (!r || r.continuing) return
  if (idx < 0 || idx >= r.allEvents.length) return
  stopPlay()
  r.cursor = idx
  const evt = renderAt(r, idx)
  if (!evt) return
  const terminal = evt.type === 'done' || evt.type === 'error' || evt.type === 'stopped'
  if (terminal) {
    logEvent(r, evt)
    finishRun()
    return
  }
  if (evt.type === 'line') {
    setStatus(`已跳到第 ${idx + 1} 步（第 ${displayLine(r, evt.lineno)} 行，共 ${r.allEvents.length} 步）`, 'info')
  } else if (evt.type === 'call') {
    setStatus(`已跳到第 ${idx + 1} 步 · 调用 ${evt.func}(${formatArgs(evt.args)})`, 'info')
  } else if (evt.type === 'return') {
    setStatus(`已跳到第 ${idx + 1} 步 · 返回 ${evt.func} = ${evt.result_text != null ? evt.result_text : 'None'}`, 'info')
  }
  if (evt.stdout) logStdout(evt.stdout)
  refreshControls()
}

export async function stepOnce() {
  const r = run
  if (!r || r.continuing) return
  if (r.cursor < r.allEvents.length - 1) {
    advanceCursor(r)
    return
  }
  if (r.finished) {
    finishRun()
    return
  }
  if (r.mode === 'python') {
    try {
      await api('/api/step', { run_id: r.run_id })
    } catch (e) {
      pushLog('单步失败：' + e.message, 'err')
      return
    }
    // 等待后台 pollLoop 拉到新事件（最多约 1.5s）
    for (let i = 0; i < 30 && run === r && r.cursor >= r.allEvents.length - 1 && !r.finished && !r.continuing; i++) {
      await sleep(50)
    }
    if (run !== r) return
    if (r.cursor < r.allEvents.length - 1) advanceCursor(r)
    else refreshControls()
  }
}

export function stepBack() {
  const r = run
  if (!r || r.continuing || r.cursor <= 0) return
  stopPlay()
  r.cursor--
  const evt = renderAt(r, r.cursor)
  if (!evt) return
  pushLog(`[回退] 第 ${r.cursor + 1} 步（共 ${r.allEvents.length} 步）`, 'warn')
  setStatus(`已回退到第 ${r.cursor + 1} 步（共 ${r.allEvents.length} 步）`, 'info')
  refreshControls()
}

/** 继续运行到下一个断点（没有断点时直接执行到结束）。 */
export async function continueRun() {
  const r = run
  if (!r || r.continuing) return
  stopPlay()
  const lines = new Set(state.breakpoints)
  const remaining = r.cursor < r.allEvents.length - 1

  if (remaining || r.finished) {
    // 已有录制事件（或运行已结束）：在缓存事件里向后找下一个断点
    let target = -1
    for (let i = r.cursor + 1; i < r.allEvents.length; i++) {
      const e = r.allEvents[i]
      if (e.type === 'done' || e.type === 'error' || e.type === 'stopped') { target = i; break }
      if (e.type === 'line' && lines.has(displayLine(r, e.lineno))) { target = i; break }
    }
    if (target >= 0) {
      for (let i = r.cursor + 1; i < target; i++) logStdout(r.allEvents[i].stdout)
      const e = r.allEvents[target]
      const isBp = e.type === 'line' && lines.has(displayLine(r, e.lineno))
      const terminal = e.type === 'done' || e.type === 'error' || e.type === 'stopped'
      stopAt(r, target, terminal ? 'end' : isBp ? 'breakpoint' : 'step')
      return
    }
    if (r.finished) return
    // 缓存里没有可停的点了，但后端还在暂停：先把已缓存事件的 print 补显示，游标跟上，再继续
    for (let i = r.cursor + 1; i < r.allEvents.length; i++) logStdout(r.allEvents[i].stdout)
    r.cursor = r.allEvents.length - 1
  }

  // Python 后端仍在逐步暂停：请求“继续到下一个断点”
  r.continuing = true
  r.autoFirst = false
  setStatus('继续运行中…', 'warning')
  refreshControls()
  if (r.mode === 'python') {
    try {
      await api('/api/continue', { run_id: r.run_id, breakpoints: [...state.breakpoints] })
    } catch (e) {
      r.continuing = false
      pushLog('继续失败：' + e.message, 'err')
      setStatus('继续失败', 'danger')
      refreshControls()
    }
  }
  // native 模式由 pollLoop 持续收取事件并在断点/终态处停下
}

export function stopRun() {
  const r = run
  stopPlay()
  if (!r) return
  if (!r.finished) {
    api('/api/stop', { run_id: r.run_id }).catch(() => {})
    pushLog('[停止] 已手动停止')
  }
  r.continuing = false
  r.finished = true
  setStatus('已停止', 'info')
  refreshControls()
}

export function togglePlay() {
  if (state.playing) {
    stopPlay()
    refreshControls()
    return
  }
  const r = run
  if (!r || r.continuing || !state.canPlay) return
  state.playing = true
  const delay = Math.max(80, Number(state.speed) || 500)
  const tick = async () => {
    if (!state.playing || run !== r) return
    await stepOnce()
    if (!state.playing || run !== r) return
    refreshControls()
    if (!state.canPlay) {
      stopPlay()
      return
    }
    playTimer = setTimeout(tick, delay)
  }
  playTimer = setTimeout(tick, 60)
}
