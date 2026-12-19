<script setup>
import { computed } from 'vue'

const props = defineProps({
  state: { type: Object, default: () => ({ kind: 'empty' }) },
  // 相对上一步发生变化的数组下标（调试可视化：绿色高亮刚修改的元素）
  changed: { type: Array, default: () => [] },
})

const st = computed(() => props.state || { kind: 'empty' })
const changedSet = computed(() => new Set(props.changed || []))
const isChanged = (i) => changedSet.value.has(i)
const kind = computed(() => st.value.kind || 'empty')
const callStack = computed(() => (Array.isArray(st.value.call_stack) && st.value.call_stack.length ? st.value.call_stack : null))
const viewBottom = computed(() => (callStack.value ? 330 : 420))
const floatLines = computed(() => st.value.float_lines || [])

/* ---------- 箭头 marker 定义 ---------- */
const markerColors = computed(() => {
  const set = new Set(['4d5e80'])
  const add = (p) => {
    const c = Array.isArray(p) ? p[2] : p && p.color
    if (c) set.add(String(c).replace('#', ''))
  }
  ;(st.value.pointers || []).forEach(add)
  return Array.from(set)
})

/* ---------- 数组 ---------- */
function layoutArray(arr, pointers, yTop, highlight) {
  const n = arr.length
  if (!n) return { empty: true, boxes: [], arrows: [] }
  const hl = new Set(highlight || [])
  const margin = 36
  const gap = 6
  const boxW = Math.max(18, Math.min(88, (820 - 2 * margin - (n - 1) * gap) / n))
  const boxH = 48
  const totalW = n * boxW + (n - 1) * gap
  const x0 = (820 - totalW) / 2
  const boxes = arr.map((val, i) => ({
    i,
    x: x0 + i * (boxW + gap),
    y: yTop,
    w: boxW,
    h: boxH,
    val,
    hl: hl.has(i),
  }))
  const byIndex = {}
  for (const p of pointers || []) {
    const [name, idx, color] = p
    if (idx < 0 || idx >= n) continue
    ;(byIndex[idx] = byIndex[idx] || []).push({ name, color })
  }
  const arrowBase = yTop + boxH + 30
  const arrows = []
  for (const idx of Object.keys(byIndex)) {
    const cx = x0 + Number(idx) * (boxW + gap) + boxW / 2
    const list = byIndex[idx]
    list.forEach((p, k) => {
      const startX = cx + (k - (list.length - 1) / 2) * 26
      arrows.push({
        x1: startX,
        y1: arrowBase,
        x2: cx,
        y2: arrowBase + 14,
        color: p.color,
        label: p.name,
        textX: startX,
        textY: arrowBase + 30,
      })
    })
  }
  return { empty: false, boxes, arrows, boxW, gap, boxH, yTop }
}

const arrYTop = computed(() => (kind.value === 'array_stack' ? 20 : 40))
const arrayView = computed(() => {
  if (kind.value !== 'array' && kind.value !== 'array_stack') return null
  return layoutArray(st.value.arr || [], st.value.pointers || [], arrYTop.value, st.value.highlight || [])
})

/* ---------- 栈 ---------- */
function layoutStack(stack, bottomY, topY) {
  const n = stack.length
  const emptyMsgY = (topY + bottomY) / 2
  if (!n) {
    return { empty: true, title: '栈（栈顶在上，0 个元素）', titleY: topY, emptyMsgY, boxes: [] }
  }
  const boxW = 150
  const gap = 6
  const boxH = Math.max(20, Math.min(40, (bottomY - topY - 40) / n - gap))
  const totalH = n * boxH + (n - 1) * gap
  const x0 = 410 - boxW / 2
  const yStart = bottomY - totalH
  const boxes = []
  for (let i = 0; i < n; i++) {
    const idx = n - 1 - i
    const y = yStart + i * (boxH + gap)
    boxes.push({ idx, y, x: x0, w: boxW, h: boxH, val: stack[idx], isTop: idx === n - 1 })
  }
  return { empty: false, title: '栈（栈顶在上，' + n + ' 个元素）', titleY: topY, emptyMsgY, boxes }
}

const stackView = computed(() => {
  if (kind.value === 'stack') return layoutStack(st.value.stack || [], viewBottom.value - 30, 30)
  if (kind.value === 'array_stack') return layoutStack(st.value.stack || [], viewBottom.value - 30, 220)
  return null
})

