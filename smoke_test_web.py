# -*- coding: utf-8 -*-
"""Web 版 API 冒烟测试。

启动本地 HTTP 服务（端口 8799，避免与正式 8765 冲突），
验证：
  1. Python 二分查找 done.result 为正确索引（非 None）—— 回归问题 1/2
  2. Python 冒泡排序事件流完整
  3. C++ native 二分查找事件流 + result
  4. C++ native 冒泡排序事件流
  5. 每个 line/done 事件都带 render 字段
  6. Python 斐波那契递归调用栈（call_stack 深度与参数）
  7. Python 二叉树前序遍历（树视图 7 节点 6 边）
  8. Python 冒泡排序断点 + 继续（停在断点、继续命中下一断点、清空后完成）
  9. 任意代码（add / fact 多函数递归、调用/返回事件、作用域变量、print 捕获）
 10. C++ 自定义代码辅助函数（add / fact 真编译运行：调用/返回、递归调用栈、参数快照）
 11. Java 自定义代码辅助函数（同上）
 12. 合并两个有序链表完成态：返回链表字典 / result_text / 渲染完整 result 链

用法：python smoke_test_web.py
退出码 0 = 全部通过，1 = 有失败。
"""
import json
import sys
import time
import threading
import urllib.request
from http.server import ThreadingHTTPServer

# Windows 控制台/CI 可能是 cp1252，强制 stdout/stderr 用 UTF-8 避免中文输出报错
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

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


def poll_without_step(run_id, predicate, after=-1, timeout=12):
    """只轮询事件（不发 /api/step），用于断点/继续模式；predicate(evt) 命中即返回。"""
    events = []
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = api_get('/api/events?run_id=%d&after=%d' % (run_id, after))
        for e in data['events']:
            events.append(e)
            after = e['seq']
            if predicate(e):
                return events, True, after
        if data['finished']:
            return events, False, after
        time.sleep(0.05)
    return events, False, after


def run_breakpoint_case():
    """验证调试断点：运行自动停在断点行、继续停在下一个断点、清空断点后跑到结束。"""
    print('\n=== Python 冒泡排序（断点 + 继续） ===')
    templates = api_get('/api/templates')
    t = next((x for x in templates if x['name'] == 'Python - 冒泡排序'), None)
    if t is None:
        print('FAIL: 模板 "Python - 冒泡排序" 不存在')
        return False
    bp_line = 6  # nums[j], nums[j+1] = nums[j+1], nums[j] 交换行
    run = api_post('/api/run', {
        'template': 'Python - 冒泡排序', 'code': t['code'],
        'nums': '29 10 14 37 13', 'target': '', 'breakpoints': [bp_line],
    })
    print('run_id=%s  mode=%s' % (run.get('run_id'), run.get('mode')))
    run_id = run['run_id']

    ev1, hit, after = poll_without_step(
        run_id, lambda e: e['type'] == 'line' and e['lineno'] == bp_line)
    if not hit:
        print('FAIL: 运行未停在断点行 %d（收到 %d 个事件）' % (bp_line, len(ev1)))
        return False
    if any(e['type'] == 'done' for e in ev1):
        print('FAIL: 断点行未暂停就执行完成了')
        return False
    print('第一次断点命中：共 %d 个事件，最新 lineno=%d' % (len(ev1), ev1[-1]['lineno']))

    # 继续到下一个断点（同一行下一次循环）
    api_post('/api/continue', {'run_id': run_id, 'breakpoints': [bp_line]})
    ev2, hit2, after = poll_without_step(
        run_id, lambda e: e['type'] == 'line' and e['lineno'] == bp_line,
        after=after)
    if not hit2 or any(e['type'] == 'done' for e in ev2):
        print('FAIL: 继续后未停在下一个断点')
        return False
    print('第二次断点命中：新增 %d 个事件' % len(ev2))

    # 清空断点后继续：应直接执行到完成
    api_post('/api/continue', {'run_id': run_id, 'breakpoints': []})
    ev3, _, _ = poll_without_step(run_id, lambda e: False, after=after)
    done = next((e for e in ev1 + ev2 + ev3 if e['type'] == 'done'), None)
    if done is None:
        print('FAIL: 清空断点继续后没有 done 事件')
        return False
    result = done.get('result')
    expected = [10, 13, 14, 29, 37]
    if result != expected:
        print('FAIL: 期望 result=%r，实际=%r' % (expected, result))
        return False
    if not all('render' in e for e in ev1 + ev2 + ev3
               if e['type'] in ('line', 'done')):
        print('FAIL: 断点事件缺少 render 字段')
        return False
    print('PASS（断点行 %d 命中两次，清空后 result=%r，事件总量 %d）'
          % (bp_line, result, len(ev1) + len(ev2) + len(ev3)))
    return True


