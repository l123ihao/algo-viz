<script setup>
import { state } from '../store/workspace'
</script>

<template>
  <div class="view-page about-view">
    <header class="view-head">
      <div>
        <h2>关于</h2>
        <p>AlgoViz · 算法可视化桌面应用</p>
      </div>
    </header>

    <div class="about-grid">
      <el-card shadow="never" class="about-hero">
        <div class="hero-badge">🧮</div>
        <div class="hero-text">
          <h3>算法可视化 <el-tag size="small" effect="dark" round>v2.0.0</el-tag></h3>
          <p>
            把力扣经典题单里的算法做成<strong>可逐步执行、可改代码、可看数组 / 链表 / 二叉树 / 栈变化</strong>的动画演示。
            Python 代码由 <code>sys.settrace</code> 真实执行，C++ / Java 在检测到本机编译器时插桩编译后真执行，
            不是预设动画。
          </p>
          <div class="stack-tags">
            <el-tag effect="plain" round>Vue 3</el-tag>
            <el-tag effect="plain" round>Electron</el-tag>
            <el-tag effect="plain" round>Element Plus</el-tag>
            <el-tag effect="plain" round>Vite</el-tag>
            <el-tag effect="plain" round>Python 3</el-tag>
          </div>
        </div>
      </el-card>

      <el-card shadow="never" class="about-card">
        <template #header><div class="card-head"><span>核心特性</span></div></template>
        <ul class="feature-list">
          <li><b>28 个内置模板</b>：二分、冒泡、选择、插入、快排、归并、链表、单调栈、二叉树遍历、递归等。</li>
          <li><b>真实执行</b>：Python 单步追踪；C++ / Java 编译插桩（含辅助函数 / 递归调用与返回值追踪）；无编译器时自动回退模拟。</li>
          <li><b>逐步回放</b>：支持下一步、上一步、自动播放 / 暂停、调速与手动停止。</li>
          <li><b>调试可视化</b>：点击行号设置断点、「继续」运行到下一个断点、时间轴任意跳转历史步骤；变量与数组元素相对上一步的变化实时高亮。</li>
          <li><b>多视图渲染</b>：数组指针、链表、（合并）双链表、单调栈、二叉树（中序横坐标布局）、递归调用栈。</li>
          <li><b>自定义代码</b>：自动识别 <code>solve</code> 签名并注入 <code>ListNode</code> / <code>TreeNode</code> 等环境。</li>
          <li><b>任意 Python 代码</b>：多函数 / 递归全部追踪，「调用 / 返回」单独成步，调用栈显示任意函数名与参数，局部变量随作用域切换，<code>print</code> 输出实时进入输出面板。</li>
          <li><b>随机数据</b>：一键生成随机数组、target 与第二组链表数据。</li>
        </ul>
      </el-card>

      <el-card shadow="never" class="about-card">
        <template #header><div class="card-head"><span>项目信息</span></div></template>
        <el-descriptions :column="1" border class="about-desc">
          <el-descriptions-item label="当前模板">{{ state.current ? state.current.name : '—' }}</el-descriptions-item>
          <el-descriptions-item label="模板总数">{{ state.templates.length }}</el-descriptions-item>
          <el-descriptions-item label="开源地址">
            <el-link type="primary" href="https://github.com/l123ihao/algo-viz" target="_blank" rel="noopener">github.com/l123ihao/algo-viz</el-link>
          </el-descriptions-item>
          <el-descriptions-item label="许可证">MIT License</el-descriptions-item>
        </el-descriptions>
      </el-card>
    </div>
  </div>
</template>
