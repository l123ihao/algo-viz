const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('algoViz', {
  /** 获取主进程拉起的 Python 后端引擎信息：{ url, error, python } */
  getBackendInfo: () => ipcRenderer.invoke('backend:info'),
  platform: process.platform,
})
