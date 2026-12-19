# AGENTS.md — algo-viz

算法可视化桌面应用：**Electron + Vue 3 + Element Plus + Vite** 构建跨平台桌面端（主界面为左侧 Tab 切换），执行层复用 Python 引擎 `algo_viz.py`（`sys.settrace` 真执行 Python；C++/Java 检测到编译器时插桩编译真执行，否则回退 Python 模拟）。不是预设动画。

## Project

- 桌面端：`electron/`（主进程）+ `src/`（Vue 3 渲染进程）+ `web_server.py`（本地 JSON API 引擎后端）+ `algo_viz.py`（执行引擎与模板）。
- 技术栈：Electron 33、Vue 3.5、Element Plus 2.14（深色主题 + 图标）、Vite 8；Python 标准库（`http.server` / `sys.settrace` / `subprocess` / `ast`）。
- 用户文档：`README.md`、`使用说明.txt`（中文）。
- 旧版 tkinter 界面仍保留在 `algo_viz.py`（`App` / `ArrayView` / `SyntaxHighlighter`），tkinter 改为可选导入；桌面主入口已切换为 Electron。

## Commands

- 安装依赖：`npm install`
- 开发（Vite dev server + Electron）：`npm run dev`
- 构建前端：`npm run build`（输出 `dist/`，base './' 供 Electron `file://` 加载）
- 生产预览：`npm start`（构建 + `node scripts/run-electron.mjs`）
- 仅浏览器调试：`python web_server.py` + `npm run dev:web`（Vite 代理 `/api` → 127.0.0.1:8765）
- Electron 冒烟：`npm run smoke`（构建 + 启动 + 截图 `smoke-shot*.png`）；`npm run smoke -- --deep`（自动点模板 → 运行 → 单步，验证二分/二叉树/斐波那契/链表四类视图 + 断点/继续/时间轴 + 任意代码调用/返回/print）
- 后端 API 测试：`python smoke_test_web.py`（端口 8799，12 项用例，含断点/继续、任意代码、C++/Java 辅助函数真编译运行、合并链表完成态；不依赖 tkinter 的 Python 3 即可运行）
- 打包 Windows：`npm run dist:win`（electron-builder，产物在 `release/`；`extraResources` 携带 `algo_viz.py` 与 `web_server.py` 到 `resources/engine/`）
- 语法检查：`python -m py_compile algo_viz.py web_server.py`

## Architecture

### Electron 主进程（`electron/main.cjs`）
- `findPython()`：按 `ALGO_VIZ_PYTHON` → `python` / `python3` / `py -3` → 常见安装目录顺序探测 Python 3。
- `startBackend()`：选空闲端口，`spawn(python, ['-u', web_server.py, '--port', port, '--no-browser'])`，轮询 `GET /api/status` 就绪（15s 超时），错误写入 `backend.error`；退出时 `killBackend()` 回收子进程。
- `createWindow()`：开发模式（`VITE_DEV_SERVER_URL` + 非打包）加载 dev server，否则 `loadFile(dist/index.html)`；`contextIsolation: true`、`nodeIntegration: false`、`preload.cjs`。
- IPC：`ipcMain.handle('backend:info')` 返回 `{url, error, python}`；preload 通过 `contextBridge` 暴露 `window.algoViz.getBackendInfo()`。
- 冒烟模式：环境变量 `ALGO_VIZ_SMOKE=<png路径>`（可加 `ALGO_VIZ_SMOKE_ALL=1` 切三个 tab 各截一张、`ALGO_VIZ_SMOKE_DEEP=1` 做交互深度验证），完成后 `app.exit(code)`；渲染进程就绪标志为 `window.__ALGO_READY__`。
- 注意：外部环境若设置 `ELECTRON_RUN_AS_NODE=1`，Electron 会按纯 Node 运行导致 `app` 未定义；`scripts/*.mjs` 启动 Electron 前都会删除该变量。

