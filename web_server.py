# -*- coding: utf-8 -*-
"""
算法可视化 Web 版后端。

零第三方依赖：本地 HTTP 服务（ThreadingHTTPServer）+ JSON API。
浏览器访问 http://127.0.0.1:8765 即可使用；前端通过轮询 /api/events
获取执行事件（逐步回放），/api/step 放行 Python 单步执行。
"""

import json
import os
import queue
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import algo_viz

PORT = 8765
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web_ui')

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
        if item['type'] == 'line':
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
            item['render'] = algo_viz.build_render_state(vars_, highlight)
            item['variables'] = _variables(vars_)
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


def _start_run(body):
    global _next_run_id
    template_name = body.get('template')
    code = body.get('code') or ''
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


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):      # 安静模式
        pass

    # ---------------- 工具 ----------------

    def _send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, rel_path):
        path = os.path.normpath(os.path.join(WEB_DIR, rel_path))
        if not path.startswith(WEB_DIR) or not os.path.isfile(path):
            self.send_error(404)
            return
        ext = os.path.splitext(path)[1].lower()
        ctype = {'html': 'text/html; charset=utf-8',
                 'css': 'text/css; charset=utf-8',
                 'js': 'application/javascript; charset=utf-8',
                 'svg': 'image/svg+xml'}.get(ext.lstrip('.'), 'application/octet-stream')
        with open(path, 'rb') as f:
            data = f.read()
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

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
        if path in ('/', '/index.html'):
            self._send_file('index.html')
        elif path in ('/style.css', '/app.js'):
            self._send_file(path.lstrip('/'))
        elif path == '/api/templates':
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
        elif path == '/api/stop':
            session = _sessions.get(body.get('run_id'))
            if session:
                session.stepper.stop_flag.set()
                if hasattr(session.stepper, 'resume'):
                    session.stepper.resume.set()
            self._send_json({'ok': True})
        else:
            self.send_error(404)


def main():
    server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    url = 'http://127.0.0.1:%d' % PORT
    print('算法可视化 Web 版已启动：%s' % url)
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
