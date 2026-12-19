'use strict'

/**
 * Electron 主进程：
 *   1. 创建主窗口并加载 Vue 3 渲染进程（开发模式走 Vite dev server，生产走 dist/index.html）；
 *   2. 自动发现本机 Python 3，拉起 web_server.py 后端引擎（随机可用端口，不打开浏览器）；
 *   3. 通过 IPC 把引擎地址交给渲染进程（preload: window.algoViz.getBackendInfo）；
 *   4. 退出时回收 Python 子进程；
 *   5. 支持 ALGO_VIZ_SMOKE 冒烟模式（截图 + 输出界面信息后退出）。
 */

const { app, BrowserWindow, ipcMain, Menu, shell } = require('electron')
const { spawn, spawnSync } = require('child_process')
const fs = require('fs')
const http = require('http')
const net = require('net')
const path = require('path')

const ROOT_DIR = path.join(__dirname, '..')
// 打包后 Python 引擎放在 resources/engine 下（见 package.json build.extraResources）
const ENGINE_DIR = app.isPackaged ? path.join(process.resourcesPath, 'engine') : ROOT_DIR
const DEV_URL = process.env.VITE_DEV_SERVER_URL || ''

const backend = { url: '', error: '', python: '', child: null }
let backendReadyResolve = null
const backendReady = new Promise((resolve) => { backendReadyResolve = resolve })
let backendStarted = false

function log(...args) {
  console.log('[algo-viz]', ...args)
}

/* ---------------- Python 探测 ---------------- */

function pythonCandidates() {
  const list = []
  if (process.env.ALGO_VIZ_PYTHON) {
    list.push({ cmd: process.env.ALGO_VIZ_PYTHON, args: [] })
  }
  if (process.platform === 'win32') {
    list.push({ cmd: 'python', args: [] }, { cmd: 'python3', args: [] }, { cmd: 'py', args: ['-3'] })
    const bases = [
      process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Programs', 'Python'),
      'C:\\Python313', 'C:\\Python312', 'C:\\Python311', 'C:\\Python310',
      'C:\\Program Files\\Python313', 'C:\\Program Files\\Python312', 'C:\\Program Files\\Python311',
    ].filter(Boolean)
    for (const base of bases) {
      try {
        if (!fs.existsSync(base)) continue
        for (const dir of fs.readdirSync(base)) {
          const exe = path.join(base, dir, 'python.exe')
          if (/^Python3/i.test(dir) && fs.existsSync(exe)) list.push({ cmd: exe, args: [] })
        }
      } catch (e) { /* 忽略无权限目录 */ }
    }
  } else {
    list.push({ cmd: 'python3', args: [] }, { cmd: 'python', args: [] })
  }
  return list
}

function findPython() {
  for (const cand of pythonCandidates()) {
    try {
      const r = spawnSync(cand.cmd, [
        ...cand.args, '-c',
        'import sys; print(sys.version.split()[0]); sys.exit(0 if sys.version_info[0] >= 3 else 1)',
      ], { encoding: 'utf8', timeout: 5000, windowsHide: true })
      const ver = (r.stdout || '').trim()
      if (r.status === 0 && /^\d+\.\d+/.test(ver)) {
        return { cmd: cand.cmd, args: cand.args, version: ver }
      }
    } catch (e) { /* 尝试下一个候选 */ }
  }
  return null
}

/* ---------------- 后端进程管理 ---------------- */

function getFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer()
    srv.unref()
    srv.on('error', reject)
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address()
      srv.close(() => resolve(port))
    })
  })
}