### 后端引擎（`web_server.py` + `algo_viz.py`）
- `web_server.py`：`ThreadingHTTPServer`；`--port` / `--host` / `--no-browser`；CORS 全放行 + OPTIONS；API：`GET /api/templates`、`GET /api/status`（Python 版本、路径、模板数、compilers.cpp/java、tkinter）、`POST /api/run`（可带 `breakpoints` 显示行号数组）、`POST /api/step`、`POST /api/continue`（`{run_id, breakpoints}` 继续到下一断点）、`POST /api/stop`、`GET /api/events?run_id=&after=`（轮询，非 SSE）；静态托管 `dist/`（未构建时返回提示页）。
- 断点后端约定：`AlgorithmStepper.breakpoints`（行号集合）与 `continue_until_breakpoint`。`_pause()` 在 continue 模式下对非断点行只 `q.put(evt)` 不阻塞（事件仍完整记录，供时间轴/回退），命中 breakpoint 行或普通单步时清标记并 `resume.wait()` 暂停；`/api/continue` 设置新断点集合 + `continue_until_breakpoint=True` + `resume.set()`；`/api/run` 带 breakpoints 时直接设置（首个暂停点即断点）。非 Python 回退模拟模式用 `_map_breakpoints(bps, line_map)` 把显示行号映射回 `python_ref` 原始行号；native 模式事件已全部录制，断点/继续完全在前端 allEvents 上定位。
- 事件流：`RunSession` 收集 stepper 队列事件并预计算 `render = build_render_state(vars, highlight)` 与 `variables`；除 `line` / `done` 外，`call` / `return` 事件同样附带 `render` + `variables` + `call_stack`（供前端渲染调用时的作用域变量与调用栈）；`line` 事件携带 `call_stack`（任意用户函数的调用栈帧）；`done` 事件带 `result` + 高亮返回值下标；`seq` 单调递增供 `after` 增量拉取。用户 `print` 输出通过事件上的 `stdout` 字段传递（`_collect_events` 原样透传）。
- `/api/run`：`target` 字符串自动转 `int`（空串→None，非数字保留）；模板按 `meta['lang']` 分流 Python / native / 回退模拟（`python_ref` + `line_map`）。
- 任意 Python 代码追踪（`AlgorithmStepper` 重构）：`_make_tracer(on_outer_return)` 返回 `sys.settrace` 全局追踪器，只对 `co_filename == '<algo>'` 的帧返回本地追踪器（标准库 / `<setup>` 不进）；模块帧 `<module>` 只逐行 `_pause` 不压栈；任意用户函数在 `call` 时 `_push_frame`（压入 `{func, args, lineno}` 并发 `{'type':'call', 'func', 'args', 'vars': 函数入口局部变量, 'call_stack'}`），`return` 时 `_pop_frame`（弹栈并发 `{'type':'return', 'func', 'result', 'result_text', 'vars': 结束前局部变量, 'call_stack'}`）；solve 模式仅在「`frame.f_code is self.code_obj` 且 `len(call_stack)==1`」的最外层 solve 返回时经 `on_outer_return` 发 `done`（辅助函数/递归内层只发 `return`）；script 模式 `exec` 完整文件，结束后发 `done(result=None, vars=env)`。`_pause` 发出的 `line` 事件仍是唯一阻塞等待 `/api/step` 的事件（call/return 不暂停，会与 line 一起批量入队，前端按游标逐事件步进）。
- **print 捕获**：`run()` 用 `io.StringIO` + `_ThreadStdout` 代理（按线程 id 只捕获执行线程的 `sys.stdout.write`，其他线程照常输出到原 stdout）临时重定向；`_emit(evt)` 把自上个事件以来的新增文本写入 `evt['stdout']`；`call/return/line/done/error/stopped` 都走 `_emit`，因此 print 会附着在下一个事件上送达前端。
- `algo_viz.py` 分层：`TEMPLATES`（28 个）→ `AlgorithmStepper`（上述 Python 追踪）→ `_CPP_NATIVE_SOURCES` / `_JAVA_NATIVE_SOURCES` + `NativeStepper`（插桩源码 `@@STEP/@@END/@@DONE` 协议；内置模板仅插桩 `solve`，无 call/return 事件）+ `generate_native_program()`（自定义 C++/Java 多函数插桩生成）→ 快照工具（`get_array` / `get_pointers` / `get_stack` / `fmt_value` / `_serialize_tree` / `tree_layout` / `build_render_state`）→ tkinter 旧 GUI（`App` / `ArrayView` / `SyntaxHighlighter`，tkinter 缺失时导入为 None，仅 `main()` 弹提示）。
- **C++/Java 多函数插桩生成（`generate_native_program`）**：`_strip_code_line`（去注释/字符串，支持跨行块注释）→ `_parse_functions`（扫描顶层函数/方法定义：支持返回类型 + 模板参数列表按顶层逗号切分 `_split_top`、签名跨多行、函数体配对花括号；返回 `{name, ret_raw, ret_kind, params, header_start, brace_i, end_i}`；不解析单行函数、类内成员函数、函数指针）→ `_instrument_function` 对每个函数：入口插 `_make_call_lines`（`@@CALL name def_line` + 参数快照 + `@@END`）+ `_instrument_body` 逐行 `@@STEP`（该函数自己的参数/数组/链表快照）+ `_rewrite_returns` 将 return 改写成 `{ auto/retType __rv = expr; <@@RET 块>; return __rv; }`（void `return;` 同样发空结果；保持 1 行→1 行，行号不变）+ void 且体内无任何 `return` 时末尾补 `_make_return_lines(None)`（有 return 时不补，避免 Java unreachable 语句）+ Java 自动给缺 `static` 的方法补 `static`（`_ensure_java_static`）。`_make_return_lines` 按 `ret_kind` 用 `dump_nums/dump_ll`（Java 用 `dumpNums/dumpLL`）输出 `@@result=...` 后跟参数快照。`_gen_cpp_main` / `_gen_java_main` 在 `@@DONE` 行之后追加 solve 参数快照（前端 done 事件仍能显示最终数组/变量）。局限：只捕获函数参数（含数组/链表），函数内局部标量变量不显示；`_rewrite_returns` 按单行匹配，跨行 `return` 语句不插返回事件。
- `build_render_state(vars_, highlight=(), result=None)` 输出 `kind`：`array` | `stack` | `array_stack` | `linked_list` | `linked_list_two` | `binary_tree` | `empty`；`result` 用于 done 事件：返回 `linked_list` 字典时直接画完整 `result` 链（如合并链表返回 `dummy.next`，避免栈帧里 `head` 只剩尾节点），返回 `binary_tree` 时按树渲染，返回数值数组且变量里没有数组可画时画 `result` 数组；`_ll_single_state` 主链选择按 `(-len(values), rank)` 优先最长链；`fmt_value` 对 `linked_list` 输出 `1 -> 2 -> None`、`binary_tree` 输出 `<二叉树：N 个节点>`；`web_server` done 分支把 `result` 传给 `build_render_state` 并附加 `result_text`。
- 插入排序 / 快速排序等模板位于 `TEMPLATES`；`infer_setup_and_entry` 支持 `nums`（数组）/ `head`（链表）/ `head, head2`（合并）/ `root`（二叉树）。