/* ---------- 链表 ---------- */
const chainRows = computed(() => {
  if (kind.value !== 'linked_list' && kind.value !== 'linked_list_two') return null
  const chains = st.value.chains || []
  const rows = kind.value === 'linked_list_two' ? 2 : 1
  return chains.map((chain, ci) => {
    const yTop = rows === 1 ? 60 : (ci === 0 ? 40 : 230)
    const values = chain.values || []
    const boxW = 56
    const boxH = 42
    const gap = 46
    const totalW = values.length * boxW + (values.length - 1) * gap
    const x0 = Math.max(20, (820 - totalW) / 2)
    const y = yTop + 8
    const nodes = values.map((val, i) => ({
      i,
      x: x0 + i * (boxW + gap),
      y,
      w: boxW,
      h: boxH,
      cy: y + boxH / 2,
      val,
    }))
    return { name: chain.name, yTop, values, nodes, boxW, boxH, gap, empty: !values.length }
  })
})

const chainArrows = computed(() => {
  if (kind.value !== 'linked_list' && kind.value !== 'linked_list_two') return []
  const chains = st.value.chains || []
  const rows = kind.value === 'linked_list_two' ? 2 : 1
  const arrows = []
  ;(st.value.pointers || []).forEach((p, k) => {
    const ci = chains.findIndex((c) => c.name === p.chain)
    if (ci < 0) return
    const chain = chains[ci]
    const values = chain.values || []
    if (!values.length) return
    const yTop = rows === 1 ? 60 : (ci === 0 ? 40 : 230)
    const boxW = 56
    const gap = 46
    const totalW = values.length * boxW + (values.length - 1) * gap
    const x0 = Math.max(20, (820 - totalW) / 2)
    const cx = x0 + p.index * (boxW + gap) + boxW / 2
    const arrowY = yTop - 10
    const startY = arrowY - (k % 3) * 18
    arrows.push({
      x1: cx,
      y1: startY,
      x2: cx,
      y2: arrowY,
      color: p.color,
      name: p.name,
      hideLabel: p.name === chain.name && p.index === 0,
      textX: cx,
      textY: startY - 6,
    })
  })
  return arrows
})

/* ---------- 二叉树 ---------- */
const treeView = computed(() => {
  if (kind.value !== 'binary_tree') return null
  const nodes = st.value.nodes || []
  const edges = st.value.edges || []
  if (!nodes.length) return { empty: true, nodes: [], edges: [], r: 18 }
  const hl = new Set(st.value.highlight || [])
  const maxX = Math.max(...nodes.map((n) => n.x))
  const maxY = Math.max(...nodes.map((n) => n.y))
  const top = 26
  const bottom = viewBottom.value - 26
  const left = 34
  const right = 786
  const colW = (right - left) / Math.max(1, maxX + 1)
  const rowH = Math.min(76, (bottom - top) / Math.max(1, maxY + 1))
  const pos = {}
  nodes.forEach((n) => {
    pos[n.id] = { x: left + (n.x + 0.5) * colW, y: top + n.y * rowH + 16 }
  })
  const r = 18
  const drawNodes = nodes.map((n) => ({
    id: n.id,
    val: n.val,
    x: pos[n.id].x,
    y: pos[n.id].y,
    hot: hl.has(n.val),
  }))
  const drawEdges = edges
    .map((e) => ({ from: pos[e.from], to: pos[e.to] }))
    .filter((e) => e.from && e.to)
  return { empty: false, nodes: drawNodes, edges: drawEdges, r }
})

/* ---------- 递归调用栈 ---------- */
function formatArg(v) {
  if (v && typeof v === 'object') {
    if (v.__kind__ === 'binary_tree') return '<树>'
    if (v.__kind__ === 'linked_list') {
      const vals = v.values || []
      return vals.length ? vals.join('->') : 'None'
    }
  }
  return JSON.stringify(v)
}