function getJson(url, timeout = 2000) {
  return new Promise((resolve, reject) => {
    const req = http.get(url, { timeout }, (res) => {
      let data = ''
      res.setEncoding('utf8')
      res.on('data', (c) => { data += c })
      res.on('end', () => {
        try { resolve(JSON.parse(data)) } catch (e) { reject(e) }
      })
    })
    req.on('timeout', () => req.destroy(new Error('timeout')))
    req.on('error', reject)
  })
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function startBackend() {
  try {
    const py = findPython()
    if (!py) {
      backend.error = '未检测到 Python 3 环境，请安装 Python 3（勾选 “Add Python to PATH”）后重启应用。'
      return
    }
    backend.python = `${py.cmd}${py.args.length ? ' ' + py.args.join(' ') : ''} (Python ${py.version})`

    const serverPath = path.join(ENGINE_DIR, 'web_server.py')
    if (!fs.existsSync(serverPath)) {
      backend.error = '找不到后端引擎文件：' + serverPath
      return
    }
    const port = await getFreePort()
    const child = spawn(py.cmd, [...py.args, '-u', serverPath, '--port', String(port), '--no-browser'], {
      cwd: ENGINE_DIR,
      windowsHide: true,
      env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONUNBUFFERED: '1' },
    })
    backend.child = child
    let stderr = ''
    let exited = false
    child.stdout.on('data', (d) => log('[engine]', String(d).trim()))
    child.stderr.on('data', (d) => { stderr = (stderr + String(d)).slice(-1500) })
    child.on('error', (e) => {
      exited = true
      if (!backend.url) backend.error = '无法启动 Python：' + e.message
    })
    child.on('exit', (code) => {
      exited = true
      if (!backend.url) {
        backend.error = `后端引擎启动失败（退出码 ${code}）：${stderr.trim() || '无错误输出'}`
      }
      log('engine exited with code', code)
    })

    const url = 'http://127.0.0.1:' + port
    const deadline = Date.now() + 15000
    while (Date.now() < deadline) {
      if (backend.error) return
      try {
        const st = await getJson(url + '/api/status', 1500)
        if (st && st.ok) {
          backend.url = url
          log('engine ready at', url)
          return
        }
      } catch (e) { /* 尚未就绪 */ }
      if (exited) {
        if (!backend.error) backend.error = '后端引擎提前退出：' + (stderr.trim() || '无输出')
        return
      }
      await sleep(200)
    }
    if (!backend.error) {
      backend.error = '连接后端引擎超时（15 秒）' + (stderr.trim() ? '：' + stderr.trim() : '')
    }
  } catch (e) {
    backend.error = '启动后端异常：' + e.message
  } finally {
    if (backendReadyResolve) backendReadyResolve()
  }
}

function killBackend() {
  const child = backend.child
  if (child && !child.killed) {
    try { child.kill() } catch (e) { /* 忽略 */ }
  }
  backend.child = null
}

/* ---------------- 窗口 ---------------- */

function createWindow() {
  const win = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1120,
    minHeight: 720,
    show: false,
    backgroundColor: '#0a101c',
    title: '算法可视化',
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  })
  win.once('ready-to-show', () => win.show())
  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url)
    return { action: 'deny' }
  })
  if (!app.isPackaged && DEV_URL) {
    win.loadURL(DEV_URL)
  } else {
    win.loadFile(path.join(ROOT_DIR, 'dist', 'index.html'))
  }
  return win
}

ipcMain.handle('backend:info', async () => {
  await backendReady
  return { url: backend.url, error: backend.error, python: backend.python }
})

/* ---------------- 冒烟模式 ---------------- */

async function runSmoke(win, outPath) {
  try {
    let ready = false
    for (let i = 0; i < 120; i++) {
      try {
        ready = await win.webContents.executeJavaScript('Boolean(window.__ALGO_READY__)')
      } catch (e) { /* 页面还在加载 */ }
      if (ready) break
      await sleep(250)
    }
    await sleep(800)
    const info = await win.webContents.executeJavaScript(`(() => ({
      title: document.title,
      ready: Boolean(window.__ALGO_READY__),
      tabs: Array.from(document.querySelectorAll('.main-tabs .el-tabs__item')).map((e) => e.innerText.trim()),
      backend: window.__ALGO_BACKEND__ || '',
      status: (document.querySelector('.status-tag') && document.querySelector('.status-tag').innerText) || '',
      template: (document.querySelector('.template-badge') && document.querySelector('.template-badge').innerText) || '',
      codeLines: document.querySelectorAll('.code-editor .code-line').length,
      svgNodes: document.querySelectorAll('.state-canvas svg *').length,
      logLines: document.querySelectorAll('.log-box > div').length,
      bodyText: document.body.innerText.slice(0, 500),
    }))()`)
    console.log('SMOKE_INFO ' + JSON.stringify(info))
    fs.writeFileSync(outPath, (await win.webContents.capturePage()).toPNG())
    console.log('SMOKE_SHOT ' + outPath)

    if (process.env.ALGO_VIZ_SMOKE_ALL) {
      const names = ['templates', 'settings', 'about']
      for (const name of names) {
        await win.webContents.executeJavaScript(`(() => {
          const item = Array.from(document.querySelectorAll('.main-tabs .el-tabs__item'))
            .find((e) => e.innerText.includes(${JSON.stringify(name === 'templates' ? '模板库' : name === 'settings' ? '设置' : '关于')}))
          if (item) item.click()
        })()`)
        await sleep(500)
        const file = outPath.replace(/\.png$/i, '-' + name + '.png')
        fs.writeFileSync(file, (await win.webContents.capturePage()).toPNG())
        console.log('SMOKE_SHOT ' + file)
      }
    }
    let deepOk = true
    if (process.env.ALGO_VIZ_SMOKE_DEEP) {
      deepOk = await runDeepSmoke(win, outPath)
    }
    const ok = info.ready && info.tabs.length >= 4 && info.codeLines > 3 && deepOk
    app.exit(ok ? 0 : 2)
  } catch (e) {
    console.error('SMOKE_ERROR', e)
    app.exit(3)
  }
}

