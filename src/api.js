// 后端 API 访问层：Electron 下由 preload 提供引擎地址；纯浏览器开发走 Vite 代理（同源 /api）。

let baseUrl = ''
let backendInfo = null

export async function initBackend() {
  if (typeof window !== 'undefined' && window.algoViz && window.algoViz.getBackendInfo) {
    try {
      const info = await window.algoViz.getBackendInfo()
      backendInfo = info || null
      baseUrl = info && info.url ? info.url : ''
    } catch (e) {
      backendInfo = { error: String(e) }
      baseUrl = ''
    }
  } else {
    baseUrl = import.meta.env.VITE_API_BASE || ''
  }
  return backendInfo
}

export function getBaseUrl() {
  return baseUrl
}

export function getBackendInfo() {
  return backendInfo
}

export function hasElectronBridge() {
  return typeof window !== 'undefined' && !!(window.algoViz && window.algoViz.getBackendInfo)
}

export async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
  const res = await fetch(baseUrl + path, opts)
  if (!res.ok) {
    let detail = ''
    try {
      const data = await res.json()
      detail = data && data.error ? data.error : ''
    } catch (e) { /* 非 JSON 响应 */ }
    throw new Error(detail || ('HTTP ' + res.status))
  }
  return res.json()
}
