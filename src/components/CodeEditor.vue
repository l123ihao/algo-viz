<script setup>
import { computed, ref, watch } from 'vue'
import { highlightLine } from '../utils/highlight'

const props = defineProps({
  modelValue: { type: String, default: '' },
  language: { type: String, default: 'python' },
  currentLine: { type: Number, default: 0 },
  readonly: { type: Boolean, default: false },
  breakpoints: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue', 'toggle-breakpoint'])

const taRef = ref(null)
const preRef = ref(null)
const gutterRef = ref(null)

const LINE_H = 20

const lines = computed(() => (props.modelValue || '').split('\n'))
const lineCount = computed(() => Math.max(lines.value.length, 1))
const highlighted = computed(() => lines.value.map((l) => highlightLine(l, props.language)))
const bpSet = computed(() => new Set(props.breakpoints || []))

function hasBp(n) {
  return bpSet.value.has(n)
}

function onGutterClick(n) {
  emit('toggle-breakpoint', n)
}

function onInput(e) {
  emit('update:modelValue', e.target.value)
}

function onScroll() {
  const ta = taRef.value
  if (!ta) return
  if (preRef.value) {
    preRef.value.scrollTop = ta.scrollTop
    preRef.value.scrollLeft = ta.scrollLeft
  }
  if (gutterRef.value) gutterRef.value.scrollTop = ta.scrollTop
}

// 当前执行行滚动到可视区域中间
watch(() => props.currentLine, (ln) => {
  const ta = taRef.value
  if (!ta || !ln) return
  const viewH = ta.clientHeight
  const y = (ln - 1) * LINE_H + 10
  if (y < ta.scrollTop + 12 || y > ta.scrollTop + viewH - 36) {
    ta.scrollTop = Math.max(0, y - viewH / 2)
    onScroll()
  }
}, { flush: 'post' })

defineExpose({ focus: () => taRef.value && taRef.value.focus() })
</script>

<template>
  <div class="code-editor">
    <div ref="gutterRef" class="gutter">
      <div
        v-for="n in lineCount"
        :key="n"
        class="ln"
        :class="{ active: n === currentLine, 'has-bp': hasBp(n) }"
        title="点击设置 / 取消断点"
        @click="onGutterClick(n)"
      >
        <span class="bp" :class="{ on: hasBp(n) }"></span>{{ n }}
      </div>
    </div>
    <div class="editor-area">
      <pre ref="preRef" class="highlight" aria-hidden="true"><div v-for="(html, i) in highlighted" :key="i" class="code-line" :class="{ current: i + 1 === currentLine, 'bp-line': hasBp(i + 1) }" v-html="html || '&nbsp;'"></div></pre>
      <textarea
        ref="taRef"
        class="code-input"
        :value="modelValue"
        :readonly="readonly"
        spellcheck="false"
        wrap="off"
        autocomplete="off"
        autocapitalize="off"
        autocorrect="off"
        @input="onInput"
        @scroll="onScroll"
      ></textarea>
    </div>
  </div>
</template>
