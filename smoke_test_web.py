# -*- coding: utf-8 -*-
"""Web 版 API 冒烟测试。

启动本地 HTTP 服务（端口 8799，避免与正式 8765 冲突），
验证：
  1. Python 二分查找 done.result 为正确索引（非 None）—— 回归问题 1/2
  2. Python 冒泡排序事件流完整
  3. C++ native 二分查找事件流 + result
  4. C++ native 冒泡排序事件流
  5. 每个 line/done 事件都带 render 字段

用法：python smoke_test_web.py
退出码 0 = 全部通过，1 = 有失败。
"""
import json
import sys
import time
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import web_server

PORT = 8799


def start_server():
    server = ThreadingHTTPServer(('127.0.0.1', PORT), web_server.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def api_post(path, body):
    req = urllib.request.Request(
        'http://127.0.0.1:%d%s' % (PORT, path),
        data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode('utf-8'))


def api_get(path):
    with urllib.request.urlopen(
            'http://127.0.0.1:%d%s' % (PORT, path), timeout=15) as r:
        return json.loads(r.read().decode('utf-8'))


def poll_events(run_id, timeout=20):
    """轮询事件；Python 模式每轮先 step 放行一行，native 模式 step 为空操作。"""
    after = -1
    all_events = []
    deadline = time.time() + timeout
    while time.time() < deadline:
        api_post('/api/step', {'run_id': run_id})
        data = api_get('/api/events?run_id=%d&after=%d' % (run_id, after))
        for e in data['events']:
            all_events.append(e)
            after = e['seq']
        if data['finished']:
            break
        time.sleep(0.05)
    return all_events


def run_case(name, template, nums, target, nums2=None,
             expected_result=None, expect_result_not_none=False):
    print('\n=== %s ===' % name)
    templates = api_get('/api/templates')
    t = next((x for x in templates if x['name'] == template), None)
    if t is None:
        print('FAIL: 模板 "%s" 不存在' % template)
        return False
    body = {'template': template, 'code': t['code'],
            'nums': nums, 'target': target}
    if nums2:
        body['nums2'] = nums2
    run = api_post('/api/run', body)
    print('run_id=%s  mode=%s' % (run.get('run_id'), run.get('mode')))
    events = poll_events(run['run_id'])
    line_events = [e for e in events if e['type'] == 'line']
    done_events = [e for e in events if e['type'] == 'done']
    error_events = [e for e in events if e['type'] == 'error']
    print('events: line=%d  done=%d  error=%d'
          % (len(line_events), len(done_events), len(error_events)))

    if error_events:
        print('FAIL: error=%s' % error_events[0].get('message'))
        return False
    if not done_events:
        print('FAIL: 没有 done 事件（执行未结束或卡死）')
        return False

    result = done_events[0].get('result')
    print('result = %r' % (result,))

    if expect_result_not_none and result is None:
        print('FAIL: result 为 None（问题 2 复现）')
        return False
    if expected_result is not None and result != expected_result:
        print('FAIL: 期望 result=%r，实际=%r' % (expected_result, result))
        return False

    # 每个 line/done 事件必须带 render 字段
    for e in line_events + done_events:
        if 'render' not in e or 'variables' not in e:
            print('FAIL: 事件缺少 render/variables 字段: %s' % e.get('type'))
            return False
    if not line_events:
        print('FAIL: 没有任何 line 逐步事件')
        return False

    print('PASS')
    return True


def run_recursion_case():
    """验证斐波那契递归：call_stack 字段存在、深度变化、最终结果正确。"""
    print('\n=== Python 斐波那契（递归调用栈） ===')
    templates = api_get('/api/templates')
    t = next((x for x in templates if x['name'] == 'Python - 斐波那契'), None)
    if t is None:
        print('FAIL: 模板 "Python - 斐波那契" 不存在')
        return False
    body = {'template': 'Python - 斐波那契', 'code': t['code'],
            'nums': '', 'target': '6'}
    run = api_post('/api/run', body)
    print('run_id=%s  mode=%s' % (run.get('run_id'), run.get('mode')))
    events = poll_events(run['run_id'])
    line_events = [e for e in events if e['type'] == 'line']
    done_events = [e for e in events if e['type'] == 'done']
    error_events = [e for e in events if e['type'] == 'error']
    print('events: line=%d  done=%d  error=%d'
          % (len(line_events), len(done_events), len(error_events)))
    if error_events:
        print('FAIL: error=%s' % error_events[0].get('message'))
        return False
    if not done_events:
        print('FAIL: 没有 done 事件')
        return False
    result = done_events[0].get('result')
    print('result = %r（期望 8）' % (result,))
    if result != 8:
        print('FAIL: fib(6) 期望 8，实际=%r' % (result,))
        return False
    # 验证 call_stack 字段
    cs_events = [e for e in line_events if e.get('render', {}).get('call_stack')]
    if not cs_events:
        print('FAIL: 没有任何事件带 call_stack 字段')
        return False
    depths = [len(e['render']['call_stack']) for e in cs_events]
    max_depth = max(depths)
    print('call_stack: 出现 %d 次，最大深度 %d' % (len(cs_events), max_depth))
    if max_depth < 2:
        print('FAIL: 递归深度应 >= 2，实际最大=%d' % max_depth)
        return False
    # 验证栈帧里有参数 n
    sample = cs_events[-1]['render']['call_stack'][-1]
    if 'args' not in sample or 'n' not in sample['args']:
        print('FAIL: 栈帧缺少 args.n: %r' % (sample,))
        return False
    print('PASS（递归深度 %d，栈顶帧 n=%r）' % (max_depth, sample['args']['n']))
    return True


def main():
    server = start_server()
    time.sleep(0.5)
    results = []

    # 1. Python 二分查找：target 是字符串 "7"，验证后端转 int 后 result=3
    results.append(run_case(
        'Python 二分查找（target 字符串→int）',
        'Python - 二分查找', '1 3 5 7 9', '7',
        expected_result=3))

    # 2. Python 二分查找：target 不存在，应返回 -1
    results.append(run_case(
        'Python 二分查找（target 不存在）',
        'Python - 二分查找', '1 3 5 7 9', '100',
        expected_result=-1))

    # 3. Python 冒泡排序
    results.append(run_case(
        'Python 冒泡排序',
        'Python - 冒泡排序', '5 3 8 1 2', ''))

    # 4. C++ native 二分查找
    results.append(run_case(
        'C++ native 二分查找',
        'C++ - 二分查找', '1 3 5 7 9', '7',
        expected_result=3))

    # 5. C++ native 冒泡排序
    results.append(run_case(
        'C++ native 冒泡排序',
        'C++ - 冒泡排序', '5 3 8 1 2', ''))

    # 6. Python 斐波那契（递归调用栈可视化）
    results.append(run_recursion_case())

    server.shutdown()
    print('\n===== 汇总 =====')
    passed = sum(1 for r in results if r)
    print('%d / %d 通过' % (passed, len(results)))
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
