<script setup>
import { computed, ref } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { state, refreshEngineInfo } from '../store/workspace'
import { getBaseUrl } from '../api'

const refreshing = ref(false)

const engine = computed(() => state.engine || {})
const compilers = computed(() => engine.value.compilers || {})
const baseUrl = computed(() => getBaseUrl() || '同源代理（Vite / 本地 Web）')

async function refresh() {
  refreshing.value = true
  try {
    await refreshEngineInfo()
  } catch (e) { /* 忽略 */ }
  setTimeout(() => { refreshing.value = false }, 300)
}
</script>

<template>
  <div class="view-page settings-view">
    <header class="view-head">
      <div>
        <h2>运行设置</h2>
        <p>调整回放节奏，查看执行引擎与本机编译器的检测结果</p>
      </div>
    </header>

    <div class="settings-grid">
      <el-card shadow="never" class="setting-card">
        <template #header>
          <div class="card-head"><span>播放节奏</span></div>
        </template>
        <div class="setting-row">
          <div class="setting-label">
            <b>自动播放步进间隔</b>
            <span>每一步执行之间的等待时间，和演示页工具栏滑块同步</span>
          </div>
          <div class="setting-ctrl">
            <el-slider v-model="state.speed" :min="50" :max="2000" :step="50" />
            <span class="speed-read">{{ (state.speed / 1000).toFixed(2) }}s</span>
          </div>
        </div>
        <div class="setting-row">
          <div class="setting-label">
            <b>恢复默认节奏</b>
            <span>默认 500ms，适合大多数排序 / 查找演示</span>
          </div>
          <div class="setting-ctrl">
            <el-button size="small" @click="state.speed = 500">恢复 0.50s</el-button>
          </div>
        </div>
      </el-card>

      <el-card shadow="never" class="setting-card">
        <template #header>
          <div class="card-head">
            <span>执行引擎</span>
            <el-button size="small" :icon="Refresh" :loading="refreshing" @click="refresh">重新检测</el-button>
          </div>
        </template>

        <el-alert v-if="!state.backendOk" type="error" :closable="false" show-icon
          title="Python 引擎未连接"
          :description="state.backendError || '请安装 Python 3 并加入 PATH，或通过环境变量 ALGO_VIZ_PYTHON 指定解释器后重启应用。'" />

        <el-descriptions v-else :column="1" border size="default" class="engine-desc">
          <el-descriptions-item label="引擎地址">{{ baseUrl }}</el-descriptions-item>
          <el-descriptions-item label="引擎版本">{{ engine.version || '—' }}</el-descriptions-item>
          <el-descriptions-item label="Python 版本">{{ engine.python || '—' }}</el-descriptions-item>
          <el-descriptions-item label="Python 路径">
            <span class="mono">{{ engine.executable || '—' }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="模板数量">{{ engine.templates ?? '—' }}</el-descriptions-item>
          <el-descriptions-item label="tkinter">
            <el-tag :type="engine.tkinter ? 'success' : 'info'" size="small" effect="plain" round>
              {{ engine.tkinter ? '可用（经典桌面版）' : '未安装（不影响 Electron 版）' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="C++ 编译器">
            <el-tag :type="compilers.cpp ? 'success' : 'warning'" size="small" effect="dark" round>
              {{ compilers.cpp ? '已检测到（真执行）' : '未检测到（回退模拟）' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="Java 编译器">
            <el-tag :type="compilers.java ? 'success' : 'warning'" size="small" effect="dark" round>
              {{ compilers.java ? '已检测到（真执行）' : '未检测到（回退模拟）' }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <el-alert class="engine-note" type="info" :closable="false" show-icon
          title="关于 C++ / Java 真执行"
          description="检测到本机 g++ / javac 时，C++ / Java 模板及自定义代码会被插桩编译并逐步回放；未检测到时自动回退到等价的 Python 模拟演示，功能仍可用。" />
      </el-card>
    </div>
  </div>
</template>
