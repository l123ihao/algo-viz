<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import {
  VideoPlay, VideoPause, ArrowLeft, ArrowRight, DArrowRight, CircleClose,
} from '@element-plus/icons-vue'
import {
  state, runCode, stepOnce, stepBack, togglePlay, stopRun, continueRun,
  jumpToStep, clearBreakpoints, randNums, randTarget, toggleBreakpoint,
} from '../store/workspace'
import StateCanvas from '../components/StateCanvas.vue'
import CodeEditor from '../components/CodeEditor.vue'

const logRef = ref(null)

const speedLabel = computed(() => (Number(state.speed) / 1000).toFixed(2) + 's')
const langLabel = computed(() => ({ python: 'Python', cpp: 'C++', java: 'Java' }[state.lang] || state.lang))
const timelineMax = computed(() => Math.max(0, state.totalSteps - 1))
const timelineDisabled = computed(() => state.totalSteps <= 1 || state.continuing)

// 滑块需要本地可写值：点击/拖动时先由 v-model 更新，change 时再跳到对应步骤
const timelineVal = ref(0)
watch(() => state.cursor, (c) => {
  timelineVal.value = Math.max(0, c)
}, { immediate: true })

const changeMap = computed(() => {
  const m = {}
  for (const c of state.varChanges) m[c.name] = c.kind
  return m
})

function varChangeClass(name) {
  const k = changeMap.value[name]
  return k ? 'chg-' + k : ''
}

function varDelta(name) {
  const k = changeMap.value[name]
  if (k === 'up') return '↑'
  if (k === 'down') return '↓'
  if (k === 'new') return '＋'
  if (k === 'changed') return '●'
  return ''
}

function onJump(val) {
  jumpToStep(Number(val))
}

watch(() => state.logs.length, async () => {
  await nextTick()
  if (logRef.value) logRef.value.scrollTop = logRef.value.scrollHeight
})
</script>

<template>
  <div class="workspace">
    <!-- 顶部工具栏 -->
    <div class="panel ws-toolbar">
      <el-button type="primary" :icon="VideoPlay" :disabled="!state.backendOk || state.running" @click="runCode">运行</el-button>
      <el-button :icon="ArrowLeft" :disabled="!state.canBack" @click="stepBack">上一步</el-button>
      <el-button :icon="ArrowRight" :disabled="!state.canStep" @click="stepOnce">下一步</el-button>
      <el-button :icon="DArrowRight" :disabled="!state.canContinue" title="继续运行到下一个断点（无断点则执行到结束）" @click="continueRun">继续</el-button>
      <el-button :icon="state.playing ? VideoPause : VideoPlay" :disabled="!state.canPlay && !state.playing" @click="togglePlay">
        {{ state.playing ? '暂停' : '自动播放' }}
      </el-button>
      <el-button type="danger" plain :icon="CircleClose" :disabled="!state.running && !state.playing" @click="stopRun">停止</el-button>

      <div class="toolbar-spacer"></div>

      <div class="speed-box">
        <span class="speed-label">每步间隔</span>
        <el-slider v-model="state.speed" :min="50" :max="2000" :step="50" size="small" class="speed-slider" />
        <span class="speed-val">{{ speedLabel }}</span>
      </div>
      <el-tag :type="state.statusType" effect="dark" round class="status-tag" :title="state.statusText">{{ state.statusText }}</el-tag>
    </div>

    <!-- 调试时间轴 -->
    <div class="panel ws-timeline">
      <span class="tl-title">时间轴</span>
      <span class="tl-count">{{ state.cursor >= 0 ? state.cursor + 1 : 0 }} / {{ state.totalSteps }}</span>
      <el-slider
        v-model="timelineVal"
        class="tl-slider"
        :min="0"
        :max="timelineMax"
        :disabled="timelineDisabled"
        :show-tooltip="false"
        @change="onJump"
      />
      <span v-if="state.continuing" class="tl-running">继续运行中…</span>
      <template v-else-if="state.breakpoints.length">
        <el-tag size="small" type="danger" effect="plain" round class="bp-tag">断点 {{ state.breakpoints.length }}</el-tag>
        <el-button link size="small" type="danger" @click="clearBreakpoints">清空</el-button>
      </template>
      <span v-else class="tl-hint">点击代码行号可设置断点</span>
    </div>

    <!-- 输入数据 -->
    <div class="panel ws-inputs">
      <div class="input-field">
        <span class="lbl">数组 nums</span>
        <el-input v-model="state.nums" size="small" placeholder="例如 1 3 5 7 9" class="nums-input" clearable />
        <el-button size="small" @click="randNums('nums')">随机</el-button>
      </div>
      <div class="input-field">
        <span class="lbl">target</span>
        <el-input v-model="state.target" size="small" placeholder="可选" class="target-input" clearable />
        <el-button size="small" @click="randTarget">随机</el-button>
      </div>
      <div class="input-field">
        <span class="lbl">第二组 nums2</span>
        <el-input v-model="state.nums2" size="small" placeholder="合并链表用（可选）" class="nums2-input" clearable />
        <el-button size="small" @click="randNums('nums2')">随机</el-button>
      </div>
      <div class="toolbar-spacer"></div>
      <el-tag v-if="state.current" size="small" effect="plain" round class="template-badge">{{ state.current.name }}</el-tag>
    </div>

    <!-- 主体：可视化 + 代码 -->
    <div class="ws-body">
      <section class="panel canvas-panel">
        <div class="panel-head">
          <span class="ptitle">可视化</span>
          <span v-if="state.current" class="pdesc">{{ state.current.name }}</span>
        </div>
        <StateCanvas :state="state.renderState" :changed="state.arrayChanges" />
      </section>

      <section class="panel right-panel">
        <div class="panel-head">
          <span class="ptitle">代码</span>
          <el-tag size="small" effect="plain" round>{{ langLabel }}</el-tag>
          <span v-if="state.running" class="lock-hint">运行中，代码已锁定</span>
        </div>
        <CodeEditor
          v-model="state.code"
          :language="state.lang"
          :current-line="state.currentLine"
          :readonly="state.running"
          :breakpoints="state.breakpoints"
          class="code-editor-wrap"
          @toggle-breakpoint="toggleBreakpoint"
        />

        <div class="panel-head sub-head">
          <span class="ptitle">变量</span>
          <span v-if="state.varChanges.length" class="chg-count">{{ state.varChanges.length }} 项变化</span>
        </div>
        <div class="vars-box">
          <template v-if="state.variables.length">
            <span v-for="v in state.variables" :key="v.name" class="var-chip" :class="varChangeClass(v.name)">
              <b>{{ v.name }}</b> = {{ v.value }}<span v-if="varDelta(v.name)" class="var-delta">{{ varDelta(v.name) }}</span>
            </span>
          </template>
          <span v-else class="placeholder">—</span>
        </div>

        <div class="panel-head sub-head">
          <span class="ptitle">输出</span>
          <el-button link size="small" class="clear-log" @click="state.logs = []">清空</el-button>
        </div>
        <div ref="logRef" class="log-box">
          <div v-for="(l, i) in state.logs" :key="i" :class="l.cls">{{ l.text }}</div>
        </div>
      </section>
    </div>
  </div>
</template>