### Vue 3 渲染进程（`src/`）
- `App.vue`：左侧 `el-tabs tab-position="left"` 四个 pane —— `workspace`（算法演示）/ `templates`（模板库）/ `settings`（设置）/ `about`（关于）；品牌区 `.brand` 与引擎状态 `.side-foot` 绝对定位覆盖在 tab 头部列；`onMounted` 调 `init()` 后置 `window.__ALGO_READY__ = true`。
- `store/workspace.js`：模块级单例 `reactive` state + 闭包运行时 `run`；`init()` → `initBackend()` → `/api/status` → `/api/templates`（默认载入 `Python - 二分查找`）；`runCode()` 启动执行并后台 `pollLoop`（每 100ms 拉事件）；Python 模式 `stepOnce()` 发 `/api/step` 后等待 pollLoop 取回新事件——call/return 事件不暂停，常与下一个 line 事件同批到达，`stepOnce` 的等待循环条件为「有新事件到达」，随后 `advanceCursor` 只推进一个事件，所以「下一步」会先经过 `[调用]` / `[返回]` 再走到下一条可执行行（不重复请求后端）；`logEvent` 新增 `call`（`[调用] func(args) · 深度 N`，日志类 `call`/青色）与 `return`（`[返回] func → 结果`，类 `ret`/紫色；`result_text` 缺失时用 `formatResultValue(evt.result)`），done 也用 `formatResultValue` 生成可读文本（链表 `1 -> 1 -> 2 -> None`、数组 `[10, 13, 14]`、把 `__kind__` 内部结构挡在 UI 外，不再直接 `JSON.stringify`）；`formatResultList/formatResultItem/formatResultValue` 位于 logStdout 后方；`continuing` 跳过事件与 `continueRun` 本地扫描时也补打 `stdout`（`logStdout`），`jumpToStep` 渲染 call/return 事件时更新状态文本并打印该步 `stdout`；`renderAt` 对 `line`/`call` 事件更新 `state.currentLine`（call 高亮函数定义行），`return` 保持返回行高亮；`varChanges` diff 跨作用域自动把新函数形参标为新增；`continueRun()`：有录制事件时在 `allEvents` 里向后找下一个断点行或终态（`stopAt`），否则置 `r.continuing=true` 发 `/api/continue`，由 `fetchOnce` 在到达断点/终态时自动停住并渲染；`fetchOnce` 是唯一拉取入口，`continuing` 期间只把游标跟到最新事件不逐帧渲染，命中后 `r.cursor` 直接跳到命中事件；`jumpToStep(idx)` 用于时间轴跳转（重放该步并重算 diff）；`toggleBreakpoint/clearBreakpoints` 维护 `state.breakpoints`（切换模板时清空）；`renderAt(r, idx)` 统一渲染事件并调用 `computeVarChanges(prevEvt, curEvt)` / `computeArrayChanges(prevEvt, curEvt)` 生成 `state.varChanges`（kind: up/down/new/changed）与 `state.arrayChanges`（下标数组）；`stopAt(r, idx, reason)` 处理断点暂停 / 终态；`state.cursor/totalSteps/continuing` 由 `refreshControls()` 同步，`canBack/canStep/canPlay/canContinue` 统一计算（continuing 时禁用步进类按钮）。
- `components/StateCanvas.vue`：纯声明式 SVG（viewBox 0 0 820 420）渲染上述所有 kind + 调用栈（底部 330 起，最多显示 12 帧，标题 `调用栈（深度 N，栈顶在右）`，栈帧显示任意函数名 `frame.func`（过长截断，`<module>` 显示「模块」）与 `args`，栈顶高亮 `▲ 当前`）；数组/链表指针箭头 marker id 为 `arrow-<hex>`；坐标算法与旧 web_ui/app.js 保持一致；`changed` prop（数组下标）让刚修改的数组盒子显示绿框 `#34d399` + 绿点；栈帧参数里二叉树/链表用摘要展示（`formatArg`）。
- `components/CodeEditor.vue`：行号 gutter + 高亮层 `<pre>` + 透明字 `textarea` 叠层；固定行高 20px 保证对齐与当前行滚动；`readonly` 在运行期间锁定编辑；`breakpoints` prop 在 gutter 绘制红点 `.bp.on`，点击行号 emit `toggle-breakpoint(lineno)`（`.ln` 宽 50px、左 padding 18px 留给圆点）；当前断点行 `.code-line.bp-line` 淡红底。
- `views/WorkspaceView.vue`：工具栏（运行/上一步/下一步/继续/自动播放/停止 + 速度 + 状态 tag）、调试时间轴面板 `.ws-timeline`（`el-slider` 使用本地可写 `timelineVal` + watch state.cursor 同步，`v-model` + `@change="onJump"` → `jumpToStep`；只绑 `:model-value` 会导致 Element Plus 的 change 回传旧值！）、断点计数 tag / 清空按钮、输入区、画布、代码、变量（`var-chip` 的 `chg-up/down/new/changed` 类 + ↑↓●＋ 标记 + 变化计数）、日志。
- Electron 深度冒烟（`ALGO_VIZ_SMOKE_DEEP=1` / `npm run smoke -- --deep`）除二分/二叉树/斐波那契/链表四类视图外，还覆盖：① 调试场景：点击交换行行号设断点 → 运行停在断点 → 下一步（断言 varChanges>0 且 changedRects>=2）→ 继续再次命中 → sendInputEvent 点击时间轴 25% 跳转（断言状态含「已跳到第」且不在第 8 步）→ 清空断点 → 继续直到执行完成 `[10,13,14,29,37]`；② 任意 Python 代码场景：加载「Python - 自定义代码」，用原生 textarea value setter + input 事件替换为 `add` / `fact` / `print` 代码 → 运行 → 下一步到 `add` 内部（断言调用栈 SVG 出现 `add`、变量面板有 `a`/`b`/`c`、日志含 `[调用] add`）→ 继续下一步（断言日志含 `[返回] add → 3`、`x = 3`，变量含 `x = 3`）；③ C++ 自定义辅助函数场景（`/api/status` 无 cpp 编译器时跳过）：替换为 `add` / `fact` / `solve` 代码 → 运行并轮询等待编译完成 → 单步到 `add` 内（栈含 `solve`+`add`、参数 `a=1,b=2`、日志 `[调用] add`）→ 单步到 `[返回] add → 3` → 单步到 `fact` 递归调用栈（栈含 `fact`）→ 点「继续」跳到完成并断言返回值 `35`、最终数组/参数快照仍在。注意测试里 `clickRun` 轮询 `tl-count` 首事件就绪与状态脱离「运行中」；`clickStep` 以「游标当前步数字增长」为完成条件（总步数异步变大不能作为判据）；`clickContinue(expectText)` 轮询等待状态命中；C++ 编译需等状态脱离「运行中」。④ 合并两个有序链表：运行 → 继续到完成，断言状态含 `1 -> 1 -> 2 -> 3 -> 4 -> 4 -> None`、日志无 `__kind__`、画布矩形 >= 6（完整 result 链）。
- `utils/highlight.js`：单遍正则分词输出 `tok-*` span（Python / C++ / Java，C++/Java 预处理指令 `tok-pre`）。
- `views/*`：`WorkspaceView`（工具栏、输入、画布、代码、变量、日志自动滚底）、`TemplatesView`（语言筛选 + 搜索 + 卡片载入并切回 workspace）、`SettingsView`（步进间隔、引擎信息 `el-descriptions`、重新检测）、`AboutView`。
- `styles/main.css`：深色主题 CSS 变量 + Element Plus 深色变量微调；左侧 tab 头部宽 `--side-w: 200px`，头部 `padding: 80px 10px 54px` 预留品牌区/底部状态；隐藏 `el-tabs__active-bar`，激活项渐变高亮。
- `api.js`：Electron 下等待 `window.algoViz.getBackendInfo()` 拿绝对地址；纯浏览器下 `baseUrl` 为空走同源 `/api`（Vite 代理）。