def run_native_helper_case(lang, template):
    """C++ / Java 自定义代码：辅助函数 add / fact 的调用、递归返回、调用栈与参数快照。"""
    label = {'cpp': 'C++', 'java': 'Java'}[lang]
    print('\n=== %s 自定义代码（辅助函数 add / fact 调用追踪） ===' % label)
    status = api_get('/api/status')
    if not (status.get('compilers') or {}).get(lang):
        print('SKIP: 本机未检测到 %s 编译器，跳过真执行用例' % label)
        return True
    templates = api_get('/api/templates')
    t = next((x for x in templates if x['name'] == template), None)
    if t is None:
        print('FAIL: 模板 "%s" 不存在' % template)
        return False
    if lang == 'cpp':
        code = ('int add(int a, int b) {\n'
                '    int c = a + b;\n'
                '    return c;\n'
                '}\n\n'
                'int fact(int n) {\n'
                '    if (n <= 1) {\n'
                '        return 1;\n'
                '    }\n'
                '    return n * fact(n - 1);\n'
                '}\n\n'
                'int solve(vector<int>& nums, int target) {\n'
                '    int x = add(1, 2);\n'
                '    int y = fact(4);\n'
                '    return x + y + (int)nums.size();\n'
                '}\n')
    else:
        code = ('int add(int a, int b) {\n'
                '    int c = a + b;\n'
                '    return c;\n'
                '}\n\n'
                'int fact(int n) {\n'
                '    if (n <= 1) {\n'
                '        return 1;\n'
                '    }\n'
                '    return n * fact(n - 1);\n'
                '}\n\n'
                'int solve(int[] nums, int target) {\n'
                '    int x = add(1, 2);\n'
                '    int y = fact(4);\n'
                '    return x + y + nums.length;\n'
                '}\n')
    run = api_post('/api/run', {
        'template': template, 'code': code, 'nums': '1 3 5', 'target': '7',
    })
    print('run_id=%s  mode=%s' % (run.get('run_id'), run.get('mode')))
    if run.get('mode') != 'native':
        print('FAIL: 期望 native 模式，实际 %r' % (run.get('mode'),))
        return False
    events = poll_events(run['run_id'])
    errors = [e for e in events if e['type'] == 'error']
    if errors:
        print('FAIL: error=%s' % errors[0].get('message'))
        return False
    calls = [e for e in events if e['type'] == 'call']
    returns = [e for e in events if e['type'] == 'return']
    lines = [e for e in events if e['type'] == 'line']
    done = next((e for e in events if e['type'] == 'done'), None)
    print('events: line=%d call=%d return=%d done=%d'
          % (len(lines), len(calls), len(returns), 1 if done else 0))

    # 1. 所有 line/call/return/done 事件都带 render + variables
    for e in events:
        if e['type'] in ('line', 'call', 'return', 'done'):
            if 'render' not in e or 'variables' not in e:
                print('FAIL: %s 事件缺少 render/variables' % e['type'])
                return False

    # 2. 调用序列：solve → add → fact×4
    call_names = [e['func'] for e in calls]
    if not call_names or call_names[0] != 'solve' or 'add' not in call_names \
            or call_names.count('fact') != 4:
        print('FAIL: 调用序列异常 %r' % (call_names,))
        return False
    add_call = next(e for e in calls if e['func'] == 'add')
    if add_call.get('args') != {'a': 1, 'b': 2}:
        print('FAIL: add 调用参数错误 %r' % (add_call.get('args'),))
        return False

    # 3. 返回事件：add→3；fact 递归 1/2/6/24；solve→30；栈帧弹出正确
    add_ret = next((e for e in returns if e['func'] == 'add'), None)
    if not add_ret or add_ret.get('result') != 3 \
            or add_ret.get('result_text') != '3' \
            or [f['func'] for f in add_ret.get('call_stack', [])] != ['solve']:
        print('FAIL: add 返回事件异常: %r' % (add_ret,))
        return False
    fact_results = sorted(e.get('result') for e in returns if e['func'] == 'fact')
    if fact_results != [1, 2, 6, 24]:
        print('FAIL: fact 返回序列异常 %r' % (fact_results,))
        return False
    solve_ret = next((e for e in returns if e['func'] == 'solve'), None)
    if not solve_ret or solve_ret.get('result') != 30 \
            or solve_ret.get('call_stack') != []:
        print('FAIL: solve 返回事件异常 %r' % (solve_ret,))
        return False

    # 4. 调用栈深度与函数内行事件的参数快照
    max_depth = max((len(e.get('call_stack', [])) for e in lines + calls), default=0)
    if max_depth < 5:
        print('FAIL: 最大调用深度异常 %d' % max_depth)
        return False
    add_lines = [e for e in lines if e.get('call_stack')
                 and e['call_stack'][-1].get('func') == 'add']
    if not add_lines or any('a' not in e['vars'] or 'b' not in e['vars'] for e in add_lines):
        print('FAIL: add 函数内行事件缺少参数快照')
        return False
    fact_lines = [e for e in lines if e.get('call_stack')
                  and e['call_stack'][-1].get('func') == 'fact']
    if not fact_lines or any('n' not in e['vars'] for e in fact_lines):
        print('FAIL: fact 函数内行事件缺少参数快照')
        return False

    # 5. done：返回值 30，并带 solve 参数最终快照
    if not done or done.get('result') != 30:
        print('FAIL: done 事件异常 %r' % (done,))
        return False
    done_vars = {v['name']: v['value'] for v in done.get('variables', [])}
    if done_vars.get('nums') != '[1, 3, 5]' or done_vars.get('target') != '7':
        print('FAIL: done 参数快照异常: %r' % (done_vars,))
        return False
    print('PASS（call=%d return=%d 最大调用深度=%d，fact 返回=%r）'
          % (len(calls), len(returns), max_depth, fact_results))
    return True


