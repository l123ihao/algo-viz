<script setup>
import { computed, ref } from 'vue'
import { Search } from '@element-plus/icons-vue'
import { state, selectTemplate } from '../store/workspace'

const filter = ref('all')
const keyword = ref('')

const LANG_LABEL = { python: 'Python', cpp: 'C++', java: 'Java' }
const LANG_TAG = { python: 'primary', cpp: 'warning', java: 'danger' }

const counts = computed(() => {
  const c = { all: state.templates.length, python: 0, cpp: 0, java: 0 }
  for (const t of state.templates) {
    if (c[t.lang] != null) c[t.lang]++
  }
  return c
})

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return state.templates.filter((t) => {
    if (filter.value !== 'all' && t.lang !== filter.value) return false
    if (kw && !t.name.toLowerCase().includes(kw)) return false
    return true
  })
})

function shortName(name) {
  return String(name).replace(/^(Python|C\+\+|Java)\s*-\s*/, '')
}

function useTemplate(t) {
  selectTemplate(t)
  state.activeTab = 'workspace'
}
</script>

<template>
  <div class="view-page templates-view">
    <header class="view-head">
      <div>
        <h2>模板库</h2>
        <p>力扣经典题单模板，点击卡片即可载入「算法演示」并逐步执行</p>
      </div>
      <div class="view-tools">
        <el-input v-model="keyword" placeholder="搜索模板名称" :prefix-icon="Search" clearable size="default" class="tpl-search" />
        <el-radio-group v-model="filter" size="default">
          <el-radio-button value="all">全部 {{ counts.all }}</el-radio-button>
          <el-radio-button value="python">Python {{ counts.python }}</el-radio-button>
          <el-radio-button value="cpp">C++ {{ counts.cpp }}</el-radio-button>
          <el-radio-button value="java">Java {{ counts.java }}</el-radio-button>
        </el-radio-group>
      </div>
    </header>

    <div v-if="!state.backendOk" class="offline-tip">
      <el-alert type="error" :closable="false" show-icon title="引擎未连接，无法加载模板"
        :description="state.backendError || '请确认本机已安装 Python 3 并重启应用'" />
    </div>

    <div v-else class="tpl-grid">
      <el-card
        v-for="t in filtered"
        :key="t.name"
        class="tpl-card"
        :class="{ active: state.current && state.current.name === t.name }"
        shadow="never"
        @click="useTemplate(t)"
      >
        <div class="tpl-top">
          <span class="tpl-name">{{ shortName(t.name) }}</span>
          <el-tag size="small" :type="LANG_TAG[t.lang] || 'info'" effect="dark" round>{{ LANG_LABEL[t.lang] || t.lang }}</el-tag>
        </div>
        <div class="tpl-fullname">{{ t.name }}</div>
        <div class="tpl-meta">
          <span v-if="t.nums">nums: {{ t.nums }}</span>
          <span v-if="t.target">target: {{ t.target }}</span>
          <span v-if="t.nums2">nums2: {{ t.nums2 }}</span>
          <span v-if="!t.nums && !t.target && !t.nums2" class="none">无预设输入（可直接在演示页填写）</span>
        </div>
        <div class="tpl-foot">
          <el-button link type="primary" size="small" @click.stop="useTemplate(t)">载入演示 →</el-button>
        </div>
      </el-card>
      <el-empty v-if="!filtered.length" description="没有匹配的模板" :image-size="90" class="tpl-empty" />
    </div>
  </div>
</template>