const callStackView = computed(() => {
  const cs = callStack.value
  if (!cs) return null
  const yTop = viewBottom.value
  const display = cs.slice(-12)
  const frameH = 44
  const frameY = yTop + 14
  const frameW = Math.min(120, Math.max(56, 780 / display.length))
  const gap = 6
  const totalW = display.length * frameW + (display.length - 1) * gap
  const x0 = Math.max(20, (820 - totalW) / 2)
  const frames = display.map((frame, i) => {
    const args = frame.args || {}
    const argStr = Object.keys(args)
      .map((k) => k + '=' + formatArg(args[k]))
      .join(', ')
    const text = argStr.length > 14 ? argStr.substring(0, 13) + '…' : argStr
    const rawName = frame.func || 'solve'
    const func = rawName === '<module>' ? '模块' : (rawName.length > 12 ? rawName.substring(0, 11) + '…' : rawName)
    return {
      i,
      x: x0 + i * (frameW + gap),
      y: frameY,
      w: frameW,
      h: frameH,
      isTop: i === display.length - 1,
      text: text || '()',
      func,
    }
  })
  return { title: '调用栈（深度 ' + cs.length + '，栈顶在右）', titleX: 20, titleY: yTop + 6, frames }
})
</script>

<template>
  <div class="state-canvas">
    <div v-if="floatLines.length" class="float-lines">{{ floatLines.join('    ') }}</div>
    <svg class="canvas-svg" viewBox="0 0 820 420" preserveAspectRatio="xMidYMid meet">
      <defs>
        <marker v-for="c in markerColors" :key="c" :id="'arrow-' + c" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
          <path d="M0,0 L0,6 L7,3 z" :fill="'#' + c" />
        </marker>
      </defs>

      <!-- 空状态 -->
      <text v-if="kind === 'empty'" x="410" y="210" text-anchor="middle" class="empty-text">
        当前没有可绘制的数组 / 链表 / 二叉树 / 栈
      </text>

      <!-- 数组 -->
      <g v-if="arrayView">
        <template v-if="arrayView.empty">
          <text x="410" :y="arrYTop + 40" text-anchor="middle" class="empty-text">数组为空</text>
        </template>
        <template v-else>
          <g v-for="b in arrayView.boxes" :key="'box' + b.i">
            <rect :x="b.x" :y="b.y" :width="b.w" :height="b.h" rx="8"
              :fill="b.hl ? '#3a2f10' : (isChanged(b.i) ? '#0f2a24' : '#0f1729')"
              :stroke="b.hl ? '#e0a800' : (isChanged(b.i) ? '#34d399' : '#2c3d61')" stroke-width="2" />
            <circle v-if="isChanged(b.i)" :cx="b.x + b.w - 6" :cy="b.y + 6" r="3.5" fill="#34d399" />
            <text :x="b.x + b.w / 2" :y="b.y + b.h / 2 + 5" text-anchor="middle"
              class="val-text" :font-size="b.w < 34 ? 12 : 15">{{ b.val }}</text>
            <text :x="b.x + b.w / 2" :y="b.y + b.h + 16" text-anchor="middle" class="idx-text">{{ b.i }}</text>
          </g>
          <g v-for="(a, ai) in arrayView.arrows" :key="'arr' + ai">
            <line :x1="a.x1" :y1="a.y1" :x2="a.x2" :y2="a.y2" :stroke="a.color" stroke-width="2"
              :marker-end="'url(#arrow-' + a.color.replace('#', '') + ')'" />
            <text :x="a.textX" :y="a.textY" text-anchor="middle" :fill="a.color" class="ptr-text">{{ a.label }}</text>
          </g>
        </template>
      </g>

      <!-- 链表 -->
      <g v-if="chainRows">
        <template v-for="(row, ri) in chainRows" :key="'row' + ri">
          <text x="410" :y="row.yTop - 12" text-anchor="middle" class="chain-name">{{ row.name }}</text>
          <template v-if="row.empty">
            <text x="410" :y="row.yTop + 22" text-anchor="middle" class="chain-empty">{{ row.name }} = None</text>
          </template>
          <template v-else>
            <g v-for="node in row.nodes" :key="'node' + node.i">
              <rect :x="node.x" :y="node.y" :width="node.w" :height="node.h" rx="8"
                fill="#0f1729" stroke="#2c3d61" stroke-width="2" />
              <text :x="node.x + node.w / 2" :y="node.y + node.h / 2 + 5" text-anchor="middle"
                class="val-text" font-size="13">{{ node.val }}</text>
              <line v-if="node.i < row.nodes.length - 1"
                :x1="node.x + node.w + 4" :y1="node.cy"
                :x2="node.x + node.w + row.gap - 4" :y2="node.cy"
                stroke="#4d5e80" stroke-width="2" marker-end="url(#arrow-4d5e80)" />
            </g>
          </template>
        </template>
        <g v-for="(a, ai) in chainArrows" :key="'ca' + ai">
          <line :x1="a.x1" :y1="a.y1" :x2="a.x2" :y2="a.y2" :stroke="a.color" stroke-width="2"
            :marker-end="'url(#arrow-' + a.color.replace('#', '') + ')'" />
          <text v-if="!a.hideLabel" :x="a.textX" :y="a.textY" text-anchor="middle" :fill="a.color" class="ptr-text">{{ a.name }}</text>
        </g>
      </g>

      <!-- 栈 -->
      <g v-if="stackView">
        <text x="410" :y="stackView.titleY" text-anchor="middle" class="stack-title">{{ stackView.title }}</text>
        <template v-if="stackView.empty">
          <text x="410" :y="stackView.emptyMsgY" text-anchor="middle" class="empty-text">栈为空</text>
        </template>
        <template v-else>
          <g v-for="b in stackView.boxes" :key="'stk' + b.idx">
            <rect :x="b.x" :y="b.y" :width="b.w" :height="b.h" rx="6"
              :fill="b.isTop ? '#10263f' : '#0f1729'"
              :stroke="b.isTop ? '#1565c0' : '#2c3d61'" stroke-width="2" />
            <text :x="b.x + b.w / 2" :y="b.y + b.h / 2 + 5" text-anchor="middle"
              class="val-text" font-size="13">{{ b.val }} [{{ b.idx }}]</text>
            <text v-if="b.isTop" :x="b.x + b.w + 14" :y="b.y + b.h / 2 + 5"
              text-anchor="start" fill="#60a5fa" font-size="12" font-weight="bold">栈顶</text>
          </g>
        </template>
      </g>

      <!-- 二叉树 -->
      <g v-if="treeView">
        <text v-if="treeView.empty" x="410" y="210" text-anchor="middle" class="empty-text">空树</text>
        <template v-else>
          <line v-for="(e, ei) in treeView.edges" :key="'te' + ei"
            :x1="e.from.x" :y1="e.from.y + treeView.r"
            :x2="e.to.x" :y2="e.to.y - treeView.r"
            stroke="#3d4f72" stroke-width="2" />
          <g v-for="n in treeView.nodes" :key="'tn' + n.id">
            <circle :cx="n.x" :cy="n.y" :r="treeView.r"
              :fill="n.hot ? '#ffd166' : '#1b2740'"
              :stroke="n.hot ? '#ffb703' : '#19d3c5'" stroke-width="2" />
            <text :x="n.x" :y="n.y + 5" text-anchor="middle"
              :fill="n.hot ? '#1b1f2a' : '#e8eefc'" font-size="13" font-weight="bold">{{ n.val }}</text>
          </g>
        </template>
      </g>

      <!-- 递归调用栈 -->
      <g v-if="callStackView">
        <text :x="callStackView.titleX" :y="callStackView.titleY" text-anchor="start"
          fill="#7c8db0" font-size="12" font-weight="bold">{{ callStackView.title }}</text>
        <g v-for="f in callStackView.frames" :key="'cs' + f.i">
          <rect :x="f.x" :y="f.y" :width="f.w" :height="f.h" rx="6"
            :fill="f.isTop ? '#1a3a5c' : '#0f1729'"
            :stroke="f.isTop ? '#4fc3f7' : '#2c3d61'" stroke-width="2" />
          <text :x="f.x + f.w / 2" :y="f.y + 18" text-anchor="middle"
            :fill="f.isTop ? '#4fc3f7' : '#7c8db0'" font-size="10" font-weight="bold" class="mono-text">{{ f.func }}</text>
          <text :x="f.x + f.w / 2" :y="f.y + 34" text-anchor="middle"
            fill="#dbe4f3" font-size="11" class="mono-text">{{ f.text }}</text>
          <text v-if="f.isTop" :x="f.x + f.w / 2" :y="f.y - 4" text-anchor="middle"
            fill="#4fc3f7" font-size="10" font-weight="bold">▲ 当前</text>
        </g>
      </g>
    </svg>
  </div>
</template>
