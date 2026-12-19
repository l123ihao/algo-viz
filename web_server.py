# -*- coding: utf-8 -*-
"""
算法可视化 Web / Electron 后端引擎。

零第三方依赖：本地 HTTP 服务（ThreadingHTTPServer）+ JSON API。
  * Electron 主进程以 `--port <端口> --no-browser` 方式拉起本服务；
  * 浏览器模式：`python web_server.py`（默认 8765，静态托管前端构建产物 dist/）。
前端通过轮询 /api/events 获取执行事件（逐步回放），/api/step 放行 Python 单步执行。
"""

import argparse
import json
import os
import platform
import queue
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import algo_viz

APP_VERSION = '2.0.0'
PORT = 8765
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(ROOT_DIR, 'dist')   # Vue 3 前端构建产物（vite build）

MIME_TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.mjs': 'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.ico': 'image/x-icon',
    '.woff': 'font/woff',
    '.woff2': 'font/woff2',
    '.ttf': 'font/ttf',
    '.map': 'application/json',
}

_sessions = {}
_sessions_lock = threading.Lock()
_next_run_id = 0


class RunSession:
    def __init__(self, run_id, mode, stepper, thread, line_map=None):
        self.run_id = run_id
        self.mode = mode          # 'python'（真执行/模拟回放，需 step 放行）| 'native'
        self.stepper = stepper
        self.thread = thread
        self.line_map = line_map
        self.events = []
        self.lock = threading.Lock()
        self.finished = False


def _collect_events(session):
    """从 stepper 队列收集事件，预计算渲染数据，供前端轮询。"""
    while True:
        try:
            item = session.stepper.q.get(timeout=0.2)
        except queue.Empty:
            continue
        item = dict(item)
        vars_ = item.get('vars') or {}
        if item['type'] in ('line', 'call', 'return'):
            # call / return 同样输出当前作用域变量快照 + 调用栈，供前端可视化函数调用过程
            item['render'] = algo_viz.build_render_state(vars_, set())
            item['variables'] = _variables(vars_)
            if 'call_stack' in item:
                item['render']['call_stack'] = item['call_stack']
        elif item['type'] == 'done':
            highlight = set()
            result = item.get('result')
            if isinstance(result, int) and not isinstance(result, bool):
                _, arr = algo_viz.get_array(vars_)
                if arr is not None and 0 <= result < len(arr):
                    highlight = {result}
            item['render'] = algo_viz.build_render_state(vars_, highlight,
                                                         result=result)
            item['variables'] = _variables(vars_)
            item['result_text'] = algo_viz.fmt_value(result)
        with session.lock:
            item['seq'] = len(session.events)
            session.events.append(item)
            if item['type'] in ('done', 'error', 'stopped'):
                session.finished = True
        if item['type'] in ('done', 'error', 'stopped'):
            break


def _variables(vars_):
    return [{'name': n, 'value': algo_viz.fmt_value(vars_[n])}
            for n in algo_viz.sorted_var_names(vars_)]


def _parse_breakpoints(raw):
    bps = set()
    if isinstance(raw, str):
        raw = raw.replace(',', ' ').split()
    for x in raw or []:
        try:
            bps.add(int(x))
        except (TypeError, ValueError):
            pass
    return bps


def _map_breakpoints(bps, line_map):
    """把显示行号的断点映射回 python_ref 的原始行号（回退模拟模式用）。"""
    if not line_map:
        return set(bps)
    return {raw for raw, disp in line_map.items() if disp in bps}


def _start_run(body):
    global _next_run_id
    template_name = body.get('template')
    code = body.get('code') or ''
    breakpoints = _parse_breakpoints(body.get('breakpoints'))
    nums = body.get('nums') or []
    if isinstance(nums, str):
        nums = algo_viz.parse_nums(nums) or []
    nums2 = body.get('nums2') or None
    if isinstance(nums2, str):
        nums2 = algo_viz.parse_nums(nums2) if nums2.strip() else None
    target = body.get('target')
    if isinstance(target, str):
        target = target.strip()
        if target == '':
            target = None
        else:
            try:
                target = int(target)
            except ValueError:
                pass  # 非数字字符串保留，让代码自己报清晰错误

    meta = algo_viz.TEMPLATES.get(template_name)
    lang = meta.get('lang', 'python') if meta else 'python'

    if lang == 'python':
        setup = meta.get('setup') if meta else None
        entry = meta.get('entry') if meta else None
        stepper = algo_viz.AlgorithmStepper()
        if breakpoints:
            stepper.breakpoints = breakpoints
            stepper.continue_until_breakpoint = True
        thread = threading.Thread(
            target=stepper.run,
            args=(code, nums, target, setup, entry, nums2), daemon=True)
        mode = 'python'
        line_map = None
    else:
        compiler = algo_viz._find_compiler(lang)
        if compiler:
            template_code = meta['code'].strip() if meta else ''
            stepper = algo_viz.NativeStepper()
            if code.strip() != template_code:
                thread = threading.Thread(
                    target=stepper.run,
                    args=(lang, nums, target, nums2),
                    kwargs={'custom_code': code}, daemon=True)
            else:
                thread = threading.Thread(
                    target=stepper.run,
                    args=(lang, nums, target, nums2),
                    kwargs={'template_name': template_name}, daemon=True)
            mode = 'native'
            line_map = None
        else:
            # 未装编译器：回退模拟模式（python_ref 行号 -> 显示行号）
            stepper = algo_viz.AlgorithmStepper()
            mapped = _map_breakpoints(breakpoints, meta.get('line_map'))
            if mapped:
                stepper.breakpoints = mapped
                stepper.continue_until_breakpoint = True
            thread = threading.Thread(
                target=stepper.run,
                args=(meta['python_ref'], nums, target,
                      meta.get('setup'), meta.get('entry'), nums2),
                daemon=True)
            mode = 'python'
            line_map = meta.get('line_map')

    _next_run_id += 1
    session = RunSession(_next_run_id, mode, stepper, thread, line_map)
    with _sessions_lock:
        _sessions[session.run_id] = session
    thread.start()
    collector = threading.Thread(target=_collect_events,
                                 args=(session,), daemon=True)
    collector.start()
    return session