## Conventions

- **Python 引擎零第三方依赖**：`algo_viz.py` / `web_server.py` 只 import 标准库；前端仅 Vue 3 / Element Plus / icons / Vite / Electron（`package.json` 中均放 devDependencies，前端由 Vite 打包进 `dist/`）。
- **`base: './'`**：Vite 必须相对路径，否则 Electron `file://` 加载白屏。
- **GUI/渲染线程不阻塞**：Python 执行总在后台线程，经队列 + `/api/events` 轮询；前端按游标回放，不直接等长请求。
- **运行期间锁定编辑器**（`CodeEditor readonly = state.running`），保证高亮行与已执行代码一致。
- **指针变量命名约定**（渲染识别依赖，改前端/引擎需同步）：
  - 数组：`l` `r` `mid` `i` `j` `min_idx`
  - 链表：`head` `cur` `prev` `nxt` `slow` `fast`
  - 数组变量：`nums` `arr` `a` `lst` 等；栈：`stack`；树：`root` / `node`
- **界面文案为中文**，UTF-8；代码字体 `Consolas`，界面字体 `Microsoft YaHei UI`；SVG 布局坐标约定 viewBox `0 0 820 420`。
- **模板添加模式**：Python 模板在 `TEMPLATES` 提供 `code/nums/target/setup/entry`；C++/Java 模板额外提供 `python_ref` + `line_map`（模拟回退）与 `_CPP_NATIVE_SOURCES` / `_JAVA_NATIVE_SOURCES` 同名插桩源码；用户改代码走 `generate_native_program()`。
- **真执行插桩协议**：`@@STEP <显示行号>` + `key=value` 快照行 + `@@END`；`@@CALL <函数名> <定义行号>` + 参数 `key=value` 行 + `@@END`；`@@RET <函数名>` + `@@result=<返回值文本>` + 参数 `key=value` 行 + `@@END`；结束 `@@DONE result=...`（生成程序其后可附参数快照行）+ `@@END`。快照编码：标量 `k=3`、数组 `k=[1,3,5]`、链表 `k=<LL>1,2,3`（空链 `<LL>`，`None` 为 `k=None`）。`NativeStepper._parse_output` 维护 `call_stack`：`@@CALL` 压栈并发 `call` 事件（args/vars/call_stack），`@@RET` 弹栈并发 `return` 事件（`result` 经 `_parse_result_text` 解析标量/数组/链表、`result_text=fmt_value(result)`、`call_stack` 弹栈后快照）；`line` 事件若栈非空也带 `call_stack`。内置 native 模板输出只有 `@@STEP/@@DONE`，不会触发栈逻辑。
- **改动验证**：改前端/Electron 后跑 `npm run build` + `npm run smoke -- --deep` 并查看 `smoke-shot*.png`；改 Python 引擎后跑 `python -m py_compile algo_viz.py web_server.py` 与 `python smoke_test_web.py`（7/7 通过）。
- **打包 / Release**：`git push` 不更新 Releases；Electron 打包用 `npm run dist:win`（产物 `release/`，注意安装包依赖本机 Python 3，打包内置 Python 运行时尚未实现）；旧 `算法可视化.spec` 为 PyInstaller tkinter 旧版遗留，输出目录与 Vite 的 `dist/` 冲突，勿与前端构建混用。