/** 深度冒烟：实际点击模板 → 运行 → 下一步，验证各类视图渲染并截图。 */
async function runDeepSmoke(win, outPath) {
  const js = (code) => win.webContents.executeJavaScript(code)
  const clickIn = (selector, text, exact = false) => js(`(() => {
    const list = Array.from(document.querySelectorAll(${JSON.stringify(selector)}))
    const el = list.find((e) => ${exact ? `e.innerText.trim() === ${JSON.stringify(text)}` : `e.innerText.includes(${JSON.stringify(text)})`})
    if (!el) return false
    el.click()
    return true
  })()`)
  const loadTemplate = async (fullName) => {
    await clickIn('.main-tabs .el-tabs__item', '模板库')
    await sleep(350)
    const ok = await clickIn('.tpl-fullname', fullName, true)
    await sleep(500)
    return ok
  }
  const readTimeline = () => js("document.querySelector('.tl-count') ? document.querySelector('.tl-count').innerText.trim() : ''")
  const readStatus = () => js("document.querySelector('.status-tag') ? document.querySelector('.status-tag').innerText : ''")
  // 运行并等待第一个事件渲染完成（时间轴出现步数且状态不再是“运行中”）
  const clickRun = async () => {
    await clickIn('.ws-toolbar .el-button', '运行', true)
    for (let i = 0; i < 100; i++) {
      await sleep(100)
      const c = await readTimeline()
      const s = await readStatus()
      const cur = parseInt((c || '0').split('/')[0], 10) || 0
      if (cur >= 1 && !s.includes('运行中')) return true
    }
    return false
  }
  // 单步并等待游标真正前进（只看“当前步/总步数”的当前步，不能只看总步数变化）
  const readCursor = async () => {
    const t = await readTimeline()
    return parseInt((t || '0').split('/')[0], 10) || 0
  }
  const clickStep = async (n) => {
    for (let i = 0; i < n; i++) {
      const beforeCur = await readCursor()
      await clickIn('.ws-toolbar .el-button', '下一步', true)
      let changed = false
      for (let k = 0; k < 50; k++) {
        await sleep(80)
        if ((await readCursor()) > beforeCur) { changed = true; break }
      }
      if (!changed) break
    }
  }
  // 点击“继续”并等待状态变成 expectText（为空则等脱离“运行中/继续”）
  const clickContinue = async (expectText = '', timeoutMs = 6000) => {
    await clickIn('.ws-toolbar .el-button', '继续', true)
    const deadline = Date.now() + timeoutMs
    while (Date.now() < deadline) {
      await sleep(100)
      const s = await readStatus()
      if (expectText ? s.includes(expectText) : (!s.includes('运行中') && !s.includes('继续'))) break
    }
    await sleep(200)
  }
  const snapshot = async (name) => {
    const info = await js(`(() => {
      const q = (s) => document.querySelector(s)
      return {
        status: q('.status-tag') ? q('.status-tag').innerText : '',
        template: q('.template-badge') ? q('.template-badge').innerText : '',
        rects: document.querySelectorAll('.state-canvas svg rect').length,
        circles: document.querySelectorAll('.state-canvas svg circle').length,
        lines: document.querySelectorAll('.state-canvas svg line').length,
        svgTexts: Array.from(document.querySelectorAll('.state-canvas svg text')).slice(0, 16).map((e) => e.textContent.trim()),
        vars: Array.from(document.querySelectorAll('.var-chip')).map((e) => e.innerText),
        codeLine: q('.code-line.current') ? q('.code-line.current').innerText : '',
        lineno: q('.gutter .ln.active') ? q('.gutter .ln.active').innerText.trim() : '',
        floatLines: q('.state-canvas .float-lines') ? q('.state-canvas .float-lines').innerText : '',
        bpOn: document.querySelectorAll('.code-editor .gutter .bp.on').length,
        varChanges: document.querySelectorAll('.var-chip[class*="chg-"]').length,
        changedRects: document.querySelectorAll('.state-canvas svg rect[stroke="#34d399"]').length,
        timelineCount: q('.tl-count') ? q('.tl-count').innerText.trim() : '',
        buttons: Array.from(document.querySelectorAll('.ws-toolbar .el-button')).map((b) => (b.innerText.trim() || '?') + (b.disabled ? '(禁用)' : '')),
        logs: Array.from(document.querySelectorAll('.log-box > div')).slice(-4).map((e) => e.innerText),
      }
    })()`)
    const file = outPath.replace(/\.png$/i, '-' + name + '.png')
    fs.writeFileSync(file, (await win.webContents.capturePage()).toPNG())
    console.log('SMOKE_DEEP ' + name + ' ' + JSON.stringify(info))
    return info
  }

  let ok = true
  const cases = [
    { name: 'binary', template: 'Python - 二分查找', steps: 6, check: (i) => i.rects >= 5 },
    { name: 'tree', template: 'Python - 二叉树前序遍历', steps: 5, check: (i) => i.circles >= 7 },
    { name: 'fib', template: 'Python - 斐波那契', steps: 14, check: (i) => i.rects >= 2 },
    { name: 'list', template: 'Python - 链表反转', steps: 6, check: (i) => i.rects >= 2 },
  ]
  for (const c of cases) {
    const loaded = await loadTemplate(c.template)
    if (!loaded) {
      console.log('SMOKE_DEEP load failed: ' + c.template)
      ok = false
      continue
    }
    await clickRun()
    await clickStep(c.steps)
    const info = await snapshot(c.name)
    if (!c.check(info)) {
      console.log('SMOKE_DEEP check failed: ' + c.name)
      ok = false
    }
  }

  /* ---------- 调试可视化：断点 / 继续 / 时间轴 / 变化高亮 ---------- */
  const loadedDbg = await loadTemplate('Python - 冒泡排序')
  if (!loadedDbg) return false

  // 点击交换行的行号设置断点
  const bpLine = await js(`(() => {
    const lines = Array.from(document.querySelectorAll('.code-editor .code-line'))
    const idx = lines.findIndex((e) => e.textContent.includes('nums[j], nums[j + 1] ='))
    if (idx < 0) return 0
    const gutter = document.querySelectorAll('.code-editor .gutter .ln')
    if (gutter[idx]) gutter[idx].click()
    return idx + 1
  })()`)
  await sleep(350)
  await clickRun()
  const s1 = await snapshot('debug-bp')
  let dbgOk = bpLine === 6 &&
    s1.bpOn >= 1 &&
    s1.status.includes('断点') &&
    s1.codeLine.includes('nums[j], nums[j + 1]') &&
    s1.lineno === String(bpLine)

  // 下一步：执行交换行，应出现数组/变量变化高亮
  await clickStep(1)
  const s2 = await snapshot('debug-step')
  dbgOk = dbgOk && s2.lineno !== String(bpLine) && s2.varChanges > 0 && s2.changedRects >= 2

  // 继续：命中下一次循环的断点
  await clickContinue('断点')
  const s3 = await snapshot('debug-continue')
  dbgOk = dbgOk && s3.status.includes('断点') && s3.lineno === String(bpLine)

  // 时间轴点击跳转到历史步骤
  const runway = await js(`(() => {
    const el = document.querySelector('.tl-slider .el-slider__runway')
    if (!el) return null
    const r = el.getBoundingClientRect()
    return { x: r.x, y: r.y, w: r.width, h: r.height }
  })()`)
  let s4 = null
  if (runway) {
    const px = Math.round(runway.x + runway.w * 0.25)
    const py = Math.round(runway.y + runway.h / 2)
    win.webContents.sendInputEvent({ type: 'mouseDown', x: px, y: py, button: 'left', clickCount: 1 })
    win.webContents.sendInputEvent({ type: 'mouseUp', x: px, y: py, button: 'left', clickCount: 1 })
    await sleep(500)
    s4 = await snapshot('debug-timeline')
    // 点击 25% 位置应跳到历史步骤（在前几步，而不是停在断点的最后一步）
    dbgOk = dbgOk && s4.status.includes('已跳到第') && !s4.status.includes('第 8 步') && parseInt(s4.lineno, 10) !== 6
  }

  // 清空断点后继续：直接运行到结束并返回排序结果
  await clickIn('.ws-timeline .el-button', '清空', true)
  await sleep(300)
  await clickContinue('执行完成', 8000)
  const s5 = await snapshot('debug-done')
  dbgOk = dbgOk && s5.status.includes('执行完成') && s5.status.includes('[10, 13, 14, 29, 37]')
  console.log('SMOKE_DEEP debug ' + JSON.stringify({
    dbgOk, bpLine, timeline: s4 ? s4.status : 'no-runway',
    s2: { lineno: s2.lineno, varChanges: s2.varChanges, changedRects: s2.changedRects },
    s3: { status: s3.status, lineno: s3.lineno },
    s5: { status: s5.status },
  }))

  /* ---------- 合并两个有序链表：完成态链表视图 + 结果文本格式化 ---------- */
  let mergeOk = true
  const loadedMerge = await loadTemplate('Python - 合并两个有序链表')
  if (!loadedMerge) return false
  await clickRun()
  await clickContinue('执行完成', 8000)
  const mDone = await snapshot('merge-done')
  const mergeLog = await js("document.querySelector('.log-box').innerText")
  mergeOk = mDone.status.includes('执行完成') &&
    mDone.status.includes('1 -> 1 -> 2 -> 3 -> 4 -> 4 -> None') &&
    !mergeLog.includes('__kind__') &&
    mDone.rects >= 6
  console.log('SMOKE_DEEP merge ' + JSON.stringify({
    mergeOk,
    status: mDone.status,
    rects: mDone.rects,
    timeline: mDone.timelineCount,
    logs: mDone.logs,
  }))

  /* ---------- 任意代码：多函数 + 递归 + print 的调用/返回/作用域 ---------- */
  const loadedCustom = await loadTemplate('Python - 自定义代码')
  if (!loadedCustom) return false
  const customCode = [
    'def add(a, b):',
    '    c = a + b',
    '    return c',
    '',
    'def fact(n):',
    '    if n <= 1:',
    '        return 1',
    '    return n * fact(n - 1)',
    '',
    'x = add(1, 2)',
    'print("x =", x)',
    'y = fact(5)',
    'print("fact(5) =", y)',
  ].join('\n')
  await js(`(() => {
    const ta = document.querySelector('.code-input')
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set
    setter.call(ta, ${JSON.stringify(customCode)})
    ta.dispatchEvent(new Event('input', { bubbles: true }))
  })()`)
  await sleep(400)
  await clickRun()
  await clickStep(5)
  const a1 = await snapshot('arbitrary-call')
  // 停在 add 函数内部：调用栈显示 add，变量面板有 a / b / c，日志有 [调用] add
  let arbOk = a1.svgTexts.includes('add') &&
    a1.vars.some((s) => s.startsWith('c =')) &&
    a1.vars.some((s) => s.startsWith('a =')) &&
    a1.logs.some((s) => s.includes('[调用] add'))
  await clickStep(3)
  const a2 = await snapshot('arbitrary-out')
  const logText = await js("document.querySelector('.log-box').innerText")
  arbOk = arbOk && logText.includes('[返回] add → 3') &&
    logText.includes('x = 3') &&
    a2.vars.some((s) => s.startsWith('x = 3'))
  console.log('SMOKE_DEEP arbitrary ' + JSON.stringify({
    arbOk,
    a1: { status: a1.status, timeline: a1.timelineCount, vars: a1.vars, svgHead: a1.svgTexts.slice(0, 8) },
    a2: { status: a2.status, vars: a2.vars },
    logTail: logText.split('\n').slice(-8),
  }))

  /* ---------- C++ 辅助函数调用追踪（需本机 g++，无编译器时跳过） ---------- */
  let nativeOk = true
  let nativeInfo = { skipped: false }
  try {
    const engineStatus = backend.url ? await getJson(backend.url + '/api/status', 2000) : {}
    if (!engineStatus.compilers || !engineStatus.compilers.cpp) {
      nativeInfo.skipped = true
    } else {
      const loadedCpp = await loadTemplate('C++ - 二分查找')
      if (!loadedCpp) return false
      const cppCode = [
        'int add(int a, int b) {',
        '    int c = a + b;',
        '    return c;',
        '}',
        '',
        'int fact(int n) {',
        '    if (n <= 1) {',
        '        return 1;',
        '    }',
        '    return n * fact(n - 1);',
        '}',
        '',
        'int solve(vector<int>& nums, int target) {',
        '    int x = add(1, 2);',
        '    int y = fact(4);',
        '    return x + y + (int)nums.size();',
        '}',
      ].join('\n')
      await js(`(() => {
        const ta = document.querySelector('.code-input')
        const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set
        setter.call(ta, ${JSON.stringify(cppCode)})
        ta.dispatchEvent(new Event('input', { bubbles: true }))
      })()`)
      await sleep(400)
      await clickIn('.ws-toolbar .el-button', '运行', true)
      // 等待 C++ 编译与录制完成（状态不再是“运行中”）
      for (let i = 0; i < 48; i++) {
        await sleep(250)
        const s = await js("document.querySelector('.status-tag') ? document.querySelector('.status-tag').innerText : ''")
        if (s && !s.includes('运行中')) break
      }
      await sleep(350)
      await clickStep(3)          // 进入 add 内部
      const n1 = await snapshot('cpp-add')
      let cppOk = n1.svgTexts.includes('add') && n1.svgTexts.includes('solve') &&
        n1.vars.some((s) => s.startsWith('a = 1')) &&
        n1.logs.some((s) => s.includes('[调用] add'))
      await clickStep(3)          // add 返回后回到 solve
      const n2 = await snapshot('cpp-return')
      const cppLog = await js("document.querySelector('.log-box').innerText")
      cppOk = cppOk && cppLog.includes('[返回] add → 3')
      await clickStep(7)          // 进入 fact 递归（多帧调用栈）
      const n3 = await snapshot('cpp-fact')
      const cppLog2 = await js("document.querySelector('.log-box').innerText")
      cppOk = cppOk && n3.svgTexts.includes('fact') && cppLog2.includes('[调用] fact')
      await clickContinue('执行完成', 5000)
      const n4 = await snapshot('cpp-done')
      cppOk = cppOk && n4.status.includes('执行完成') && n4.status.includes('35')
      nativeOk = cppOk
      nativeInfo = {
        skipped: false, cppOk,
        n1: { vars: n1.vars, svgHead: n1.svgTexts.slice(0, 8) },
        n2: { status: n2.status },
        n3: { status: n3.status, svgHead: n3.svgTexts.slice(0, 8) },
        n4: { status: n4.status },
        cppLogTail: cppLog2.split('\n').slice(-8),
      }
    }
  } catch (e) {
    nativeOk = false
    nativeInfo = { skipped: false, error: String(e) }
  }
  console.log('SMOKE_DEEP native ' + JSON.stringify(nativeInfo))
  return ok && dbgOk && arbOk && nativeOk && mergeOk
}

/* ---------------- 生命周期 ---------------- */

let mainWindow = null

app.whenReady().then(async () => {
  Menu.setApplicationMenu(null)
  if (process.env.ALGO_VIZ_SMOKE) {
    app.commandLine.appendSwitch('disable-gpu')
    app.commandLine.appendSwitch('force-device-scale-factor', '1')
  }
  mainWindow = createWindow()
  if (!backendStarted) {
    backendStarted = true
    startBackend()
  }
  if (process.env.ALGO_VIZ_SMOKE) runSmoke(mainWindow, process.env.ALGO_VIZ_SMOKE)

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) mainWindow = createWindow()
  })
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})

app.on('before-quit', killBackend)
process.on('exit', killBackend)
