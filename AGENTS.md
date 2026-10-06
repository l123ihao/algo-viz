# AGENTS.md — algo-viz

算法可视化桌面工具：用 tkinter 把力扣经典算法做成可逐步执行、可改代码、可看数组/链表/栈变化的动画。零第三方依赖，Python 代码真实执行（`sys.settrace`），不是模拟动画。

## Project

- 单文件 Python 3 应用：`algo_viz.py`（约 2800 行），入口 `if __name__ == '__main__': main()`。
- 技术栈：标准库 `tkinter`（GUI）+ `sys.settrace`（Python 逐步执行）+ `subprocess`（C++/Java 编译运行）+ `ast`/`queue`/`threading`。
- 用户文档：`README.md`、`使用说明.txt`（中文）。
- 打包：`算法可视化.spec`（PyInstaller）；`dist/` 已被 `.gitignore` 忽略。

## Commands

- 运行：`python algo_viz.py`（Windows 可双击 `启动算法可视化.bat`）
- 语法检查：`python -m py_compile algo_viz.py`
- 打包 exe：
  ```bash
  pip install pyinstaller
  pyinstaller --onefile --windowed --name 算法可视化 algo_viz.py
  ```
  或 `pyinstaller 算法可视化.spec`
- 无测试套件、无 lint 配置；改动后用 `py_compile` 验证即可。

## Architecture

`algo_viz.py` 内部按顺序分层：

- `TEMPLATES` dict：23 个内置模板。Python 模板 `lang='python'` 真执行；C++/Java 模板优先走真执行（内置模板用 `_CPP_NATIVE_SOURCES`/`_JAVA_NATIVE_SOURCES` 插桩源码；修改后的代码用 `generate_native_program()` 动态生成），检测不到 g++/javac 时回退 `python_ref`（等价 Python 脚本）+ `line_map` 模拟演示。
- 模板准备代码常量：`_LISTNODE_SETUP`、`_BUILD_LIST_SETUP`、`_MERGE_SETUP`、`_CYCLE_SETUP` 等，在用户代码前注入 `ListNode` / `build_list` / 构建 `head`。
- `infer_setup_and_entry()`：根据用户 `solve` 签名推断视图类型与入口，约定 `solve(nums, target)`→数组、`solve(head, ...)`→链表、`solve(head, head2)`→合并链表。
- `AlgorithmStepper`：Python 执行引擎。后台 daemon 线程里 `compile` + `sys.settrace`，每执行一行 `_pause()` 阻塞并把快照放入 `queue.Queue`；分 solve 模式与任意代码模式（无 `solve` 时整个文件逐步执行）。solve 模式下 tracer 追踪 `call`/`return` 事件维护 `self.call_stack`（递归调用栈帧，含参数快照），`line` 事件携带 `call_stack` 字段；只有最外层 solve 返回才放 `done` 事件。
- `_CPP_NATIVE_SOURCES` / `_JAVA_NATIVE_SOURCES` + `NativeStepper`：C++/Java 真执行引擎。每份插桩源码在语句前打印 `@@STEP <显示行号>` / 变量快照 / `@@END`，结束打印 `@@DONE result=...` / `@@END`；`NativeStepper` 负责编译、运行、逐行解析成与 `AlgorithmStepper` 相同的队列事件。`_find_compiler(lang)` 检测 g++/javac 是否可用（带缓存）；javac 除 PATH 外还会搜索 `D:\Java\*`、`C:\Program Files\Java\*` 等常见 JDK 目录，`_find_java_runner()` 返回可用的 java.exe。
- `generate_native_program(lang, code)`：自定义 C++/Java 代码生成器。解析 `solve` 签名（返回类型/参数），在 solve 函数体每条语句前插入打印块（行号 = 编辑器原始行号），生成完整可编译程序（preamble + 插桩 solve + main）。只插桩 `solve`，逐行显示参数（数组/链表/标量）变化，局部变量不显示。
- 快照工具：`get_array` / `get_pointers` / `get_stack` / `fmt_value` / `parse_nums`，从变量快照提取数组、指针、栈供渲染。
- `_SYNTAX_KEYWORDS` / `_SYNTAX_BUILTINS` + `SyntaxHighlighter`：编辑器语法高亮（Python/C++/Java），零依赖正则按行着色，tag 前缀 `syn_`。
- `ArrayView`：tkinter Canvas 渲染，按快照自动分派数组 / 栈 / 链表视图（链表带环检测与环入口绘制）。
- `App`：GUI 主类。构建界面、载入模板、打开文件、run/step/play/stop 控制，用 `root.after(50)` 轮询执行队列（`poll_queue`），把快照渲染到画布和变量面板；`run()` 对 cpp/java 在检测到编译器时走 `_start_native()`。
- `main()`：创建 `tk.Tk()` 与 `App`，绑定关闭回调，进入主循环。

