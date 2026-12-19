<script setup>
import { computed, onMounted } from 'vue'
import { DataAnalysis, Collection, Setting, InfoFilled } from '@element-plus/icons-vue'
import { state, init } from './store/workspace'
import WorkspaceView from './views/WorkspaceView.vue'
import TemplatesView from './views/TemplatesView.vue'
import SettingsView from './views/SettingsView.vue'
import AboutView from './views/AboutView.vue'

const engineDotClass = computed(() => (state.backendOk ? 'on' : 'off'))

onMounted(async () => {
  try {
    await init()
  } finally {
    window.__ALGO_READY__ = true
  }
})
</script>

<template>
  <div class="app-shell">
    <!-- 左上角品牌区（覆盖在左侧 tab 栏顶部） -->
    <aside class="brand">
      <div class="brand-logo">🧮</div>
      <div class="brand-text">
        <div class="brand-name">算法可视化</div>
        <div class="brand-sub">AlgoViz · 真执行</div>
      </div>
    </aside>

    <!-- 左侧 Tab 切换主界面 -->
    <el-tabs v-model="state.activeTab" tab-position="left" class="main-tabs">
      <el-tab-pane name="workspace">
        <template #label>
          <span class="tab-label"><el-icon><DataAnalysis /></el-icon><span>算法演示</span></span>
        </template>
        <WorkspaceView />
      </el-tab-pane>

      <el-tab-pane name="templates">
        <template #label>
          <span class="tab-label"><el-icon><Collection /></el-icon><span>模板库</span></span>
        </template>
        <TemplatesView />
      </el-tab-pane>

      <el-tab-pane name="settings">
        <template #label>
          <span class="tab-label"><el-icon><Setting /></el-icon><span>设置</span></span>
        </template>
        <SettingsView />
      </el-tab-pane>

      <el-tab-pane name="about">
        <template #label>
          <span class="tab-label"><el-icon><InfoFilled /></el-icon><span>关于</span></span>
        </template>
        <AboutView />
      </el-tab-pane>
    </el-tabs>

    <!-- 左下角引擎连接状态 -->
    <footer class="side-foot">
      <span class="dot" :class="engineDotClass"></span>
      <span class="foot-text">{{ state.backendOk ? 'Python 引擎已连接' : '引擎离线' }}</span>
      <span class="foot-ver">v2.0.0</span>
    </footer>
  </div>
</template>
