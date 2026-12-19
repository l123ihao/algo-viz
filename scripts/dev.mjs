// 开发启动脚本：先启动 Vite dev server，再以开发模式拉起 Electron。
import { spawn } from 'node:child_process'
import http from 'node:http'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const require = createRequire(import.meta.url)
const electronPath = require('electron')
const DEV_URL = 'http://localhost:5173'

function waitForServer(url, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs
  return new Promise((resolve, reject) => {
    const ping = () => {
      const req = http.get(url, (res) => { res.resume(); resolve() })
      req.on('error', () => {
        if (Date.now() > deadline) reject(new Error('等待 Vite 开发服务器超时：' + url))
        else setTimeout(ping, 250)
      })
      req.on('timeout', () => req.destroy())
    }
    ping()
  })
}

const viteBin = path.join(root, 'node_modules', 'vite', 'bin', 'vite.js')
const vite = spawn(process.execPath, [viteBin, '--port', '5173', '--strictPort'], {
  cwd: root,
  stdio: 'inherit',
})

let electron = null
let closing = false
function shutdown(code = 0) {
  if (closing) return
  closing = true
  if (electron && !electron.killed) electron.kill()
  if (vite && !vite.killed) vite.kill()
  process.exit(code)
}

;(async () => {
  try {
    await waitForServer(DEV_URL)
  } catch (e) {
    console.error(e.message)
    shutdown(1)
    return
  }
  const env = { ...process.env, VITE_DEV_SERVER_URL: DEV_URL }
  delete env.ELECTRON_RUN_AS_NODE
  electron = spawn(electronPath, ['.', ...process.argv.slice(2)], {
    cwd: root,
    stdio: 'inherit',
    env,
  })
  electron.on('exit', (code) => shutdown(code || 0))
  vite.on('exit', (code) => {
    if (!closing) {
      console.error('Vite 异常退出：', code)
      shutdown(1)
    }
  })
})()

process.on('SIGINT', () => shutdown(0))