def run_merge_done_case():
    """合并两个有序链表：done 返回链表字典、可读 result_text、完成态渲染完整返回链表。"""
    print('\n=== Python 合并两个有序链表（完成态链表视图） ===')
    templates = api_get('/api/templates')
    tpl = next((x for x in templates if x['name'] == 'Python - 合并两个有序链表'), None)
    if tpl is None:
        print('FAIL: 模板 "Python - 合并两个有序链表" 不存在')
        return False
    run = api_post('/api/run', {
        'template': tpl['name'], 'code': tpl['code'],
        'nums': '1 2 4', 'target': '', 'nums2': '1 3 4',
    })
    events = poll_events(run['run_id'])
    errors = [e for e in events if e['type'] == 'error']
    if errors:
        print('FAIL: error=%s' % errors[0].get('message'))
        return False
    done = next((e for e in events if e['type'] == 'done'), None)
    if not done:
        print('FAIL: 没有 done 事件')
        return False
    result = done.get('result')
    values = result.get('values') if isinstance(result, dict) else None
    expected = [1, 1, 2, 3, 4, 4]
    if values != expected:
        print('FAIL: done.result 不是链表字典或值错误: %r' % (result,))
        return False
    if done.get('result_text') != '1 -> 1 -> 2 -> 3 -> 4 -> 4 -> None':
        print('FAIL: done.result_text 不可读: %r' % (done.get('result_text'),))
        return False
    render = done.get('render') or {}
    chains = render.get('chains') or []
    if render.get('kind') != 'linked_list' or len(chains) != 1 \
            or chains[0].get('name') != 'result' \
            or chains[0].get('values') != expected:
        print('FAIL: 完成态渲染不是完整返回链表: %r' % (render,))
        return False
    if 'head' in str(render.get('chains')):
        print('FAIL: 完成态仍渲染了残缺 head 链')
        return False
    print('PASS（完成态 result 链 6 节点：%s）' % done.get('result_text'))
    return True


