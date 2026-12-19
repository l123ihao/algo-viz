// Electron 冒烟测试：构建前端 -> 启动 Electron -> 等待界面就绪 -> 截图并退出。
// 用法：npm run smoke（要求 PATH 中有可用的 Python 3）
import { spawnSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const require = createRequire(import.meta.url)
const electronPath = require('electron')
const shot = path.join(root, 'smoke-shot.png')

if (!process.argv.includes('--no-build')) {
  const viteBin = path.join(root, 'node_modules', 'vite', 'bin', 'vite.js')
  const built = spawnSync(process.execPath, [viteBin, 'build'], { cwd: root, stdio: 'inherit' })
  if (built.status !== 0) process.exit(built.status || 1)
}

const env = { ...process.env, ALGO_VIZ_SMOKE: shot, ALGO_VIZ_SMOKE_ALL: '1' }
delete env.ELECTRON_RUN_AS_NODE
if (process.argv.includes('--deep')) env.ALGO_VIZ_SMOKE_DEEP = '1'
const res = spawnSync(electronPath, ['.'], {
  cwd: root,
  stdio: 'inherit',
  timeout: 120000,
  env,
})
process.exit(res.status === null ? 1 : res.status)