## Conventions

- **零第三方依赖**：只 import 标准库，新功能不得引入第三方包（打包脚本除外）。
- **GUI 线程不阻塞**：代码执行必须在后台线程跑（`AlgorithmStepper` / `NativeStepper`），通过 `self.q` 队列回传事件；GUI 侧用 `after` 轮询，不要直接在工作线程碰 tkinter 控件。
- **运行期间锁定编辑器**（`set_buttons_running(True)` 会把 `code_text` 设为 disabled），保证行号与 trace 不错位。
- **指针变量命名约定**（渲染识别依赖它，改渲染时必须同步）：
  - 数组指针：`l` `r` `mid` `i` `j` `min_idx`
  - 链表指针：`head` `cur` `prev` `nxt` `slow` `fast`
  - 数组变量：`nums` `arr` `a` `lst` 等；栈变量：`stack`
- **UI 文案为中文**，文件编码 UTF-8（文件头有 `# -*- coding: utf-8 -*-`）；代码编辑区字体 `Consolas`，界面字体 `Microsoft YaHei UI`。
- **模板添加模式**：新模板进 `TEMPLATES` dict；Python 模板提供 `code`，C++/Java 模板额外提供 `python_ref` + `line_map`（模拟回退用）和 `_CPP_NATIVE_SOURCES` / `_JAVA_NATIVE_SOURCES` 同名插桩源码（内置真执行用）；用户改代码后走 `generate_native_program()`，无需手写插桩源。
- **真执行插桩协议**：插桩源码每步输出 `@@STEP <模板显示行号>`、若干 `key=value` 快照行、`@@END`；结束输出 `@@DONE result=...` + `@@END`。快照编码：标量 `key=3`、数组 `key=[1,3,5]`、链表 `key=<LL>1,2,3`（空链 `<LL>`，None 为 `key=None`）。`generate_native_program` 生成的代码遵循同一协议。
- **语法高亮**：关键字/内置名在 `_SYNTAX_KEYWORDS` / `_SYNTAX_BUILTINS`，tag 前缀 `syn_`；编辑时 `<<Modified>>` 防抖后经 `apply_syntax_highlight()` 重刷，运行高亮用 `current` tag 单独重加。

## Notes

### 本地 Web 版（已完成）
- 新增 `web_server.py`：本地 HTTP 服务（`http://127.0.0.1:8765`），API 为 `/api/templates`、`/api/run`、`/api/step`、`/api/stop`、`/api/events`（轮询，非 SSE），静态服务 `web_ui/`；启动后自动打开浏览器。
- 新增 `web_ui/`：`index.html` + `style.css`（深色现代 UI）+ `app.js`（模板列表、代码高亮、SVG 渲染数组/链表/栈、运行/下一步/自动播放/停止）。
- `algo_viz.py` 新增 `build_render_state(vars_, highlight)`：把变量快照转成前端可直接绘制的纯数据（`kind: array|linked_list|linked_list_two|stack|array_stack|empty`）。
- 前端事件：后端在 `/api/events` 里对每个 line/done 事件预计算 `render` 和 `variables`。
- `web_server._start_run()` 中 `target` 会从字符串自动转 `int`（非数字字符串保留原值），避免 Python 二分 `int < str` 异常。
- 冒烟测试：`smoke_test_web.py`，启动端口 8799 的测试服务，覆盖 Python 二分（target 字符串→int、target 不存在）、Python 冒泡、C++ native 二分、C++ native 冒泡，验证事件流 + `done.result` + `render` 字段。`python smoke_test_web.py` 全部通过退出码 0。
- 启动：`python web_server.py`（或双击 `启动Web版.bat`）；旧 tkinter 版仍为 `python algo_viz.py`。

### 打包 / Release
- `git push` 只更新源码仓库，**不会**自动更新 GitHub Releases；Release 资产（exe）需单独打包上传或走 Actions。
- 打包：`pyinstaller --onefile --windowed --name 算法可视化 algo_viz.py`（或 `pyinstaller 算法可视化.spec`）。