def run_arbitrary_code_case():
    """任意代码（无 solve）：多函数调用、递归、print 输出、作用域变量与调用栈。"""
    print('\n=== Python 自定义代码（多函数 + 递归 + print） ===')
    templates = api_get('/api/templates')
    t = next((x for x in templates if x['name'] == 'Python - 自定义代码'), None)
    if t is None:
        print('FAIL: 模板 "Python - 自定义代码" 不存在')
        return False
    code = (
        "def add(a, b):\n"
        "    c = a + b\n"
        "    return c\n\n"
        "def fact(n):\n"
        "    if n <= 1:\n"
        "        return 1\n"
        "    return n * fact(n - 1)\n\n"
        "x = add(1, 2)\n"
        'print("x =", x)\n'
        "y = fact(5)\n"
        'print("fact(5) =", y)\n'
    )
    run = api_post('/api/run', {
        'template': 'Python - 自定义代码', 'code': code,
        'nums': '', 'target': '',
    })
    print('run_id=%s  mode=%s' % (run.get('run_id'), run.get('mode')))
    events = poll_events(run['run_id'])
    errors = [e for e in events if e['type'] == 'error']
    if errors:
        print('FAIL: error=%s' % errors[0].get('message'))
        return False
    if not any(e['type'] == 'done' for e in events):
        print('FAIL: 没有 done 事件')
        return False

    calls = [e for e in events if e['type'] == 'call']
    returns = [e for e in events if e['type'] == 'return']
    lines = [e for e in events if e['type'] == 'line']
    print('events: line=%d call=%d return=%d done=%d'
          % (len(lines), len(calls), len(returns),
             sum(1 for e in events if e['type'] == 'done')))

    # 1. 每个 line/call/return/done 都带 render + variables
    for e in events:
        if e['type'] in ('line', 'call', 'return', 'done'):
            if 'render' not in e or 'variables' not in e:
                print('FAIL: %s 事件缺少 render/variables' % e['type'])
                return False

    # 2. 函数调用：call 事件包含 add / fact，参数与被调函数名正确
    call_names = [e['func'] for e in calls]
    if 'add' not in call_names or call_names.count('fact') != 5:
        print('FAIL: 调用事件异常 func=%r' % (call_names,))
        return False
    add_call = next(e for e in calls if e['func'] == 'add')
    if add_call.get('args') != {'a': 1, 'b': 2}:
        print('FAIL: add 调用参数错误: %r' % (add_call.get('args'),))
        return False

    # 3. 返回事件：add -> 3；fact 递归返回 1/2/6/24/120
    add_ret = next((e for e in returns if e['func'] == 'add'), None)
    if not add_ret or add_ret.get('result') != 3 or add_ret.get('result_text') != '3':
        print('FAIL: add 返回事件错误: %r' % (add_ret,))
        return False
    fact_results = sorted(e.get('result') for e in returns if e['func'] == 'fact')
    if fact_results != [1, 2, 6, 24, 120]:
        print('FAIL: fact 递归返回序列错误: %r' % (fact_results,))
        return False

    # 4. 调用栈：函数内行事件带 call_stack，递归最大深度 >= 5，栈顶函数名正确
    fact_lines = [e for e in lines if e.get('call_stack')
                  and e['call_stack'][-1].get('func') == 'fact']
    max_depth = max((len(e['call_stack']) for e in lines if e.get('call_stack')), default=0)
    if not fact_lines or max_depth < 5:
        print('FAIL: 调用栈深度异常 max=%d fact_lines=%d' % (max_depth, len(fact_lines)))
        return False

    # 5. 作用域变量：add 函数内可见 a/b/c；模块结尾 x/y 正确
    add_line = next((e for e in lines if e.get('call_stack')
                     and e['call_stack'][-1].get('func') == 'add'
                     and 'c' in [v['name'] for v in e.get('variables', [])]), None)
    if add_line is None:
        print('FAIL: 函数内变量面板看不到局部变量 c')
        return False
    varnames = [v['name'] for v in add_line['variables']]
    if 'a' not in varnames or 'b' not in varnames or 'x' in varnames:
        print('FAIL: add 作用域变量异常: %r' % (varnames,))
        return False

    done = next(e for e in events if e['type'] == 'done')
    done_vars = {v['name']: v['value'] for v in done.get('variables', [])}
    if done_vars.get('x') != '3' or done_vars.get('y') != '120':
        print('FAIL: 模块结束变量异常: %r' % (done_vars,))
        return False

    # 6. print 输出被捕获并随事件带到前端
    out = ''.join(e.get('stdout') or '' for e in events)
    if 'x = 3' not in out or 'fact(5) = 120' not in out:
        print('FAIL: print 输出未捕获: %r' % (out,))
        return False

    print('PASS（call=%d return=%d 最大调用深度=%d，print=%r）'
          % (len(calls), len(returns), max_depth, out.strip().replace('\n', ' | ')))
    return True


