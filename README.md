# 算法可视化工具（algo-viz）

面向 Windows / 跨平台的算法可视化桌面应用：把力扣经典题单里的算法做成**可逐步执行、可改代码、可看数组 / 链表 / 二叉树 / 栈 / 递归调用栈变化**的动画演示，适合刷题学习、教学演示和调试理解。

- **桌面端**：Electron + Vue 3 + Element Plus + Vite，左侧 Tab 切换模块（算法演示 / 模板库 / 设置 / 关于）
- **执行引擎**：Python 3 真实执行（`sys.settrace` 单步追踪），C++ / Java 在检测到本机编译器时插桩编译后真执行，不是模拟动画
- **零前端后端框架魔法**：Python 引擎零第三方依赖；前端依赖仅 Vue 3 / Element Plus / Electron / Vite

---

## 下载

**最新版本：v2.0.0（Electron 桌面版，Windows）**

- [📥 AlgoViz-Setup-2.0.0.exe（Windows 安装包，推荐）](https://github.com/l123ihao/algo-viz/releases/download/v2.0.0/AlgoViz-Setup-2.0.0.exe)
- [📦 AlgoViz-2.0.0-x64.exe（Windows 便携版，双击即用）](https://github.com/l123ihao/algo-viz/releases/download/v2.0.0/AlgoViz-2.0.0-x64.exe)
- [所有版本（Releases）](https://github.com/l123ihao/algo-viz/releases)

> 首次运行若遇到 Windows SmartScreen 提示，点“更多信息 → 仍要运行”即可。
> 安装包需要本机已安装 Python 3（勾选“Add Python to PATH”）；C++ / Java 真执行可选安装 MinGW g++ / JDK。旧版 v1.0.0 的 tkinter exe 仍保留在历史 Release 中。

---

## 快速开始

### 环境要求

- Node.js 18+（推荐 20 / 22）与 npm
- Python 3.8+（需在 PATH 中；也可用环境变量 `ALGO_VIZ_PYTHON` 指定解释器路径）
- 可选：MinGW g++ / JDK（用于 C++ / Java 真执行；未安装时自动回退模拟演示）
- tkinter 不再是必需（仅旧版 tkinter 桌面界面需要）

### 安装与运行

```bash
npm install            # 安装前端与 Electron 依赖
npm run dev            # 开发模式：Vite dev server + Electron（热更新）
npm run build          # 仅构建 Vue 前端到 dist/
npm start              # 构建后以 Electron 运行（生产预览）
npm run smoke          # Electron 冒烟测试（构建 + 启动 + 截图，需 Python 3）
npm run smoke -- --deep  # 深度冒烟：自动点击模板 → 运行 → 单步，验证四类视图
npm run dist:win       # 打包 Windows 安装包 / 便携版到 release/（electron-builder）
```

> `npm run dev` / `npm start` 会由 Electron 主进程自动拉起 `web_server.py`（随机端口、不弹浏览器），关闭应用时自动结束 Python 进程。
>
> 纯浏览器调试：先 `python web_server.py`（默认 8765），再 `npm run dev:web`（Vite 将 `/api` 代理到 8765）。

### 降级说明

- 未检测到 Python 3：界面会显示「引擎离线」提示，算法演示不可用（设置页会给出原因）。
- 未检测到 g++ / javac：C++ / Java 模板自动回退为等价的 Python 模拟回放，仍可逐步演示。

---

## 功能特性

- **28 个算法模板**（按力扣经典题单挑选）
  - Python：自定义代码、二分查找、线性查找、冒泡排序、选择排序、插入排序、快速排序、归并排序、斐波那契（递归）、链表反转、链表删除节点、单调栈、两数之和 II、长度最小的子数组、每日温度、合并两个有序链表、环形链表、删除链表倒数第 N 个节点、二叉树前序遍历、二叉树层序遍历
  - C++ / Java：二分查找、冒泡排序、链表反转、合并两个有序链表
- **左侧 Tab 主界面**（Element Plus `el-tabs` 左侧模式）：算法演示 / 模板库 / 设置 / 关于
- **多种视图**：数组（`l / r / mid / i / j / min_idx` 指针 + 范围高亮）、链表（单链表 / 合并双链表 + 指针）、单调栈（数组 + 栈）、二叉树（中序横坐标 + 深度纵坐标布局，当前节点高亮）、递归调用栈（栈帧深度与参数）
- **逐步回放**：运行 / 上一步 / 下一步 / 自动播放 / 暂停 / 停止 / 调速
- **任意 Python 代码全程可视化**
  - 无论是否定义 `solve`：顶层语句、自定义函数、辅助函数、递归调用**全部逐步追踪**（只过滤标准库/准备代码）
  - **函数调用过程**：进入函数产生「调用」步骤（函数名 + 实参快照），返回产生「返回」步骤（返回值），日志分别以 `[调用]` / `[返回]` 显示；调用栈面板显示每个栈帧的函数名、参数与当前栈顶（不限 `solve`，任意函数名）
  - **作用域变量**：进入函数后变量面板切换为该函数局部变量（含参数与新建局部变量），返回后回到上层作用域；每步继续显示相对上一步的新增/增大/减小/修改标记
  - **print 输出**：用户代码的 `print` 结果实时进入「输出」面板（按线程隔离捕获，不影响外部输出）
  - 内部调用生成器/装饰器等高级特性、导入的第三方库函数不进入逐行（避免步入标准库）

- **C++ / Java 辅助函数调用追踪（真执行）**
  - 修改任意 C++ / Java 自定义代码（或编辑模板后）会重新插桩生成完整程序，检测到 g++ / javac 时编译运行
  - 代码里所有自定义函数（`solve` + 辅助函数 + 递归）都会被追踪：函数入口产生 `[调用] 函数名(参数…) · 深度 N`，`return` 产生 `[返回] 函数名 → 返回值`，调用栈显示任意函数名与参数快照
  - 函数体内每条语句仍逐行产生步骤，并打印该函数的参数快照（数组 / 链表参数的变化实时可见）；`return` 语句被自动改写为「先发返回事件再真正返回」，void 函数无显式 return 时也会发返回事件
  - 说明：C++ / Java 目前只捕获函数参数（含数组 / 链表），函数内部局部标量变量仍不显示；`print` 输出捕获仅 Python 引擎支持

- **调试可视化**
  - **断点**：点击代码行号设置 / 取消断点（红点）；设了断点时点「运行」直接停在第一个断点
  - **继续到断点**：跳过非断点行（仍记录全部历史事件），命中下一个断点或运行结束时暂停
  - **时间轴**：拖动 / 点击时间轴可任意跳转到已执行的历史步骤，滑块显示「当前步 / 总步数」
  - **变化高亮**：变量面板标记本步新增（＋）/ 增大（↑ 绿）/ 减小（↓ 红）/ 修改（● 黄）；数组盒子高亮刚被修改的元素（绿框 + 绿点）；跳到历史步骤时同样按上一步重算差异
- **代码编辑器**：Python / C++ / Java 语法高亮，当前执行行高亮，运行期间锁定编辑
- **随机数据**：一键生成随机数组、target、第二组链表数据
- **模板库**：按语言筛选 / 搜索，点击卡片载入演示

---

## 项目结构

```
algo-viz/
├── electron/                # Electron 主进程
│   ├── main.cjs             # 窗口、Python 引擎发现与拉起、IPC、退出回收、冒烟模式
│   └── preload.cjs          # contextBridge 暴露 getBackendInfo
├── src/                     # Vue 3 渲染进程
│   ├── main.js              # 入口（Element Plus + 深色主题）
│   ├── App.vue              # 外壳：左侧 el-tabs 切换 + 品牌区 + 引擎状态
│   ├── api.js               # 后端地址解析与 fetch 封装
│   ├── store/workspace.js   # 全局状态 + 运行 / 轮询 / 单步 / 回退 / 播放状态机
│   ├── components/
│   │   ├── StateCanvas.vue  # SVG 渲染：数组 / 链表 / 栈 / 二叉树 / 递归调用栈
│   │   └── CodeEditor.vue   # 行号 + 高亮层 + textarea 代码编辑器
│   ├── utils/highlight.js   # Python / C++ / Java 语法高亮
│   ├── views/               # WorkspaceView / TemplatesView / SettingsView / AboutView
│   └── styles/main.css      # 全局样式与 Element Plus 深色变量微调
├── scripts/                 # dev / smoke / run-electron 启动脚本
├── index.html               # Vite 入口 HTML
├── vite.config.mjs          # base './'、/api 代理
├── package.json             # 依赖、脚本、electron-builder 配置
├── algo_viz.py              # Python 执行引擎（模板 / 双 trace / native 插桩 / 渲染状态）
├── web_server.py            # 本地 HTTP JSON API 后端（Electron 与浏览器共用）
├── smoke_test_web.py        # 后端 API 冒烟测试（python smoke_test_web.py）
└── 使用说明.txt / README.md
```

---

## 代码怎么写

### 函数模式（定义了 `solve`）
```python
# 数组类
def solve(nums, target):
    l, r = 0, len(nums) - 1
    while l <= r:
        mid = (l + r) // 2
        if nums[mid] == target:
            return mid
        elif nums[mid] < target:
            l = mid + 1
        else:
            r = mid - 1
    return -1
```

```python
# 链表类（ListNode 自动注入，head 已由 nums 构建好）
def solve(head, target):
    prev = None
    cur = head
    while cur:
        nxt = cur.next
        cur.next = prev
        prev = cur
        cur = nxt
    return prev
```

- `solve(nums, target)` / `solve(nums)` → 数组视图
- `solve(head, target)` / `solve(head)` → 链表视图（自动注入 `ListNode`，`nums` 构建 `head`）
- `solve(head, head2)` → 合并两个链表视图
- `solve(root, target)` → 二叉树视图（自动注入 `TreeNode`，`nums` 按层序建树）

### 任意代码模式（没有 `solve`）

整个文件按主程序逐行执行：顶层语句、自定义函数、递归、`print` 都会进入时间轴，调用/返回单独成步，`if __name__` 之类的普通 Python 写法同样适用（输入用 `input()` 读取本机终端，不推荐）。

> C++ / Java 说明：C++ / Java 真执行支持自定义辅助函数 / 递归的调用与返回追踪（调用栈、参数快照、返回值均已可视化）；与 Python 引擎相比，目前不捕获函数内部的局部标量变量，也不捕获用户 `print` 输出（Python 引擎完整支持）。

### 指针变量命名约定

- 数组：`l` `r` `mid` `i` `j` `min_idx`
- 链表：`head` `cur` `prev` `nxt` `slow` `fast`
- 数组名：`nums` `arr` `a` `lst` 等；栈：`stack`

---

## 更新方向（Roadmap）

- [x] **Vue 3 + Electron + Element Plus 桌面端重构**：左侧 Tab 主界面、SVG 视图组件化、深色 UI
- [x] **C++ / Java 真执行模式**（检测 MinGW / JDK，失败回退模拟）
- [x] **本地 Web 版**（`web_server.py` 托管 `dist/`，与 Electron 共用后端 API）
- [x] **步骤回退**、**递归调用栈可视化**、**随机数据生成**、**代码语法高亮**
- [x] **二叉树视图**（前序 / 层序遍历模板）
- [x] **调试可视化**：断点、继续到断点、时间轴任意跳转、变量 / 数组变化高亮
- [x] **任意 Python 代码可视化**：多函数 / 递归调用与返回成步、通用调用栈、局部变量作用域、print 输出捕获
- [x] **C++ / Java 辅助函数调用追踪**：多函数插桩、调用 / 返回事件、递归调用栈、参数与返回值快照
- [ ] **C++ / Java 局部标量变量**：函数内部局部变量显示与 print 输出捕获
- [ ] **更多算法模板**：N 叉树 / 图 BFS / DFS、二分答案、滑动窗口进阶、动态规划（背包 / 最长子序列）
- [ ] **复杂度标注** 与 **算法对比模式**（同一输入并排对比多个算法）
- [ ] **主题切换**（浅色 / 深色）、**多语言界面**
- [ ] **打包内置 Python 运行时**（当前 Electron 安装包依赖本机 Python 3）
- [ ] **内置模板编辑 / 收藏** 与 **自定义视图插件**

---

## 后端引擎测试

```bash
python smoke_test_web.py
```

验证 12 项：Python 二分（target 字符串转换 / 不存在）、Python 冒泡、C++ native 二分与冒泡、斐波那契递归调用栈、二叉树前序遍历（7 节点 6 边，根深度 0）、冒泡排序断点 + 继续（停在断点行 → 继续命中下一次断点 → 清空断点后完成并返回排序结果）、任意代码（`add` / `fact` 多函数调用与递归、`[调用]`/`[返回]` 事件、作用域变量、`print` 捕获）、C++ 自定义代码辅助函数（真编译运行，`add` / `fact` 递归调用栈与返回值）、Java 自定义代码辅助函数（真编译运行）、合并两个有序链表完成态（返回链表可读文本 + 完整 result 链渲染）。

Electron 侧可跑 `npm run smoke -- --deep`：自动点击模板、运行、单步，并覆盖断点 → 停在断点 → 下一步（验证变量/数组变化高亮）→ 继续 → 时间轴跳转 → 清空断点运行完成 → 任意 Python 代码（`add` 内调用栈/局部变量、返回与 print 输出）→ C++ 自定义辅助函数（`add` / `fact` 调用栈与返回，检测到 g++ 时运行，无编译器自动跳过），逐场景截图到 `smoke-shot-*.png`。

---

## 旧版说明（tkinter 桌面版 / 浏览器版）

- `algo_viz.py` 仍保留经典 tkinter 桌面界面（需带 tkinter 的 Python，`python algo_viz.py`），但已被 Electron 版取代，不再作为主要入口。
- `python web_server.py` 仍可单独启动后端并静态托管 `dist/`（需先 `npm run build`），或双击 `启动Web版.bat`。

## 许可证

MIT License