def _status_payload():
    return {
        'ok': True,
        'version': APP_VERSION,
        'python': platform.python_version(),
        'executable': sys.executable,
        'platform': platform.system(),
        'templates': len(algo_viz.TEMPLATES),
        'compilers': {
            'cpp': bool(algo_viz._find_compiler('cpp')),
            'java': bool(algo_viz._find_compiler('java')),
        },
        'tkinter': algo_viz.tk is not None,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):      # 安静模式
        pass

    # ---------------- 工具 ----------------

    def end_headers(self):
        # Electron（file:// / localhost）与 Vite 开发服务器（http://localhost:5173）跨源访问
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def _send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, rel_path):
        path = os.path.normpath(os.path.join(WEB_DIR, rel_path))
        try:
            inside = os.path.commonpath([path, WEB_DIR]) == WEB_DIR
        except ValueError:
            inside = False
        if not inside or not os.path.isfile(path):
            self.send_error(404)
            return
        ext = os.path.splitext(path)[1].lower()
        ctype = MIME_TYPES.get(ext, 'application/octet-stream')
        with open(path, 'rb') as f:
            data = f.read()
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_static(self, rel_path):
        path = os.path.normpath(os.path.join(WEB_DIR, rel_path))
        try:
            inside = os.path.commonpath([path, WEB_DIR]) == WEB_DIR
        except ValueError:
            inside = False
        if inside and os.path.isfile(path):
            self._send_file(rel_path)
            return True
        return False

    def _send_build_hint(self):
        body = (
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<body style="font-family:sans-serif;padding:40px;line-height:1.8">'
            '<h2>前端尚未构建</h2>'
            '<p>请在项目根目录执行 <code>npm install</code> 后运行 <code>npm run build</code>；'
            '或直接使用 Electron：<code>npm run dev</code> / <code>npm start</code>。</p>'
            '</body></html>'
        ).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode('utf-8'))
        except Exception:
            return {}

    # ---------------- 路由 ----------------

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/'):
            if path == '/api/templates':
                out = []
                for name, meta in algo_viz.TEMPLATES.items():
                    out.append({
                        'name': name,
                        'lang': meta.get('lang', 'python'),
                        'code': meta['code'].strip() + '\n',
                        'nums': meta.get('nums', ''),
                        'target': meta.get('target', ''),
                        'nums2': meta.get('nums2', ''),
                    })
                self._send_json(out)
            elif path == '/api/status':
                self._send_json(_status_payload())
            elif path == '/api/events':
                qs = parse_qs(parsed.query)
                try:
                    run_id = int(qs.get('run_id', ['0'])[0])
                    after = int(qs.get('after', ['-1'])[0])
                except ValueError:
                    self._send_json({'events': [], 'finished': True})
                    return
                session = _sessions.get(run_id)
                if session is None:
                    self._send_json({'events': [], 'finished': True})
                    return
                with session.lock:
                    events = [e for e in session.events if e['seq'] > after]
                    finished = session.finished
                    next_after = session.events[-1]['seq'] if session.events else after
                self._send_json({'events': events, 'finished': finished,
                                 'next_after': next_after})
            else:
                self.send_error(404)
            return

        # 静态资源（Vue 构建产物 dist/）
        rel = path.lstrip('/') or 'index.html'
        if self._send_static(rel):
            return
        base = os.path.basename(rel)
        if '.' not in base:                      # SPA 路由回退到 index.html
            if self._send_static('index.html'):
                return
        if rel == 'index.html' or '.' not in base:
            self._send_build_hint()
            return
        self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_body()
        if path == '/api/run':
            try:
                session = _start_run(body)
            except Exception as e:
                self._send_json({'error': '启动失败：%s' % e}, 400)
                return
            self._send_json({'run_id': session.run_id,
                             'mode': session.mode,
                             'line_map': session.line_map})
        elif path == '/api/step':
            session = _sessions.get(body.get('run_id'))
            if session and hasattr(session.stepper, 'resume'):
                session.stepper.resume.set()
            self._send_json({'ok': True})
        elif path == '/api/continue':
            session = _sessions.get(body.get('run_id'))
            if session and hasattr(session.stepper, 'resume'):
                session.stepper.breakpoints = _parse_breakpoints(
                    body.get('breakpoints'))
                session.stepper.continue_until_breakpoint = True
                session.stepper.resume.set()
            self._send_json({'ok': True})
        elif path == '/api/stop':
            session = _sessions.get(body.get('run_id'))
            if session:
                session.stepper.stop_flag.set()
                if hasattr(session.stepper, 'resume'):
                    session.stepper.resume.set()
            self._send_json({'ok': True})
        else:
            self.send_error(404)


def main(argv=None):
    parser = argparse.ArgumentParser(description='算法可视化后端服务（Web / Electron 引擎）')
    parser.add_argument('--port', type=int,
                        default=int(os.environ.get('ALGO_VIZ_PORT', PORT)))
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--no-browser', action='store_true',
                        help='启动后不自动打开浏览器（Electron 使用）')
    args = parser.parse_args(argv)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    url = 'http://%s:%d' % (args.host, args.port)
    print('算法可视化后端已启动：%s' % url, flush=True)
    if not args.no_browser:
        print('按 Ctrl+C 退出')
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