def run_tree_case():
    """验证二叉树模板：render.kind=binary_tree、7 节点 6 边、根深度 0、前序结果正确。"""
    print('\n=== Python 二叉树前序遍历（树视图） ===')
    templates = api_get('/api/templates')
    t = next((x for x in templates if x['name'] == 'Python - 二叉树前序遍历'), None)
    if t is None:
        print('FAIL: 模板 "Python - 二叉树前序遍历" 不存在')
        return False
    body = {'template': 'Python - 二叉树前序遍历', 'code': t['code'],
            'nums': '1 2 3 4 5 6 7', 'target': ''}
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
    print('result = %r（期望 [1, 2, 4, 5, 3, 6, 7]）' % (result,))
    if result != [1, 2, 4, 5, 3, 6, 7]:
        print('FAIL: 前序遍历结果错误')
        return False
    trees = [e['render'] for e in line_events
             if e.get('render', {}).get('kind') == 'binary_tree']
    if not trees:
        print('FAIL: 没有任何 binary_tree 渲染状态')
        return False
    sample = trees[-1]
    if len(sample['nodes']) != 7 or len(sample['edges']) != 6:
        print('FAIL: 期望 7 节点 6 边，实际 %d/%d'
              % (len(sample['nodes']), len(sample['edges'])))
        return False
    root = next((n for n in sample['nodes'] if n['val'] == 1), None)
    if root is None or root['y'] != 0:
        print('FAIL: 根节点(val=1)应在深度 0，实际 %r' % (root,))
        return False
    print('PASS（%d 个树状态，7 节点 6 边，根深度 0）' % len(trees))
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

    # 7. Python 二叉树（树视图渲染）
    results.append(run_tree_case())

    # 8. 调试断点 + 继续运行（后端跳过非断点行）
    results.append(run_breakpoint_case())

    # 9. 任意代码：多函数 / 递归 / print / 调用栈 / 作用域变量
    results.append(run_arbitrary_code_case())

    # 10. C++ 自定义代码：辅助函数调用追踪（真编译运行）
    results.append(run_native_helper_case('cpp', 'C++ - 二分查找'))

    # 11. Java 自定义代码：辅助函数调用追踪（真编译运行）
    results.append(run_native_helper_case('java', 'Java - 二分查找'))

    # 12. 合并两个有序链表：完成态返回链表渲染与可读结果文本
    results.append(run_merge_done_case())

    server.shutdown()
    print('\n===== 汇总 =====')
    passed = sum(1 for r in results if r)
    print('%d / %d 通过' % (passed, len(results)))
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
