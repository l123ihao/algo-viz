# -*- coding: utf-8 -*-
"""
算法可视化 —— 二分查找 / 排序算法逐步执行可视化工具

功能：
  * 内置模板：二分查找、线性查找、冒泡排序、选择排序、插入排序
  * 代码可自由修改（必须定义 solve(nums, target) 函数）
  * 逐步执行：高亮"下一步将要执行"的行，数组上方显示 l/r/mid/i/j 等指针
  * 打开 .py 文件后停留在该文件，不会跳回默认模板

零第三方依赖：只用 Python 标准库（tkinter + sys.settrace）。
"""

import ast
import glob
import io
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except Exception:  # 无 tkinter 的环境（Web / Electron 后端引擎）也能正常导入
    tk = ttk = filedialog = messagebox = None


# ---------------------------------------------------------------------------
# 内置算法模板
# ---------------------------------------------------------------------------

# 供 C/C++、Java 模拟模式使用的等价 Python 演示脚本
_PY_BINARY = '''def solve(nums, target):
    l, r = 0, len(nums) - 1
    while l <= r:
        mid = (l + r) // 2
        if nums[mid] == target:
            return mid
        elif nums[mid] < target:
            l = mid + 1
        else:
            r = mid - 1
    return -1
'''

_PY_BUBBLE = '''def solve(nums, target):
    n = len(nums)
    for i in range(n):
        for j in range(0, n - i - 1):
            if nums[j] > nums[j + 1]:
                nums[j], nums[j + 1] = nums[j + 1], nums[j]
    return nums
'''

_PY_LIST_REVERSE = '''def solve(head, target):
    prev = None
    cur = head
    while cur:
        nxt = cur.next
        cur.next = prev
        prev = cur
        cur = nxt
    return prev
'''

_PY_MERGE = '''def solve(head, head2):
    dummy = ListNode(0)
    cur = dummy
    while head and head2:
        if head.val <= head2.val:
            cur.next = head
            head = head.next
        else:
            cur.next = head2
            head2 = head2.next
        cur = cur.next
    cur.next = head if head else head2
    return dummy.next
'''

# 链表模板共用的准备代码：定义 ListNode、把输入构建成 head
_LISTNODE_SETUP = '''class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

def build_list(vals):
    dummy = ListNode(0)
    cur = dummy
    for v in vals:
        cur.next = ListNode(v)
        cur = cur.next
    return dummy.next
'''

_LIST_SETUP = _LISTNODE_SETUP + '''
head = build_list(nums)
'''

# 用户代码已自带 ListNode、但没有 build_list 时，只补一个 build_list
_BUILD_LIST_SETUP = '''def build_list(vals):
    dummy = ListNode(0)
    cur = dummy
    for v in vals:
        cur.next = ListNode(v)
        cur = cur.next
    return dummy.next
'''

# 二叉树模板：TreeNode + 按层序（level-order）把 nums 建成一棵完全二叉树
_BUILD_TREE_SETUP = '''def build_tree(vals):
    if not vals:
        return None
    nodes = [TreeNode(v) for v in vals]
    for i, node in enumerate(nodes):
        li, ri = 2 * i + 1, 2 * i + 2
        if li < len(nodes):
            node.left = nodes[li]
        if ri < len(nodes):
            node.right = nodes[ri]
    return nodes[0]
'''

_TREENODE_SETUP = '''class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right

def build_tree(vals):
    if not vals:
        return None
    nodes = [TreeNode(v) for v in vals]
    for i, node in enumerate(nodes):
        li, ri = 2 * i + 1, 2 * i + 2
        if li < len(nodes):
            node.left = nodes[li]
        if ri < len(nodes):
            node.right = nodes[ri]
    return nodes[0]
'''

# 合并两个有序链表：构建 head 和 head2
_MERGE_SETUP = '''class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

def build_list(vals):
    dummy = ListNode(0)
    cur = dummy
    for v in vals:
        cur.next = ListNode(v)
        cur = cur.next
    return dummy.next

head = build_list(nums)
head2 = build_list(nums2 if nums2 is not None else [])
'''

# 环形链表：target 表示环入口下标（-1/空 = 无环）
_CYCLE_SETUP = '''class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

def build_list_with_cycle(vals, pos):
    nodes = [ListNode(v) for v in vals]
    for i in range(len(nodes) - 1):
        nodes[i].next = nodes[i + 1]
    if 0 <= pos < len(nodes):
        nodes[-1].next = nodes[pos]
    return nodes[0] if nodes else None

head = build_list_with_cycle(nums, target if target is not None else -1)
'''

# 每个模板字段说明：
#   lang       - python：真正执行；cpp/java：模拟模式
#   code       - 显示在编辑器里的代码
#   python_ref - 模拟模式下真正执行的等价 Python 脚本（仅 cpp/java）
#   line_map   - 模拟模式下 python_ref 行号 -> 显示代码行号
TEMPLATES = {
    'Python - 自定义代码': {
        'lang': 'python',
        'nums': '1 3 5 7 9',
        'target': '7',
        'code': '''# 自定义代码模板：把下面的 solve 改成你自己的算法即可运行。
# 数组类：def solve(nums, target):   （或 def solve(nums):）
# 链表类：def solve(head, target):   （无需自己定义 ListNode）
# 合并两个链表：def solve(head, head2):
#
# 也可以不写 solve，直接把整个文件当主程序写，
# 例如：for i in range(len(nums)): print(nums[i])
def solve(nums, target):
    # 在这里写你的代码
    return -1
''',
    },
    'Python - 二分查找': {
        'lang': 'python',
        'nums': '1 3 5 7 9 11 13 15',
        'target': '7',
        'code': '''def solve(nums, target):
    l, r = 0, len(nums) - 1
    while l <= r:
        mid = (l + r) // 2
        if nums[mid] == target:
            return mid
        elif nums[mid] < target:
            l = mid + 1
        else:
            r = mid - 1
    return -1
''',
    },
    'Python - 线性查找': {
        'lang': 'python',
        'nums': '1 3 5 7 9 11 13 15',
        'target': '7',
        'code': '''def solve(nums, target):
    for i in range(len(nums)):
        if nums[i] == target:
            return i
    return -1
''',
    },
    'Python - 冒泡排序': {
        'lang': 'python',
        'nums': '29 10 14 37 13',
        'target': '',
        'code': '''def solve(nums, target):
    n = len(nums)
    for i in range(n):
        for j in range(0, n - i - 1):
            if nums[j] > nums[j + 1]:
                nums[j], nums[j + 1] = nums[j + 1], nums[j]
    return nums
''',
    },
    'Python - 选择排序': {
        'lang': 'python',
        'nums': '29 10 14 37 13',
        'target': '',
        'code': '''def solve(nums, target):
    n = len(nums)
    for i in range(n):
        min_idx = i
        for j in range(i + 1, n):
            if nums[j] < nums[min_idx]:
                min_idx = j
        nums[i], nums[min_idx] = nums[min_idx], nums[i]
    return nums
''',
    },
    'Python - 插入排序': {
        'lang': 'python',
        'nums': '5 2 4 6 1 3',
        'target': '',
        'code': '''def solve(nums, target):
    n = len(nums)
    for i in range(1, n):
        key = nums[i]
        j = i - 1
        while j >= 0 and nums[j] > key:
            nums[j + 1] = nums[j]
            j -= 1
        nums[j + 1] = key
    return nums
''',
    },
    'Python - 快速排序': {
        'lang': 'python',
        'nums': '29 10 14 37 13 5 22',
        'target': '',
        'code': '''def solve(nums, target, l=None, r=None):
    if l is None:
        l, r = 0, len(nums) - 1
    if l >= r:
        return nums
    pivot = nums[r]
    i = l - 1
    for j in range(l, r):
        if nums[j] < pivot:
            i += 1
            nums[i], nums[j] = nums[j], nums[i]
    nums[i + 1], nums[r] = nums[r], nums[i + 1]
    p = i + 1
    solve(nums, target, l, p - 1)
    solve(nums, target, p + 1, r)
    return nums
''',
    },
    'Python - 归并排序': {
        'lang': 'python',
        'nums': '38 27 43 3 9 82 10',
        'target': '',
        'code': '''def solve(nums, target, l=None, r=None, tmp=None):
    if l is None:
        l, r, tmp = 0, len(nums) - 1, nums[:]
    if l >= r:
        return nums
    mid = (l + r) // 2
    solve(nums, target, l, mid, tmp)
    solve(nums, target, mid + 1, r, tmp)
    i, j, k = l, mid + 1, l
    while i <= mid and j <= r:
        if nums[i] <= nums[j]:
            tmp[k] = nums[i]
            i += 1
        else:
            tmp[k] = nums[j]
            j += 1
        k += 1
    while i <= mid:
        tmp[k] = nums[i]
        i += 1
        k += 1
    while j <= r:
        tmp[k] = nums[j]
        j += 1
        k += 1
    for k in range(l, r + 1):
        nums[k] = tmp[k]
    return nums
''',
    },
    'Python - 二叉树前序遍历': {
        'lang': 'python',
        'nums': '1 2 3 4 5 6 7',
        'target': '',
        'code': '''def solve(root, target):
    res = []
    stack = [root]
    while stack:
        node = stack.pop()
        if not node:
            continue
        res.append(node.val)
        stack.append(node.right)
        stack.append(node.left)
    return res
''',
    },
    'Python - 二叉树层序遍历': {
        'lang': 'python',
        'nums': '1 2 3 4 5 6 7',
        'target': '',
        'code': '''def solve(root, target):
    res = []
    queue = [root]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        if not node:
            continue
        res.append(node.val)
        queue.append(node.left)
        queue.append(node.right)
    return res
''',
    },
    'Python - 斐波那契': {
        'lang': 'python',
        'nums': '',
        'target': '6',
        'setup': '',
        'entry': 'solve(int(target))',
        'code': '''def solve(n):
    if n <= 1:
        return n
    return solve(n - 1) + solve(n - 2)
''',
    },
    'C++ - 二分查找': {
        'lang': 'cpp',
        'nums': '1 3 5 7 9 11 13 15',
        'target': '7',
        'code': '''int solve(vector<int>& nums, int target) {
    int l = 0, r = nums.size() - 1;
    while (l <= r) {
        int mid = (l + r) / 2;
        if (nums[mid] == target) {
            return mid;
        } else if (nums[mid] < target) {
            l = mid + 1;
        } else {
            r = mid - 1;
        }
    }
    return -1;
}
''',
        'python_ref': _PY_BINARY,
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9,
                     10: 10, 11: 13},
    },
    'C++ - 冒泡排序': {
        'lang': 'cpp',
        'nums': '29 10 14 37 13',
        'target': '',
        'code': '''void solve(vector<int>& nums, int target) {
    int n = nums.size();
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n - i - 1; j++) {
            if (nums[j] > nums[j + 1]) {
                swap(nums[j], nums[j + 1]);
            }
        }
    }
    return;
}
''',
        'python_ref': _PY_BUBBLE,
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 10},
    },
    'Java - 二分查找': {
        'lang': 'java',
        'nums': '1 3 5 7 9 11 13 15',
        'target': '7',
        'code': '''int solve(int[] nums, int target) {
    int l = 0, r = nums.length - 1;
    while (l <= r) {
        int mid = (l + r) / 2;
        if (nums[mid] == target) {
            return mid;
        } else if (nums[mid] < target) {
            l = mid + 1;
        } else {
            r = mid - 1;
        }
    }
    return -1;
}
''',
        'python_ref': _PY_BINARY,
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9,
                     10: 10, 11: 13},
    },
    'Java - 冒泡排序': {
        'lang': 'java',
        'nums': '29 10 14 37 13',
        'target': '',
        'code': '''void solve(int[] nums, int target) {
    int n = nums.length;
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n - i - 1; j++) {
            if (nums[j] > nums[j + 1]) {
                int temp = nums[j];
                nums[j] = nums[j + 1];
                nums[j + 1] = temp;
            }
        }
    }
    return;
}
''',
        'python_ref': _PY_BUBBLE,
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 12},
    },
    'Python - 链表反转': {
        'lang': 'python',
        'nums': '1 2 3 4 5',
        'target': '',
        'code': '''def solve(head, target):
    prev = None
    cur = head
    while cur:
        nxt = cur.next
        cur.next = prev
        prev = cur
        cur = nxt
    return prev
''',
        'setup': _LIST_SETUP,
        'entry': 'solve(head, target)',
    },
    'Python - 链表删除节点': {
        'lang': 'python',
        'nums': '1 2 6 3 4 5 6',
        'target': '6',
        'code': '''def solve(head, target):
    dummy = ListNode(0)
    dummy.next = head
    prev = dummy
    cur = head
    while cur:
        if cur.val == target:
            prev.next = cur.next
            cur = cur.next
        else:
            prev = cur
            cur = cur.next
    return dummy.next
''',
        'setup': _LIST_SETUP,
        'entry': 'solve(head, target)',
    },
    'Python - 单调栈': {
        'lang': 'python',
        'nums': '2 1 2 4 3',
        'target': '',
        'code': '''def solve(nums, target):
    stack = []
    result = [-1] * len(nums)
    for i in range(len(nums)):
        while stack and nums[stack[-1]] < nums[i]:
            idx = stack.pop()
            result[idx] = nums[i]
        stack.append(i)
    return result
''',
    },
    'C++ - 链表反转': {
        'lang': 'cpp',
        'nums': '1 2 3 4 5',
        'target': '',
        'code': '''ListNode* solve(ListNode* head, int target) {
    ListNode* prev = nullptr;
    ListNode* cur = head;
    while (cur) {
        ListNode* nxt = cur->next;
        cur->next = prev;
        prev = cur;
        cur = nxt;
    }
    return prev;
}
''',
        'python_ref': _PY_LIST_REVERSE,
        'setup': _LIST_SETUP,
        'entry': 'solve(head, target)',
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 10},
    },
    'Java - 链表反转': {
        'lang': 'java',
        'nums': '1 2 3 4 5',
        'target': '',
        'code': '''ListNode solve(ListNode head, int target) {
    ListNode prev = null;
    ListNode cur = head;
    while (cur != null) {
        ListNode nxt = cur.next;
        cur.next = prev;
        prev = cur;
        cur = nxt;
    }
    return prev;
}
''',
        'python_ref': _PY_LIST_REVERSE,
        'setup': _LIST_SETUP,
        'entry': 'solve(head, target)',
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 10},
    },
    'Python - 两数之和 II': {
        'lang': 'python',
        'nums': '2 7 11 15',
        'target': '9',
        'code': '''def solve(nums, target):
    l, r = 0, len(nums) - 1
    while l < r:
        s = nums[l] + nums[r]
        if s == target:
            return [l, r]
        elif s < target:
            l += 1
        else:
            r -= 1
    return [-1, -1]
''',
    },
    'Python - 长度最小的子数组': {
        'lang': 'python',
        'nums': '2 3 1 2 4 3',
        'target': '7',
        'code': '''def solve(nums, target):
    l = 0
    total = 0
    ans = len(nums) + 1
    for r in range(len(nums)):
        total += nums[r]
        while total >= target:
            ans = min(ans, r - l + 1)
            total -= nums[l]
            l += 1
    return 0 if ans == len(nums) + 1 else ans
''',
    },
    'Python - 每日温度': {
        'lang': 'python',
        'nums': '73 74 75 71 69 72 76 73',
        'target': '',
        'code': '''def solve(nums, target):
    stack = []
    result = [0] * len(nums)
    for i in range(len(nums)):
        while stack and nums[stack[-1]] < nums[i]:
            idx = stack.pop()
            result[idx] = i - idx
        stack.append(i)
    return result
''',
    },
    'Python - 合并两个有序链表': {
        'lang': 'python',
        'nums': '1 2 4',
        'nums2': '1 3 4',
        'target': '',
        'needs_second': True,
        'code': '''def solve(head, head2):
    dummy = ListNode(0)
    cur = dummy
    while head and head2:
        if head.val <= head2.val:
            cur.next = head
            head = head.next
        else:
            cur.next = head2
            head2 = head2.next
        cur = cur.next
    cur.next = head if head else head2
    return dummy.next
''',
        'setup': _MERGE_SETUP,
        'entry': 'solve(head, head2)',
    },
    'Python - 环形链表': {
        'lang': 'python',
        'nums': '3 2 0 -4',
        'target': '1',
        'code': '''def solve(head, target):
    slow = head
    fast = head
    while fast and fast.next:
        slow = slow.next
        fast = fast.next.next
        if slow == fast:
            return True
    return False
''',
        'setup': _CYCLE_SETUP,
        'entry': 'solve(head, target)',
    },
    'Python - 删除链表倒数第 N 个节点': {
        'lang': 'python',
        'nums': '1 2 3 4 5',
        'target': '2',
        'code': '''def solve(head, target):
    dummy = ListNode(0)
    dummy.next = head
    fast = dummy
    slow = dummy
    for _ in range(target + 1):
        fast = fast.next
    while fast:
        fast = fast.next
        slow = slow.next
    slow.next = slow.next.next
    return dummy.next
''',
        'setup': _LIST_SETUP,
        'entry': 'solve(head, target)',
    },
    'C++ - 合并两个有序链表': {
        'lang': 'cpp',
        'nums': '1 2 4',
        'nums2': '1 3 4',
        'target': '',
        'needs_second': True,
        'code': '''ListNode* solve(ListNode* head, ListNode* head2) {
    ListNode* dummy = new ListNode(0);
    ListNode* cur = dummy;
    while (head && head2) {
        if (head->val <= head2->val) {
            cur->next = head;
            head = head->next;
        } else {
            cur->next = head2;
            head2 = head2->next;
        }
        cur = cur->next;
    }
    cur->next = head ? head : head2;
    return dummy->next;
}
''',
        'python_ref': _PY_MERGE,
        'setup': _MERGE_SETUP,
        'entry': 'solve(head, head2)',
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9,
                     10: 10, 11: 12, 12: 14, 13: 15},
    },
    'Java - 合并两个有序链表': {
        'lang': 'java',
        'nums': '1 2 4',
        'nums2': '1 3 4',
        'target': '',
        'needs_second': True,
        'code': '''ListNode solve(ListNode head, ListNode head2) {
    ListNode dummy = new ListNode(0);
    ListNode cur = dummy;
    while (head != null && head2 != null) {
        if (head.val <= head2.val) {
            cur.next = head;
            head = head.next;
        } else {
            cur.next = head2;
            head2 = head2.next;
        }
        cur = cur.next;
    }
    cur.next = head != null ? head : head2;
    return dummy.next;
}
''',
        'python_ref': _PY_MERGE,
        'setup': _MERGE_SETUP,
        'entry': 'solve(head, head2)',
        'line_map': {2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9,
                     10: 10, 11: 12, 12: 14, 13: 15},
    },
}


# 指针变量名 -> 颜色
POINTER_COLORS = {
    'l': '#e53935', 'lo': '#e53935', 'left': '#e53935', 'low': '#e53935',
    'start': '#e53935',
    'r': '#1e88e5', 'hi': '#1e88e5', 'right': '#1e88e5', 'high': '#1e88e5',
    'end': '#1e88e5',
    'mid': '#43a047', 'm': '#43a047',
    'i': '#fb8c00',
    'j': '#8e24aa',
    'min_idx': '#00897b', 'min_index': '#00897b', 'pos': '#00897b',
    'p': '#6d4c41', 'q': '#6d4c41',
    'cur': '#546e7a', 'idx': '#546e7a', 'index': '#546e7a',
}
POINTER_NAMES = set(POINTER_COLORS.keys())
# 链表指针变量名 -> 颜色
LL_POINTER_COLORS = {
    'head': '#1e88e5', 'dummy': '#8e24aa', 'prev': '#e53935',
    'cur': '#fb8c00', 'curr': '#fb8c00', 'nxt': '#43a047',
    'tail': '#00897b', 'p': '#6d4c41', 'q': '#6d4c41',
    'slow': '#3949ab', 'fast': '#d81b60',
}
# 栈变量名
STACK_NAMES = {'stack', 'st', 'stk', 's', 'mono_stack', 'monostack'}
# 变量面板显示顺序
VAR_ORDER = ['nums', 'arr', 'array', 'a', 'target', 'head', 'dummy',
             'prev', 'cur', 'curr', 'nxt', 'tail', 'l', 'r', 'mid', 'm',
             'i', 'j', 'min_idx', 'min_index', 'key', 'n', 'stack', 'st',
             'result']


# ---------------------------------------------------------------------------
# 执行引擎：用 sys.settrace 在每一行暂停，抓取变量快照
# ---------------------------------------------------------------------------

class _StopExecution(Exception):
    """用户点了“停止”。"""


class _ThreadStdout:
    """按线程隔离的 stdout 代理：只捕获执行线程的 print，其他线程输出照常。"""

    def __init__(self, owner_ident, buf, real):
        self.owner = owner_ident
        self.buf = buf
        self.real = real

    def write(self, s):
        if threading.get_ident() == self.owner:
            return self.buf.write(s)
        return self.real.write(s)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def flush(self):
        try:
            self.real.flush()
        except Exception:
            pass

    def isatty(self):
        return False

    @property
    def encoding(self):
        return getattr(self.real, 'encoding', 'utf-8')


def _is_listnode(v):
    """判断对象是否像链表节点（有 val 和 next 属性）。"""
    return (hasattr(v, 'val') and hasattr(v, 'next')
            and not isinstance(v, (list, tuple, dict, str, bytes)))


def _serialize_listnode(node):
    """把链表节点序列化成可绘制结构（沿 next 走，防环，记录环入口）。"""
    values = []
    ids = []
    seen = set()
    cycle_to = None
    cur = node
    while cur is not None:
        cid = id(cur)
        if cid in seen:
            if cid in ids:
                cycle_to = ids.index(cid)
            break
        seen.add(cid)
        values.append(getattr(cur, 'val', None))
        ids.append(cid)
        cur = getattr(cur, 'next', None)
    return {'__kind__': 'linked_list',
            'self_id': id(node),
            'values': values,
            'ids': ids,
            'cycle_to': cycle_to}


def _is_treenode(v):
    """判断对象是否像二叉树节点（有 val / left / right 属性）。"""
    return (hasattr(v, 'val') and hasattr(v, 'left') and hasattr(v, 'right')
            and not isinstance(v, (list, tuple, dict, str, bytes)))


def _serialize_tree(node):
    """把二叉树序列化成嵌套 dict（__kind__ = 'binary_tree'），按对象身份分配 id。

    只做结构转储、不做布局：横纵坐标由 tree_layout() 统一计算，
    这样桌面版 Canvas 和 Web 版 SVG 可以共用同一份布局结果。
    """
    ids = {}
    counter = [0]

    def walk(n):
        if n is None or id(n) in ids:
            return None
        cid = id(n)
        label = 'n%d' % counter[0]
        counter[0] += 1
        ids[cid] = label
        return {'id': label,
                'val': getattr(n, 'val', None),
                'left': walk(getattr(n, 'left', None)),
                'right': walk(getattr(n, 'right', None))}

    return {'__kind__': 'binary_tree', 'self_id': id(node), 'root': walk(node)}


def _snapshot_elem(x):
    """容器元素的最小安全快照：TreeNode/ListNode 转结构，标量原样，其余转 None。

    这样 ``stack = [root]`` / ``queue = [root]`` 这类存放节点对象的列表也能安全
    序列化（Web 端要把它转成 JSON），并且不会因为混入对象而整包丢变量。
    """
    if isinstance(x, (int, float, str, bool)) or x is None:
        return x
    if isinstance(x, (list, tuple)):
        return [_snapshot_elem(i) for i in x]
    if isinstance(x, dict):
        return dict(x)
    if _is_listnode(x):
        return _serialize_listnode(x)
    if _is_treenode(x):
        return _serialize_tree(x)
    return None


def infer_setup_and_entry(fn, env):
    """根据用户自定义代码里的 solve 签名，推断执行环境与入口表达式。

    约定（与使用说明一致）：
      * solve(nums, target) / solve(nums)      -> 数组类，无需准备代码
      * solve(head, target) / solve(head)      -> 链表类，自动注入 ListNode
                                                 并把 nums 构建成 head
      * solve(head, head2)                     -> 合并两个链表，nums/nums2
                                                 分别构建成 head/head2
    返回 (setup, entry)；setup 为要追加执行的准备代码（可能为空字符串）。
    """
    args = fn.__code__.co_varnames[:fn.__code__.co_argcount]
    setup = ''
    if args and args[0] == 'head':
        # 链表类：用户代码没定义 ListNode 时补上，缺 build_list 时补上
        if 'ListNode' not in env:
            setup += _LISTNODE_SETUP
        elif 'build_list' not in env:
            setup += _BUILD_LIST_SETUP
        if len(args) >= 2 and args[1] == 'head2':
            setup += ('head = build_list(nums)\n'
                      'head2 = build_list(nums2 if nums2 is not None else [])\n')
            entry = 'solve(head, head2)'
        else:
            setup += 'head = build_list(nums)\n'
            entry = 'solve(head, target)' if len(args) >= 2 else 'solve(head)'
    elif args and args[0] == 'root':
        # 二叉树类：自动注入 TreeNode，并把 nums 按层序构建成 root
        if 'TreeNode' not in env:
            setup += _TREENODE_SETUP
        elif 'build_tree' not in env:
            setup += _BUILD_TREE_SETUP
        setup += 'root = build_tree(nums)\n'
        entry = 'solve(root, target)' if len(args) >= 2 else 'solve(root)'
    else:
        # 数组类或其他参数名：位置传参，不依赖参数名
        if len(args) == 0:
            entry = 'solve()'
        elif len(args) == 1:
            entry = 'solve(nums)'
        else:
            entry = 'solve(nums, target)'
    return setup, entry


class AlgorithmStepper:
    def __init__(self):
        self.q = queue.Queue()          # 快照/结果队列（线程安全）
        self.resume = threading.Event()  # GUI 放行信号
        self.paused = threading.Event()  # 已暂停、等待放行的信号
        self.stop_flag = threading.Event()
        self.code_obj = None
        self.call_stack = []             # 调用栈帧：[{func, args, lineno}]
        self._frame_ids = []             # 与 call_stack 对应的 frame id（内部用）
        self._stdout_buf = None          # 捕获用户 print 的输出缓冲
        self._stdout_pos = 0
        self.breakpoints = set()         # 断点（显示行号）；命中时暂停
        self.continue_until_breakpoint = False  # True：跳过非断点行，不暂停仍记录事件

    def run(self, code, nums, target, setup=None,
            entry=None, nums2=None):
        """在后台线程中编译并执行用户代码，每行暂停。

        setup：执行用户代码前先执行的准备代码（如定义 ListNode、构建链表）。
        entry：实际调用的入口表达式，例如 solve(head, target)。
        nums2：第二组数据（合并两个链表等场景使用，None 表示空）。

        两种模式：
          * 代码里定义了 solve 函数 -> 以 solve 为入口逐步执行（solve 内部调用的
            所有自定义辅助函数 / 递归调用同样会被追踪）
          * 代码里没有 solve 函数  -> 任意代码模式：把整个文件当作
            主程序逐步执行，顶层语句和文件内定义的函数都会逐行高亮。

        统一输出事件：line / call / return / done / error / stopped；
        call/return 带调用栈与参数/返回值，用户 print 输出随事件以 stdout 字段带给前端。
        """
        try:
            tree = ast.parse(code)
            compiled = compile(tree, '<algo>', 'exec')
        except SyntaxError as e:
            self.q.put({'type': 'error',
                        'message': '代码编译失败：SyntaxError: %s' % e})
            return

        env = {'nums': nums, 'target': target, 'nums2': nums2}
        has_solve = any(isinstance(node, ast.FunctionDef)
                        and node.name == 'solve' for node in tree.body)

        # 捕获 print 输出（在后台线程内重定向 sys.stdout，执行结束恢复）
        buf = io.StringIO()
        old_stdout = sys.stdout
        self._stdout_buf = buf
        self._stdout_pos = 0
        self.call_stack = []
        self._frame_ids = []
        sys.stdout = _ThreadStdout(threading.get_ident(), buf, old_stdout)
        try:
            if has_solve:
                self._run_solve_mode(compiled, env, setup, entry)
            else:
                self._run_script_mode(tree, compiled, env)
        finally:
            if isinstance(sys.stdout, _ThreadStdout):
                sys.stdout = old_stdout
            self._stdout_buf = None
            self.call_stack = []
            self._frame_ids = []

    def _emit(self, evt):
        """事件入队，并附带自上个事件以来的 print 输出（stdout）。"""
        if self._stdout_buf is not None:
            text = self._stdout_buf.getvalue()
            if len(text) > self._stdout_pos:
                evt['stdout'] = text[self._stdout_pos:]
                self._stdout_pos = len(text)
        self.q.put(evt)

    def _run_solve_mode(self, compiled, env, setup, entry):
        """函数模式：执行代码拿到 solve，推断环境后以 solve 为入口逐步执行。

        与旧版的区别：不再只追踪 solve 自己的字节码——solve 内部调用的自定义
        辅助函数、递归调用都会进入调用栈并产生 call / line / return 事件。
        """
        try:
            exec(compiled, env)
        except Exception as e:
            self._emit({'type': 'error',
                        'message': '代码运行失败：%s: %s' % (type(e).__name__, e)})
            return

        fn = env.get('solve')
        if not callable(fn):
            self._emit({'type': 'error',
                        'message': '代码里没有定义 solve 函数'})
            return

        if setup is None or entry is None:
            auto_setup, auto_entry = infer_setup_and_entry(fn, env)
            setup = auto_setup if setup is None else setup
            entry = auto_entry if entry is None else entry

        if setup:
            try:
                exec(compile(setup, '<setup>', 'exec'), env)
            except Exception as e:
                self._emit({'type': 'error',
                            'message': '准备代码执行失败：%s: %s'
                                       % (type(e).__name__, e)})
                return

        self.code_obj = fn.__code__

        def on_outer_return(frame, arg):
            # 只有最外层 solve 返回才放 done；递归内层 / 辅助函数只发 return 事件
            result = self._serialize_value(arg)
            self._emit({'type': 'done',
                        'result': result,
                        'vars': self._snapshot_vars(frame)})

        old_trace = sys.gettrace()
        tracer = self._make_tracer(on_outer_return)
        sys.settrace(tracer)
        try:
            eval(entry, env)
        except _StopExecution:
            self._emit({'type': 'stopped'})
        except Exception as e:
            self._emit({'type': 'error',
                        'message': '%s: %s' % (type(e).__name__, e)})
        finally:
            sys.settrace(old_trace)

    def _run_script_mode(self, tree, compiled, env):
        """任意代码模式：逐步执行整个文件（顶层语句 + 所有自定义函数/递归调用）。"""
        if not tree.body:
            self.q.put({'type': 'error',
                        'message': '代码为空，请输入要运行的 Python 代码'})
            return

        # 用到 ListNode / build_list 但没定义时，自动注入链表环境，
        # 方便直接写链表代码（例如 head = build_list(nums)）
        defines_listnode = any(isinstance(node, ast.ClassDef)
                               and node.name == 'ListNode'
                               for node in tree.body)
        defines_build_list = any(isinstance(node, ast.FunctionDef)
                                 and node.name == 'build_list'
                                 for node in tree.body)
        used_names = {node.id for node in ast.walk(tree)
                      if isinstance(node, ast.Name)}
        uses_listnode = 'ListNode' in used_names
        uses_build_list = 'build_list' in used_names
        if (uses_listnode or uses_build_list) and not defines_listnode:
            try:
                exec(compile(_LISTNODE_SETUP, '<setup>', 'exec'), env)
            except Exception as e:
                self.q.put({'type': 'error',
                            'message': '准备代码执行失败：%s: %s'
                                       % (type(e).__name__, e)})
                return
        elif uses_build_list and not defines_build_list:
            try:
                exec(compile(_BUILD_LIST_SETUP, '<setup>', 'exec'), env)
            except Exception as e:
                self.q.put({'type': 'error',
                            'message': '准备代码执行失败：%s: %s'
                                       % (type(e).__name__, e)})
                return

        self.code_obj = compiled
        old_trace = sys.gettrace()
        tracer = self._make_tracer(None)
        sys.settrace(tracer)
        try:
            exec(compiled, env)
        except _StopExecution:
            self._emit({'type': 'stopped'})
            return
        except Exception as e:
            self._emit({'type': 'error',
                        'message': '%s: %s' % (type(e).__name__, e)})
            return
        finally:
            sys.settrace(old_trace)

        # 整个文件执行完毕（模块级变量都在 env 里）
        self._emit({'type': 'done',
                    'result': None,
                    'vars': self._snapshot_mapping(env)})

    # ---------- 通用追踪辅助（call / line / return） ----------

    def _make_tracer(self, on_outer_return=None):
        """构造 sys.settrace 追踪器。

        - 只追踪本次用户代码（co_filename == '<algo>'），标准库/准备代码不进入；
        - 顶层模块帧不压调用栈，只逐行暂停；
        - 任意用户函数进入压栈并发出 call 事件，返回弹栈并发出 return 事件；
        - solve 模式：最外层 solve 返回时回调 on_outer_return 发出 done。
        """
        def local_tracer(frame, event, arg):
            if self.stop_flag.is_set():
                raise _StopExecution()
            code = frame.f_code
            if event == 'line':
                self._pause(frame)
            elif event == 'return' and code.co_name != '<module>':
                is_outer = (
                    on_outer_return is not None
                    and code is self.code_obj
                    and len(self.call_stack) == 1
                )
                self._pop_frame(frame, arg)
                if is_outer:
                    on_outer_return(frame, arg)
            return local_tracer

        def global_tracer(frame, event, arg):
            code = frame.f_code
            if code.co_filename != '<algo>':
                return None
            if self.stop_flag.is_set():
                raise _StopExecution()
            if event == 'call' and code.co_name != '<module>':
                self._push_frame(frame)
            return local_tracer

        return global_tracer

    def _push_frame(self, frame):
        code = frame.f_code
        fid = id(frame)
        if fid in self._frame_ids:      # 生成器恢复等场景：不重复压栈
            return
        args = self._snapshot_mapping({
            name: frame.f_locals.get(name)
            for name in self._argument_names(code)
        })
        entry = {'func': code.co_name, 'args': args, 'lineno': frame.f_lineno}
        self.call_stack.append(entry)
        self._frame_ids.append(fid)
        self._emit({'type': 'call',
                    'func': entry['func'],
                    'lineno': frame.f_lineno,
                    'args': args,
                    'vars': self._snapshot_vars(frame),
                    'call_stack': self._snapshot_call_stack()})

    def _pop_frame(self, frame, arg):
        fid = id(frame)
        if fid not in self._frame_ids:
            return None
        while self._frame_ids and self._frame_ids[-1] != fid:
            self._frame_ids.pop()
            self.call_stack.pop()
        self._frame_ids.pop()
        entry = self.call_stack.pop()
        result = self._serialize_value(arg)
        self._emit({'type': 'return',
                    'func': entry['func'],
                    'lineno': frame.f_lineno,
                    'result': result,
                    'result_text': fmt_value(result),
                    'vars': self._snapshot_vars(frame),
                    'call_stack': self._snapshot_call_stack()})
        return entry

    def _snapshot_call_stack(self):
        return [{'func': f['func'], 'args': dict(f.get('args') or {}),
                 'lineno': f.get('lineno', 0)}
                for f in self.call_stack]

    @staticmethod
    def _argument_names(code):
        total = code.co_argcount + code.co_kwonlyargcount
        names = list(code.co_varnames[:total])
        idx = total
        if code.co_flags & 0x04 and idx < len(code.co_varnames):   # *args
            names.append(code.co_varnames[idx])
            idx += 1
        if code.co_flags & 0x08 and idx < len(code.co_varnames):   # **kwargs
            names.append(code.co_varnames[idx])
        return names

    @staticmethod
    def _serialize_value(v):
        """把函数返回值转成可 JSON 传输的展示值。"""
        if isinstance(v, (int, float, str, bool)) or v is None:
            return v
        if isinstance(v, (list, tuple)):
            return [_snapshot_elem(x) for x in v]
        if isinstance(v, dict):
            out = {}
            for k, x in list(v.items())[:50]:
                out[str(k)] = x if (isinstance(x, (int, float, str, bool))
                                    or x is None) else str(x)[:80]
            return out
        if _is_listnode(v):
            return _serialize_listnode(v)
        if _is_treenode(v):
            return _serialize_tree(v)
        try:
            return str(v)[:120]
        except Exception:
            return ''

    def _pause(self, frame):
        evt = {'type': 'line',
               'lineno': frame.f_lineno,
               'vars': self._snapshot_vars(frame)}
        if self.call_stack:
            evt['call_stack'] = self._snapshot_call_stack()
        if self.continue_until_breakpoint and frame.f_lineno not in self.breakpoints:
            # 调试“继续”：非断点行照常记录事件（供时间轴 / 回退），但不阻塞暂停
            self._emit(evt)
            return
        self.continue_until_breakpoint = False
        self._emit(evt)
        self.paused.set()           # 通知 GUI：已经暂停，等待放行
        self.resume.wait()          # 阻塞，直到 GUI 点“下一步”
        self.resume.clear()
        self.paused.clear()

    @staticmethod
    def _snapshot_vars(frame):
        return AlgorithmStepper._snapshot_mapping(frame.f_locals)

    @staticmethod
    def _snapshot_mapping(mapping):
        """把变量字典转换成可发给 GUI 的快照（跳过不可绘制对象）。"""
        out = {}
        for k, v in mapping.items():
            if k.startswith('__'):
                continue
            if isinstance(v, (int, float, str, bool)) or v is None:
                out[k] = v
            elif isinstance(v, list):
                out[k] = [_snapshot_elem(x) for x in v]
            elif isinstance(v, tuple):
                out[k] = tuple(_snapshot_elem(x) for x in v)
            elif isinstance(v, dict):
                out[k] = dict(v)
            elif _is_listnode(v):
                out[k] = _serialize_listnode(v)
            elif _is_treenode(v):
                out[k] = _serialize_tree(v)
        return out


# ---------------------------------------------------------------------------
# C++ / Java 真执行引擎（检测本机 MinGW / JDK，编译运行插桩源码逐步回放）
# ---------------------------------------------------------------------------

# 每个 cpp/java 模板一份“插桩源码”：在每条语句前打印
#   @@STEP <模板显示行号> / 变量快照 / @@END
# 结束打印 @@DONE result=... / @@END。快照编码：
#   标量  -> key=3
#   数组  -> key=[1,3,5]
#   链表  -> key=<LL>1,2,3（空链 <LL>；None 输出 key=None）
_CPP_NATIVE_SOURCES = {
    'C++ - 二分查找': r'''#include <bits/stdc++.h>
using namespace std;

struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };

static vector<int> parse_nums(const char* s) {
    vector<int> v;
    if (!s || !*s) return v;
    stringstream ss(s);
    string item;
    while (getline(ss, item, ',')) if (!item.empty()) v.push_back(stoi(item));
    return v;
}
static void dump_nums(const vector<int>& v) {
    cout << "[";
    for (size_t i = 0; i < v.size(); i++) { if (i) cout << ","; cout << v[i]; }
    cout << "]";
}
static void dump_ll(ListNode* h) {
    cout << "<LL>";
    unordered_set<ListNode*> seen;
    ListNode* p = h;
    bool first = true;
    while (p && !seen.count(p)) {
        seen.insert(p);
        if (!first) cout << ",";
        cout << p->val;
        first = false;
        p = p->next;
    }
}
static ListNode* build_list(const vector<int>& v) {
    ListNode dummy(0); ListNode* cur = &dummy;
    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }
    return dummy.next;
}

#define S(n) cout << "@@STEP " << n << "\n"
#define E cout << "@@END\n"
#define P cout << "nums="; dump_nums(nums); cout << "\n"

int main(int argc, char** argv) {
    vector<int> nums = (argc > 1) ? parse_nums(argv[1]) : vector<int>();
    int target = (argc > 2 && argv[2][0]) ? stoi(argv[2]) : 0;

    S(2); P; E;
    int l = 0, r = (int)nums.size() - 1;

    for (;;) {
        S(3); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; E;
        if (!(l <= r)) break;

        S(4); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; E;
        int mid = (l + r) / 2;

        S(5); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; cout << "mid=" << mid << "\n"; E;
        if (nums[mid] == target) {
            S(6); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; cout << "mid=" << mid << "\n"; E;
            cout << "@@DONE result=" << mid << "\n@@END\n";
            return 0;
        }

        S(7); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; cout << "mid=" << mid << "\n"; E;
        if (nums[mid] < target) {
            S(8); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; cout << "mid=" << mid << "\n"; E;
            l = mid + 1;
        } else {
            S(9); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; cout << "mid=" << mid << "\n"; E;
            r = mid - 1;
        }
    }

    S(13); P; cout << "l=" << l << "\n"; cout << "r=" << r << "\n"; E;
    cout << "@@DONE result=-1\n@@END\n";
    return 0;
}
''',
    'C++ - 冒泡排序': r'''#include <bits/stdc++.h>
using namespace std;

struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };

static vector<int> parse_nums(const char* s) {
    vector<int> v;
    if (!s || !*s) return v;
    stringstream ss(s);
    string item;
    while (getline(ss, item, ',')) if (!item.empty()) v.push_back(stoi(item));
    return v;
}
static void dump_nums(const vector<int>& v) {
    cout << "[";
    for (size_t i = 0; i < v.size(); i++) { if (i) cout << ","; cout << v[i]; }
    cout << "]";
}
static void dump_ll(ListNode* h) {
    cout << "<LL>";
    unordered_set<ListNode*> seen;
    ListNode* p = h;
    bool first = true;
    while (p && !seen.count(p)) {
        seen.insert(p);
        if (!first) cout << ",";
        cout << p->val;
        first = false;
        p = p->next;
    }
}
static ListNode* build_list(const vector<int>& v) {
    ListNode dummy(0); ListNode* cur = &dummy;
    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }
    return dummy.next;
}

#define S(n) cout << "@@STEP " << n << "\n"
#define E cout << "@@END\n"
#define P cout << "nums="; dump_nums(nums); cout << "\n"

int main(int argc, char** argv) {
    vector<int> nums = (argc > 1) ? parse_nums(argv[1]) : vector<int>();
    int target = (argc > 2 && argv[2][0]) ? stoi(argv[2]) : 0;

    S(2); P; E;
    int n = (int)nums.size();

    for (int i = 0; ; i++) {
        S(3); P; cout << "n=" << n << "\n"; cout << "i=" << i << "\n"; E;
        if (!(i < n)) break;
        for (int j = 0; ; j++) {
            S(4); P; cout << "n=" << n << "\n"; cout << "i=" << i << "\n"; cout << "j=" << j << "\n"; E;
            if (!(j < n - i - 1)) break;
            S(5); P; cout << "n=" << n << "\n"; cout << "i=" << i << "\n"; cout << "j=" << j << "\n"; E;
            if (nums[j] > nums[j + 1]) {
                S(6); P; cout << "n=" << n << "\n"; cout << "i=" << i << "\n"; cout << "j=" << j << "\n"; E;
                swap(nums[j], nums[j + 1]);
            }
        }
    }

    S(10); P; cout << "n=" << n << "\n"; E;
    cout << "@@DONE result="; dump_nums(nums); cout << "\n@@END\n";
    return 0;
}
''',
    'C++ - 链表反转': r'''#include <bits/stdc++.h>
using namespace std;

struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };

static vector<int> parse_nums(const char* s) {
    vector<int> v;
    if (!s || !*s) return v;
    stringstream ss(s);
    string item;
    while (getline(ss, item, ',')) if (!item.empty()) v.push_back(stoi(item));
    return v;
}
static void dump_ll(ListNode* h) {
    cout << "<LL>";
    unordered_set<ListNode*> seen;
    ListNode* p = h;
    bool first = true;
    while (p && !seen.count(p)) {
        seen.insert(p);
        if (!first) cout << ",";
        cout << p->val;
        first = false;
        p = p->next;
    }
}
static ListNode* build_list(const vector<int>& v) {
    ListNode dummy(0); ListNode* cur = &dummy;
    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }
    return dummy.next;
}

#define S(n) cout << "@@STEP " << n << "\n"
#define E cout << "@@END\n"
#define PL(N, V) cout << N << "="; dump_ll(V); cout << "\n"

int main(int argc, char** argv) {
    vector<int> nums = (argc > 1) ? parse_nums(argv[1]) : vector<int>();
    int target = (argc > 2 && argv[2][0]) ? stoi(argv[2]) : 0;
    ListNode* head = build_list(nums);

    S(2); PL("head", head); E;
    ListNode* prev = nullptr;

    S(3); PL("head", head); PL("prev", prev); E;
    ListNode* cur = head;

    for (;;) {
        S(4); PL("head", head); PL("prev", prev); PL("cur", cur); E;
        if (!cur) break;

        S(5); PL("head", head); PL("prev", prev); PL("cur", cur); E;
        ListNode* nxt = cur->next;

        S(6); PL("head", head); PL("prev", prev); PL("cur", cur); PL("nxt", nxt); E;
        cur->next = prev;

        S(7); PL("head", head); PL("prev", prev); PL("cur", cur); PL("nxt", nxt); E;
        prev = cur;

        S(8); PL("head", head); PL("prev", prev); PL("cur", cur); PL("nxt", nxt); E;
        cur = nxt;
    }

    S(10); PL("head", head); PL("prev", prev); PL("cur", cur); E;
    cout << "@@DONE result="; dump_ll(prev); cout << "\n@@END\n";
    return 0;
}
''',
    'C++ - 合并两个有序链表': r'''#include <bits/stdc++.h>
using namespace std;

struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };

static vector<int> parse_nums(const char* s) {
    vector<int> v;
    if (!s || !*s) return v;
    stringstream ss(s);
    string item;
    while (getline(ss, item, ',')) if (!item.empty()) v.push_back(stoi(item));
    return v;
}
static void dump_ll(ListNode* h) {
    cout << "<LL>";
    unordered_set<ListNode*> seen;
    ListNode* p = h;
    bool first = true;
    while (p && !seen.count(p)) {
        seen.insert(p);
        if (!first) cout << ",";
        cout << p->val;
        first = false;
        p = p->next;
    }
}
static ListNode* build_list(const vector<int>& v) {
    ListNode dummy(0); ListNode* cur = &dummy;
    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }
    return dummy.next;
}

#define S(n) cout << "@@STEP " << n << "\n"
#define E cout << "@@END\n"
#define PL(N, V) cout << N << "="; dump_ll(V); cout << "\n"

int main(int argc, char** argv) {
    vector<int> nums = (argc > 1) ? parse_nums(argv[1]) : vector<int>();
    int target = (argc > 2 && argv[2][0]) ? stoi(argv[2]) : 0;
    vector<int> nums2 = (argc > 3) ? parse_nums(argv[3]) : vector<int>();
    ListNode* head = build_list(nums);
    ListNode* head2 = build_list(nums2);

    S(2); PL("head", head); PL("head2", head2); E;
    ListNode* dummy = new ListNode(0);

    S(3); PL("head", head); PL("head2", head2); PL("dummy", dummy); E;
    ListNode* cur = dummy;

    for (;;) {
        S(4); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
        if (!(head && head2)) break;

        S(5); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
        if (head->val <= head2->val) {
            S(6); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
            cur->next = head;
            S(7); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
            head = head->next;
        } else {
            S(9); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
            cur->next = head2;
            S(10); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
            head2 = head2->next;
        }
        S(12); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
        cur = cur->next;
    }

    S(14); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
    cur->next = head ? head : head2;

    S(15); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E;
    cout << "@@DONE result="; dump_ll(dummy->next); cout << "\n@@END\n";
    return 0;
}
''',
}

_JAVA_NATIVE_SOURCES = {
    'Java - 二分查找': r'''import java.util.*;

public class Main {
    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }
    static int[] nums = new int[0];
    static int target = 0;
    static int[] nums2 = new int[0];
    static ListNode head, head2;

    static int[] parseNums(String s) {
        if (s == null || s.isEmpty()) return new int[0];
        String[] parts = s.split(",");
        int[] v = new int[parts.length];
        for (int i = 0; i < parts.length; i++) v[i] = Integer.parseInt(parts[i].trim());
        return v;
    }
    static ListNode buildList(int[] v) {
        ListNode dummy = new ListNode(0);
        ListNode cur = dummy;
        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }
        return dummy.next;
    }
    static void dumpNums(int[] v) {
        System.out.print("[");
        for (int i = 0; i < v.length; i++) {
            if (i > 0) System.out.print(",");
            System.out.print(v[i]);
        }
        System.out.print("]");
    }
    static void dumpLL(ListNode h) {
        System.out.print("<LL>");
        Set<ListNode> seen = Collections.newSetFromMap(new IdentityHashMap<>());
        ListNode p = h;
        boolean first = true;
        while (p != null && !seen.contains(p)) {
            seen.add(p);
            if (!first) System.out.print(",");
            System.out.print(p.val);
            first = false;
            p = p.next;
        }
    }
    static void S(int n) { System.out.println("@@STEP " + n); }
    static void E() { System.out.println("@@END"); }
    static void PN() { System.out.print("nums="); dumpNums(nums); System.out.println(); }
    static void pl(String name, int v) { System.out.println(name + "=" + v); }
    static void PL(String name, ListNode h) { System.out.print(name + "="); dumpLL(h); System.out.println(); }

    public static void main(String[] args) {
        nums = (args.length > 0) ? parseNums(args[0]) : new int[0];
        target = (args.length > 1 && !args[1].isEmpty()) ? Integer.parseInt(args[1]) : 0;
        nums2 = (args.length > 2) ? parseNums(args[2]) : new int[0];

        S(2); PN(); E();
        int l = 0, r = nums.length - 1;

        for (;;) {
            S(3); PN(); pl("l", l); pl("r", r); E();
            if (!(l <= r)) break;

            S(4); PN(); pl("l", l); pl("r", r); E();
            int mid = (l + r) / 2;

            S(5); PN(); pl("l", l); pl("r", r); pl("mid", mid); E();
            if (nums[mid] == target) {
                S(6); PN(); pl("l", l); pl("r", r); pl("mid", mid); E();
                System.out.println("@@DONE result=" + mid);
                System.out.println("@@END");
                return;
            }

            S(7); PN(); pl("l", l); pl("r", r); pl("mid", mid); E();
            if (nums[mid] < target) {
                S(8); PN(); pl("l", l); pl("r", r); pl("mid", mid); E();
                l = mid + 1;
            } else {
                S(9); PN(); pl("l", l); pl("r", r); pl("mid", mid); E();
                r = mid - 1;
            }
        }

        S(13); PN(); pl("l", l); pl("r", r); E();
        System.out.println("@@DONE result=-1");
        System.out.println("@@END");
    }
}
''',
    'Java - 冒泡排序': r'''import java.util.*;

public class Main {
    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }
    static int[] nums = new int[0];
    static int target = 0;
    static int[] nums2 = new int[0];
    static ListNode head, head2;

    static int[] parseNums(String s) {
        if (s == null || s.isEmpty()) return new int[0];
        String[] parts = s.split(",");
        int[] v = new int[parts.length];
        for (int i = 0; i < parts.length; i++) v[i] = Integer.parseInt(parts[i].trim());
        return v;
    }
    static ListNode buildList(int[] v) {
        ListNode dummy = new ListNode(0);
        ListNode cur = dummy;
        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }
        return dummy.next;
    }
    static void dumpNums(int[] v) {
        System.out.print("[");
        for (int i = 0; i < v.length; i++) {
            if (i > 0) System.out.print(",");
            System.out.print(v[i]);
        }
        System.out.print("]");
    }
    static void dumpLL(ListNode h) {
        System.out.print("<LL>");
        Set<ListNode> seen = Collections.newSetFromMap(new IdentityHashMap<>());
        ListNode p = h;
        boolean first = true;
        while (p != null && !seen.contains(p)) {
            seen.add(p);
            if (!first) System.out.print(",");
            System.out.print(p.val);
            first = false;
            p = p.next;
        }
    }
    static void S(int n) { System.out.println("@@STEP " + n); }
    static void E() { System.out.println("@@END"); }
    static void PN() { System.out.print("nums="); dumpNums(nums); System.out.println(); }
    static void pl(String name, int v) { System.out.println(name + "=" + v); }
    static void PL(String name, ListNode h) { System.out.print(name + "="); dumpLL(h); System.out.println(); }

    public static void main(String[] args) {
        nums = (args.length > 0) ? parseNums(args[0]) : new int[0];
        target = (args.length > 1 && !args[1].isEmpty()) ? Integer.parseInt(args[1]) : 0;
        nums2 = (args.length > 2) ? parseNums(args[2]) : new int[0];

        S(2); PN(); E();
        int n = nums.length;

        for (int i = 0; ; i++) {
            S(3); PN(); pl("n", n); pl("i", i); E();
            if (!(i < n)) break;
            for (int j = 0; ; j++) {
                S(4); PN(); pl("n", n); pl("i", i); pl("j", j); E();
                if (!(j < n - i - 1)) break;
                S(5); PN(); pl("n", n); pl("i", i); pl("j", j); E();
                if (nums[j] > nums[j + 1]) {
                    S(6); PN(); pl("n", n); pl("i", i); pl("j", j); E();
                    int temp = nums[j];
                    nums[j] = nums[j + 1];
                    nums[j + 1] = temp;
                }
            }
        }

        S(10); PN(); pl("n", n); E();
        System.out.print("@@DONE result="); dumpNums(nums); System.out.println();
        System.out.println("@@END");
    }
}
''',
    'Java - 链表反转': r'''import java.util.*;

public class Main {
    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }
    static int[] nums = new int[0];
    static int target = 0;
    static int[] nums2 = new int[0];
    static ListNode head, head2;

    static int[] parseNums(String s) {
        if (s == null || s.isEmpty()) return new int[0];
        String[] parts = s.split(",");
        int[] v = new int[parts.length];
        for (int i = 0; i < parts.length; i++) v[i] = Integer.parseInt(parts[i].trim());
        return v;
    }
    static ListNode buildList(int[] v) {
        ListNode dummy = new ListNode(0);
        ListNode cur = dummy;
        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }
        return dummy.next;
    }
    static void dumpLL(ListNode h) {
        System.out.print("<LL>");
        Set<ListNode> seen = Collections.newSetFromMap(new IdentityHashMap<>());
        ListNode p = h;
        boolean first = true;
        while (p != null && !seen.contains(p)) {
            seen.add(p);
            if (!first) System.out.print(",");
            System.out.print(p.val);
            first = false;
            p = p.next;
        }
    }
    static void S(int n) { System.out.println("@@STEP " + n); }
    static void E() { System.out.println("@@END"); }
    static void PL(String name, ListNode h) { System.out.print(name + "="); dumpLL(h); System.out.println(); }

    public static void main(String[] args) {
        nums = (args.length > 0) ? parseNums(args[0]) : new int[0];
        target = (args.length > 1 && !args[1].isEmpty()) ? Integer.parseInt(args[1]) : 0;
        nums2 = (args.length > 2) ? parseNums(args[2]) : new int[0];
        head = buildList(nums);

        S(2); PL("head", head); E();
        ListNode prev = null;

        S(3); PL("head", head); PL("prev", prev); E();
        ListNode cur = head;

        for (;;) {
            S(4); PL("head", head); PL("prev", prev); PL("cur", cur); E();
            if (cur == null) break;

            S(5); PL("head", head); PL("prev", prev); PL("cur", cur); E();
            ListNode nxt = cur.next;

            S(6); PL("head", head); PL("prev", prev); PL("cur", cur); PL("nxt", nxt); E();
            cur.next = prev;

            S(7); PL("head", head); PL("prev", prev); PL("cur", cur); PL("nxt", nxt); E();
            prev = cur;

            S(8); PL("head", head); PL("prev", prev); PL("cur", cur); PL("nxt", nxt); E();
            cur = nxt;
        }

        S(10); PL("head", head); PL("prev", prev); PL("cur", cur); E();
        System.out.print("@@DONE result="); dumpLL(prev); System.out.println();
        System.out.println("@@END");
    }
}
''',
    'Java - 合并两个有序链表': r'''import java.util.*;

public class Main {
    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }
    static int[] nums = new int[0];
    static int target = 0;
    static int[] nums2 = new int[0];
    static ListNode head, head2;

    static int[] parseNums(String s) {
        if (s == null || s.isEmpty()) return new int[0];
        String[] parts = s.split(",");
        int[] v = new int[parts.length];
        for (int i = 0; i < parts.length; i++) v[i] = Integer.parseInt(parts[i].trim());
        return v;
    }
    static ListNode buildList(int[] v) {
        ListNode dummy = new ListNode(0);
        ListNode cur = dummy;
        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }
        return dummy.next;
    }
    static void dumpLL(ListNode h) {
        System.out.print("<LL>");
        Set<ListNode> seen = Collections.newSetFromMap(new IdentityHashMap<>());
        ListNode p = h;
        boolean first = true;
        while (p != null && !seen.contains(p)) {
            seen.add(p);
            if (!first) System.out.print(",");
            System.out.print(p.val);
            first = false;
            p = p.next;
        }
    }
    static void S(int n) { System.out.println("@@STEP " + n); }
    static void E() { System.out.println("@@END"); }
    static void PL(String name, ListNode h) { System.out.print(name + "="); dumpLL(h); System.out.println(); }

    public static void main(String[] args) {
        nums = (args.length > 0) ? parseNums(args[0]) : new int[0];
        target = (args.length > 1 && !args[1].isEmpty()) ? Integer.parseInt(args[1]) : 0;
        nums2 = (args.length > 2) ? parseNums(args[2]) : new int[0];
        head = buildList(nums);
        head2 = buildList(nums2);

        S(2); PL("head", head); PL("head2", head2); E();
        ListNode dummy = new ListNode(0);

        S(3); PL("head", head); PL("head2", head2); PL("dummy", dummy); E();
        ListNode cur = dummy;

        for (;;) {
            S(4); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
            if (!(head != null && head2 != null)) break;

            S(5); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
            if (head.val <= head2.val) {
                S(6); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
                cur.next = head;
                S(7); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
                head = head.next;
            } else {
                S(9); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
                cur.next = head2;
                S(10); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
                head2 = head2.next;
            }
            S(12); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
            cur = cur.next;
        }

        S(14); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
        cur.next = (head != null) ? head : head2;

        S(15); PL("head", head); PL("head2", head2); PL("dummy", dummy); PL("cur", cur); E();
        System.out.print("@@DONE result="); dumpLL(dummy.next); System.out.println();
        System.out.println("@@END");
    }
}
''',
}


_compiler_cache = {}
_java_runner_cache = {'checked': False, 'exe': None}

# 常见 JDK 安装位置（Windows），PATH 里的 javapath shim 损坏时也能找到
_JAVA_CANDIDATE_GLOBS = [
    r'D:\Java\*\bin\javac.exe',
    r'C:\Program Files\Java\*\bin\javac.exe',
    r'C:\Program Files (x86)\Java\*\bin\javac.exe',
    r'C:\Program Files\Eclipse Adoptium\*\bin\javac.exe',
    r'C:\Program Files\Microsoft\*\bin\javac.exe',
]


def _probe_tool(exe, arg):
    try:
        proc = subprocess.run([exe, arg], capture_output=True, timeout=15)
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _find_compiler(lang):
    """返回可用的编译器路径；找不到或不可运行返回 None（带缓存）。"""
    if lang in _compiler_cache:
        return _compiler_cache[lang]
    if lang == 'cpp':
        candidates = [shutil.which('g++')]
        arg = '--version'
    else:
        candidates = [shutil.which('javac')]
        for pat in _JAVA_CANDIDATE_GLOBS:
            candidates.extend(glob.glob(pat))
        arg = '-version'
    seen = set()
    for exe in candidates:
        if not exe or exe in seen:
            continue
        seen.add(exe)
        if _probe_tool(exe, arg):
            _compiler_cache[lang] = exe
            return exe
    _compiler_cache[lang] = None
    return None


def _find_java_runner():
    """返回可用的 java.exe；优先与 javac 同目录，其次 PATH 与常见目录。"""
    if _java_runner_cache['checked']:
        return _java_runner_cache['exe']
    candidates = []
    javac = _find_compiler('java')
    if javac:
        candidates.append(os.path.join(os.path.dirname(javac), 'java.exe'))
    candidates.append(shutil.which('java'))
    for pat in _JAVA_CANDIDATE_GLOBS:
        candidates.extend(p.replace('javac.exe', 'java.exe')
                          for p in glob.glob(pat))
    seen = set()
    for exe in candidates:
        if not exe or exe in seen:
            continue
        seen.add(exe)
        if _probe_tool(exe, '-version'):
            _java_runner_cache['checked'] = True
            _java_runner_cache['exe'] = exe
            return exe
    _java_runner_cache['checked'] = True
    return None


# ---------------------------------------------------------------------------
# C++ / Java 自定义代码：包装 + 逐行插桩生成完整可回放程序
# ---------------------------------------------------------------------------

_CPP_PROGRAM_PRE = r'''#include <bits/stdc++.h>
using namespace std;

struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };

static vector<int> parse_nums(const char* s) {
    vector<int> v;
    if (!s || !*s) return v;
    stringstream ss(s);
    string item;
    while (getline(ss, item, ',')) if (!item.empty()) v.push_back(stoi(item));
    return v;
}
static void dump_nums(const vector<int>& v) {
    cout << "[";
    for (size_t i = 0; i < v.size(); i++) { if (i) cout << ","; cout << v[i]; }
    cout << "]";
}
static void dump_ll(ListNode* h) {
    cout << "<LL>";
    unordered_set<ListNode*> seen;
    ListNode* p = h;
    bool first = true;
    while (p && !seen.count(p)) {
        seen.insert(p);
        if (!first) cout << ",";
        cout << p->val;
        first = false;
        p = p->next;
    }
}
static ListNode* build_list(const vector<int>& v) {
    ListNode dummy(0); ListNode* cur = &dummy;
    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }
    return dummy.next;
}
'''

_CPP_LISTNODE_ONLY = r'''struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };
'''

_CPP_BUILD_ONLY = r'''static ListNode* build_list(const vector<int>& v) {
    ListNode dummy(0); ListNode* cur = &dummy;
    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }
    return dummy.next;
}
'''

_JAVA_PROGRAM_PRE = r'''import java.util.*;

public class Main {
    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }

    static int[] parseNums(String s) {
        if (s == null || s.isEmpty()) return new int[0];
        String[] parts = s.split(",");
        int[] v = new int[parts.length];
        for (int i = 0; i < parts.length; i++) v[i] = Integer.parseInt(parts[i].trim());
        return v;
    }
    static ListNode buildList(int[] v) {
        ListNode dummy = new ListNode(0);
        ListNode cur = dummy;
        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }
        return dummy.next;
    }
    static void dumpNums(int[] v) {
        System.out.print("[");
        for (int i = 0; i < v.length; i++) {
            if (i > 0) System.out.print(",");
            System.out.print(v[i]);
        }
        System.out.print("]");
    }
    static void dumpLL(ListNode h) {
        System.out.print("<LL>");
        Set<ListNode> seen = Collections.newSetFromMap(new IdentityHashMap<>());
        ListNode p = h;
        boolean first = true;
        while (p != null && !seen.contains(p)) {
            seen.add(p);
            if (!first) System.out.print(",");
            System.out.print(p.val);
            first = false;
            p = p.next;
        }
    }
    static void S(int n) { System.out.println("@@STEP " + n); }
    static void E() { System.out.println("@@END"); }
    static void PN(String name, int[] v) { System.out.print(name + "="); dumpNums(v); System.out.println(); }
    static void pl(String name, int v) { System.out.println(name + "=" + v); }
    static void pl(String name, long v) { System.out.println(name + "=" + v); }
    static void pl(String name, double v) { System.out.println(name + "=" + v); }
    static void pl(String name, boolean v) { System.out.println(name + "=" + v); }
    static void pl(String name, char v) { System.out.println(name + "=" + v); }
    static void pl(String name, String v) { System.out.println(name + "=" + v); }
    static void PL(String name, ListNode h) { System.out.print(name + "="); dumpLL(h); System.out.println(); }
'''

_JAVA_LISTNODE_ONLY = r'''    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }
'''

_JAVA_BUILD_ONLY = r'''    static ListNode buildList(int[] v) {
        ListNode dummy = new ListNode(0);
        ListNode cur = dummy;
        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }
        return dummy.next;
    }
'''


def _classify_param(type_):
    """参数类型 -> array / ll / scalar。"""
    t = type_.replace(' ', '')
    if 'vector' in t or '[]' in t:
        return 'array'
    if 'ListNode' in t:
        return 'll'
    return 'scalar'


def _classify_return(type_):
    t = type_.replace(' ', '')
    if t == 'void':
        return 'void'
    if 'vector' in t or '[]' in t:
        return 'array'
    if 'ListNode' in t:
        return 'll'
    return 'int'


def _strip_java_modifiers(head):
    return re.sub(r'\b(public|private|protected|static|final|synchronized|abstract)\b',
                  '', head).strip()


def _parse_signature(lang, code):
    """返回 (sig_i, brace_i, end_i, ret_type, params[(type,name)]) 或 (None, 错误)。"""
    m = re.search(r'\bsolve\s*\(', code)
    if not m:
        return None, '代码里没有定义 solve 函数'
    paren_start = m.end() - 1
    paren_end = code.find(')', paren_start)
    if paren_end == -1:
        return None, 'solve 签名不完整（缺少右括号）'
    line_start = code.rfind('\n', 0, m.start()) + 1
    sig_line = code[line_start:code.find('\n', m.start())
                    if code.find('\n', m.start()) != -1 else len(code)]
    head = code[line_start:m.start()].strip()
    if lang == 'java':
        head = _strip_java_modifiers(head)
    if not head:
        return None, '无法解析 solve 的返回类型'

    params = []
    params_str = code[paren_start + 1:paren_end].strip()
    if params_str:
        for part in params_str.split(','):
            part = part.strip()
            pm = re.match(r'^(.+?)\s+([A-Za-z_]\w*)$', part)
            if not pm:
                return None, '无法解析参数：%s' % part
            params.append((pm.group(1).strip(), pm.group(2)))

    lines = code.split('\n')
    sig_i = code[:m.start()].count('\n')
    brace_i = None
    for j in range(sig_i, len(lines)):
        if '{' in lines[j]:
            brace_i = j
            break
    if brace_i is None:
        return None, '找不到 solve 函数体的 {'
    depth = 0
    end_i = None
    for j in range(brace_i, len(lines)):
        start_col = lines[j].find('{') if j == brace_i else 0
        for k in range(start_col, len(lines[j])):
            ch = lines[j][k]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end_i = j
                    break
        if end_i is not None:
            break
    if end_i is None:
        return None, '找不到 solve 函数体的 }'
    return (sig_i, brace_i, end_i, head, params), None


def _statement_complete(text):
    """判断累计的语句文本是否完整（启发式，忽略字符串内的括号）。"""
    s = text.strip()
    if not s:
        return True
    if s.startswith('//') or s.startswith('#'):
        return True
    if s.endswith(','):
        return False
    depth = 0
    for ch in s:
        if ch == '(' or ch == '[':
            depth += 1
        elif ch == ')' or ch == ']':
            depth -= 1
    if depth > 0:
        return False
    if s.endswith('{'):
        return True
    return True


def _make_step_lines(lang, lineno, params):
    if lang == 'cpp':
        out = ['cout << "@@STEP %d" << "\\n";' % lineno]
        for _type, name in params:
            kind = _classify_param(_type)
            if kind == 'array':
                out.append('cout << "%s="; dump_nums(%s); cout << "\\n";'
                           % (name, name))
            elif kind == 'll':
                out.append('cout << "%s="; dump_ll(%s); cout << "\\n";'
                           % (name, name))
            else:
                out.append('cout << "%s=" << %s << "\\n";' % (name, name))
        out.append('cout << "@@END" << "\\n";')
        return out
    out = ['S(%d);' % lineno]
    for _type, name in params:
        kind = _classify_param(_type)
        if kind == 'array':
            out.append('PN("%s", %s);' % (name, name))
        elif kind == 'll':
            out.append('PL("%s", %s);' % (name, name))
        else:
            out.append('pl("%s", %s);' % (name, name))
    out.append('E();')
    return out


def _instrument_body(lang, body_lines, first_lineno, params):
    """在每条语句前插入打印块；返回插桩后的代码行。"""
    out = []
    buf = []
    buf_start = None

    def flush_buf():
        if buf:
            out.extend(_make_step_lines(lang, buf_start, params))
            out.extend(buf)
            buf.clear()

    for i, raw in enumerate(body_lines):
        lineno = first_lineno + i
        s = raw.strip()
        if not s:
            out.append(raw)
            continue
        if s.startswith('//') or s.startswith('#'):
            out.append(raw)
            continue
        if s.startswith('}') or s == '{':
            # 跳过纯 } 与 } else / } else if 行：
            # Java 不允许在 return 后插入不可达语句，这类行不插桩
            out.append(raw)
            continue
        if buf:
            buf.append(raw)
            if _statement_complete('\n'.join(buf)):
                flush_buf()
        else:
            if _statement_complete(raw):
                out.extend(_make_step_lines(lang, lineno, params))
                out.append(raw)
            else:
                buf = [raw]
                buf_start = lineno
    if buf:
        flush_buf()
    return out


def _gen_cpp_main(params, ret_kind):
    decl = []
    call_args = []
    arr_idx = 0
    ll_idx = 0
    for _type, name in params:
        kind = _classify_param(_type)
        if kind == 'array':
            src = '__nums' if arr_idx == 0 else '__nums2'
            decl.append('vector<int> %s = %s;' % (name, src))
            arr_idx += 1
        elif kind == 'll':
            src = '__nums' if ll_idx == 0 else '__nums2'
            decl.append('ListNode* %s = build_list(%s);' % (name, src))
            ll_idx += 1
        else:
            decl.append('int %s = __target;' % name)
        call_args.append(name)

    call = 'solve(%s)' % ', '.join(call_args) if call_args else 'solve()'
    if ret_kind == 'void':
        tail = ['%s;' % call,
                'cout << "@@DONE" << "\\n";']
    elif ret_kind == 'll':
        tail = ['ListNode* result = %s;' % call,
                'cout << "@@DONE result="; dump_ll(result); cout << "\\n";']
    elif ret_kind == 'array':
        tail = ['vector<int> result = %s;' % call,
                'cout << "@@DONE result="; dump_nums(result); cout << "\\n";']
    else:
        tail = ['int result = %s;' % call,
                'cout << "@@DONE result=" << result << "\\n";']
    # @@DONE 之后、@@END 之前附带 solve 参数最终快照，前端完成后仍能显示最终状态
    tail.extend(_param_dump_lines('cpp', params))
    tail.append('cout << "@@END" << "\\n";')
    return ('int main(int argc, char** argv) {\n'
            '    vector<int> __nums = (argc > 1) ? parse_nums(argv[1]) : vector<int>();\n'
            '    int __target = (argc > 2 && argv[2][0]) ? stoi(argv[2]) : 0;\n'
            '    vector<int> __nums2 = (argc > 3) ? parse_nums(argv[3]) : vector<int>();\n'
            + ''.join('    %s\n' % d for d in decl)
            + ''.join('    %s\n' % t for t in tail)
            + '    return 0;\n'
            + '}\n')


def _gen_java_main(params, ret_kind):
    decl = []
    call_args = []
    arr_idx = 0
    ll_idx = 0
    for _type, name in params:
        kind = _classify_param(_type)
        if kind == 'array':
            src = '__nums' if arr_idx == 0 else '__nums2'
            decl.append('int[] %s = %s;' % (name, src))
            arr_idx += 1
        elif kind == 'll':
            src = '__nums' if ll_idx == 0 else '__nums2'
            decl.append('ListNode %s = buildList(%s);' % (name, src))
            ll_idx += 1
        else:
            decl.append('int %s = __target;' % name)
        call_args.append(name)

    call = 'solve(%s)' % ', '.join(call_args) if call_args else 'solve()'
    if ret_kind == 'void':
        tail = ['%s;' % call,
                'System.out.println("@@DONE");']
    elif ret_kind == 'll':
        tail = ['ListNode result = %s;' % call,
                'System.out.print("@@DONE result="); dumpLL(result); System.out.println();']
    elif ret_kind == 'array':
        tail = ['int[] result = %s;' % call,
                'System.out.print("@@DONE result="); dumpNums(result); System.out.println();']
    else:
        tail = ['int result = %s;' % call,
                'System.out.println("@@DONE result=" + result);']
    # @@DONE 之后、@@END 之前附带 solve 参数最终快照，前端完成后仍能显示最终状态
    tail.extend(_param_dump_lines('java', params))
    tail.append('System.out.println("@@END");')
    return ('    public static void main(String[] args) {\n'
            '        int[] __nums = (args.length > 0) ? parseNums(args[0]) : new int[0];\n'
            '        int __target = (args.length > 1 && !args[1].isEmpty()) ? Integer.parseInt(args[1]) : 0;\n'
            '        int[] __nums2 = (args.length > 2) ? parseNums(args[2]) : new int[0];\n'
            + ''.join('        %s\n' % d for d in decl)
            + ''.join('        %s\n' % t for t in tail)
            + '    }\n'
            + '}\n')


# ---------- C++ / Java 多函数解析与插桩（含辅助函数调用追踪） ----------

def _strip_code_line(line, state):
    """去掉一行里的注释与字符串/字符字面量内容，用于括号与函数头解析。

    state 为 {'block': bool} 跨行块注释状态。
    """
    out = []
    i = 0
    n = len(line)
    while i < n:
        if state['block']:
            j = line.find('*/', i)
            if j < 0:
                return ''.join(out)
            state['block'] = False
            i = j + 2
            continue
        c = line[i]
        if c == '/' and i + 1 < n and line[i + 1] == '/':
            break
        if c == '/' and i + 1 < n and line[i + 1] == '*':
            state['block'] = True
            i += 2
            continue
        if c in '"\'':
            quote = c
            out.append(' ')
            i += 1
            while i < n:
                if line[i] == '\\':
                    i += 2
                    continue
                if line[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def _split_top(text, sep=','):
    """按顶层分隔符切分（忽略 () [] <> {} 内的分隔符）。"""
    parts = []
    buf = ''
    depth = 0
    for ch in text:
        if ch in '(<[{':
            depth += 1
        elif ch in ')>]}':
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            parts.append(buf)
            buf = ''
        else:
            buf += ch
    if buf.strip():
        parts.append(buf)
    return [p.strip() for p in parts if p.strip()]


_JAVA_MODIFIERS_RE = re.compile(
    r'\b(public|private|protected|static|final|synchronized|abstract|native|strictfp)\b')


def _parse_param_list(params_str):
    """解析 C++/Java 参数列表字符串 -> [(type, name)]；失败返回 None。"""
    params = []
    for part in _split_top(params_str):
        part = re.sub(r'=.*$', '', part).strip()
        if not part or part == 'void':
            continue
        p = re.sub(r'^(?:const|final)\s+', '', part)
        m = re.match(r'^(.*?)([A-Za-z_]\w*)$', p)
        if not m or not m.group(1).strip():
            return None
        params.append((m.group(1).strip(), m.group(2)))
    return params


_CPP_FUNC_SKIP_HEAD = re.compile(
    r'^\s*(?:if|else|for|while|switch|catch|do|return|struct|class|enum|typedef|using|namespace|template)\b')


def _parse_functions(lang, code):
    """解析代码里所有顶层函数 / 方法定义（保持原始行号）。

    返回 funcs 列表，每项：
      name / ret_raw / ret_kind / params /
      header_start（签名首行下标）/ brace_i（含 { 的行）/ end_i（配对 } 的行）
    """
    lines = code.split('\n')
    funcs = []
    state = {'block': False}
    clean_lines = [_strip_code_line(l, state) for l in lines]
    depth = 0
    i = 0
    n = len(lines)
    while i < n:
        clean = clean_lines[i].strip()
        if depth > 0:
            depth += clean.count('{') - clean.count('}')
            i += 1
            continue
        if '(' in clean and not clean.startswith('#') \
                and not _CPP_FUNC_SKIP_HEAD.match(clean):
            start_i = i
            acc = []
            j = i
            found_brace = False
            aborted = False
            paren = 0
            while j < n and j < i + 10:
                cl = clean_lines[j].strip()
                acc.append(cl)
                paren += cl.count('(') - cl.count(')')
                if '{' in cl and paren <= 0:
                    found_brace = True
                    break
                if ';' in cl and paren <= 0:
                    aborted = True
                    break
                j += 1
            if found_brace and not aborted:
                header = ' '.join(acc)
                before = header[:header.find('{')].strip()
                m = re.match(
                    r'^(.*?)\b([A-Za-z_]\w*)\s*\(([^()]*)\)\s*'
                    r'(?:const\s*|override\s*|noexcept\s*|throws\s+[\w.,\s]+)?$',
                    before)
                if m:
                    prefix = m.group(1).strip()
                    fname = m.group(2)
                    if prefix and not re.search(
                            r'\b(if|for|while|switch|catch|return|sizeof|elif|else)\b',
                            prefix):
                        if lang == 'java':
                            ret_raw = _JAVA_MODIFIERS_RE.sub('', prefix).strip()
                        else:
                            ret_raw = re.sub(
                                r'\b(static|inline|constexpr|virtual|extern|const)\b',
                                '', prefix).strip()
                        params = _parse_param_list(m.group(3)) if ret_raw else None
                        if ret_raw and params is not None:
                            brace_i = start_i + len(acc) - 1
                            d = 0
                            started = False
                            end_i = None
                            for k in range(brace_i, n):
                                cl = clean_lines[k]
                                if k == brace_i:
                                    pos = cl.find('{')
                                    cl = cl[pos:] if pos >= 0 else '{' + cl
                                for ch in cl:
                                    if ch == '{':
                                        d += 1
                                        started = True
                                    elif ch == '}':
                                        d -= 1
                                        if started and d == 0:
                                            end_i = k
                                            break
                                if end_i is not None:
                                    break
                            if end_i is not None and end_i > start_i:
                                funcs.append({
                                    'name': fname,
                                    'ret_raw': ret_raw,
                                    'ret_kind': _classify_return(ret_raw),
                                    'params': params,
                                    'header_start': start_i,
                                    'brace_i': brace_i,
                                    'end_i': end_i,
                                })
                                i = end_i + 1
                                continue
        depth += clean.count('{') - clean.count('}')
        i += 1
    return funcs


def _param_dump_lines(lang, params):
    """生成打印函数参数快照的语句列表（按参数类型选择标量/数组/链表输出）。"""
    out = []
    if lang == 'cpp':
        for _type, name in params:
            kind = _classify_param(_type)
            if kind == 'array':
                out.append('cout << "%s="; dump_nums(%s); cout << "\\n";'
                           % (name, name))
            elif kind == 'll':
                out.append('cout << "%s="; dump_ll(%s); cout << "\\n";'
                           % (name, name))
            else:
                out.append('cout << "%s=" << %s << "\\n";' % (name, name))
    else:
        for _type, name in params:
            kind = _classify_param(_type)
            if kind == 'array':
                out.append('PN("%s", %s);' % (name, name))
            elif kind == 'll':
                out.append('PL("%s", %s);' % (name, name))
            else:
                out.append('pl("%s", %s);' % (name, name))
    return out


def _make_call_lines(lang, fn):
    """函数入口打印 @@CALL 块（函数名 + 定义行号 + 入口参数快照）。"""
    name = fn['name']
    def_line = fn['header_start'] + 1
    dump = _param_dump_lines(lang, fn['params'])
    if lang == 'cpp':
        return (['cout << "@@CALL %s %d" << "\\n";' % (name, def_line)]
                + dump + ['cout << "@@END" << "\\n";'])
    return (['System.out.println("@@CALL %s %d");' % (name, def_line)]
            + dump + ['System.out.println("@@END");'])


def _make_return_lines(lang, fn, result_expr, inline=False):
    """生成返回事件打印语句；result_expr=None 表示无返回值（void / return;）。"""
    name = fn['name']
    kind = fn['ret_kind']
    dump = _param_dump_lines(lang, fn['params'])
    if lang == 'cpp':
        stmts = ['cout << "@@RET %s" << "\\n";' % name]
        if result_expr is None:
            stmts.append('cout << "@@result=" << "\\n";')
        elif kind == 'array':
            stmts.append('cout << "@@result="; dump_nums(%s); cout << "\\n";'
                         % result_expr)
        elif kind == 'll':
            stmts.append('cout << "@@result="; dump_ll(%s); cout << "\\n";'
                         % result_expr)
        else:
            stmts.append('cout << "@@result=" << %s << "\\n";' % result_expr)
        stmts.extend(dump)
        stmts.append('cout << "@@END" << "\\n";')
    else:
        stmts = ['System.out.println("@@RET %s");' % name]
        if result_expr is None:
            stmts.append('System.out.print("@@result="); System.out.println();')
        elif kind == 'array':
            stmts.append('System.out.print("@@result="); dumpNums(%s); '
                         'System.out.println();' % result_expr)
        elif kind == 'll':
            stmts.append('System.out.print("@@result="); dumpLL(%s); '
                         'System.out.println();' % result_expr)
        else:
            stmts.append('System.out.print("@@result="); System.out.println(%s);'
                         % result_expr)
        stmts.extend(dump)
        stmts.append('System.out.println("@@END");')
    return ' '.join(stmts) if inline else stmts


def _ensure_java_static(line):
    """Java 用户代码是类成员片段（无类声明）：给缺 static 的方法补 static。"""
    if re.search(r'\bstatic\b', line.split('(')[0]):
        return line
    m = re.match(r'^(\s*)((?:public\s+|private\s+|protected\s+)?)(.*)$', line)
    if not m or not m.group(3).strip():
        return line
    return m.group(1) + m.group(2) + 'static ' + m.group(3)


def _split_line_comment(raw):
    in_s = None
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if in_s:
            if c == '\\':
                i += 2
                continue
            if c == in_s:
                in_s = None
            i += 1
            continue
        if c in '"\'':
            in_s = c
            i += 1
            continue
        if c == '/' and i + 1 < n and raw[i + 1] == '/':
            return raw[:i], raw[i:]
        i += 1
    return raw, ''


def _find_return_statements(code_part):
    """找出一行真实代码里的 return 语句区间 [(start, end, expr)]（忽略字符串内文字）。"""
    masked = []
    in_s = None
    i = 0
    n = len(code_part)
    while i < n:
        c = code_part[i]
        if in_s:
            masked.append(' ')
            if c == '\\' and i + 1 < n:
                masked.append(' ')
                i += 2
                continue
            if c == in_s:
                in_s = None
            i += 1
            continue
        if c in '"\'':
            in_s = c
            masked.append(' ')
            i += 1
            continue
        masked.append(c)
        i += 1
    mtext = ''.join(masked)
    out = []
    for m in re.finditer(r'\breturn\b\s*([^;]*);', mtext):
        expr = code_part[m.start(1):m.end(1)].strip()
        out.append((m.start(), m.end(), expr))
    return out


def _rewrite_returns(lang, raw, fn):
    """把一行里的 return 语句改写成：先打印 @@RET 事件（含返回值），再真正返回。"""
    stripped = raw.strip()
    if (not stripped or stripped.startswith('//') or stripped.startswith('/*')
            or stripped.startswith('*') or stripped.startswith('#')
            or stripped.startswith('///')):
        return raw
    code_part, comment = _split_line_comment(raw)
    if not re.search(r'\breturn\b', code_part):
        return raw
    matches = _find_return_statements(code_part)
    if not matches:
        return raw
    new_code = code_part
    for start, end, expr in reversed(matches):
        if not expr:
            emit = _make_return_lines(lang, fn, None, inline=True)
            repl = '{ %s return; }' % emit
        elif lang == 'cpp':
            emit = _make_return_lines(lang, fn, '__rv', inline=True)
            repl = '{ auto __rv = (%s); %s return __rv; }' % (expr, emit)
        else:
            ret_t = (fn.get('ret_raw') or 'int').strip()
            emit = _make_return_lines(lang, fn, '__rv', inline=True)
            repl = '{ %s __rv = (%s); %s return __rv; }' % (ret_t, expr, emit)
        new_code = new_code[:start] + repl + new_code[end:]
    return new_code + comment


def _instrument_function(lang, fn, lines):
    """插桩单个函数：入口 @@CALL + 逐行 @@STEP + return/兜底 @@RET。"""
    body_lines = []
    for idx in range(fn['brace_i'] + 1, fn['end_i']):
        body_lines.append(_rewrite_returns(lang, lines[idx], fn))
    first_body_lineno = fn['brace_i'] + 2
    instrumented = _instrument_body(lang, body_lines, first_body_lineno,
                                    fn['params'])
    head = list(lines[fn['header_start']:fn['brace_i'] + 1])
    if lang == 'java':
        head[0] = _ensure_java_static(head[0])
    out = head
    out.extend(_make_call_lines(lang, fn))
    out.extend(instrumented)
    body_text = '\n'.join(lines[fn['brace_i'] + 1:fn['end_i']])
    # void 函数且体内没有任何 return：在函数末尾补一次返回事件，避免调用栈不弹栈
    if fn['ret_kind'] == 'void' and not re.search(r'\breturn\b', body_text):
        out.extend(_make_return_lines(lang, fn, None))
    out.append(lines[fn['end_i']])
    return out


def generate_native_program(lang, code):
    """把用户 C++/Java 代码包装成可逐步回放的完整程序。

    追踪所有用户定义的函数（solve + 辅助函数/递归）：
      * 入口输出 @@CALL 函数名 定义行号 + 参数快照；
      * 每条语句前输出 @@STEP 显示行号 + 当前函数参数快照；
      * return 处输出 @@RET 函数名 + 返回值 + 参数快照（void 隐式返回同样处理）；
      * main 调用 solve 后输出 @@DONE result=...。
    返回 (source, error)；error 为 None 表示成功。
    """
    funcs = _parse_functions(lang, code)
    solve_fn = next((f for f in funcs if f['name'] == 'solve'), None)
    if solve_fn is None:
        return None, '代码里没有定义 solve 函数'

    lines = code.split('\n')
    out = []
    pos = 0
    for fn in sorted(funcs, key=lambda f: f['header_start']):
        if fn['header_start'] < pos:
            continue
        out.extend(lines[pos:fn['header_start']])
        out.extend(_instrument_function(lang, fn, lines))
        pos = fn['end_i'] + 1
    out.extend(lines[pos:])
    user_part = '\n'.join(out)

    params = solve_fn['params']
    ret_kind = solve_fn['ret_kind']

    # preamble：避免与用户定义的 ListNode / build_list 重复
    if lang == 'cpp':
        pre = _CPP_PROGRAM_PRE
        if 'struct ListNode' in code or 'class ListNode' in code:
            pre = pre.replace(
                'struct ListNode { int val; ListNode* next; ListNode(int v=0, ListNode* n=nullptr) : val(v), next(n) {} };\n\n',
                '')
        if 'build_list' in code:
            pre = pre.replace(
                'static ListNode* build_list(const vector<int>& v) {\n'
                '    ListNode dummy(0); ListNode* cur = &dummy;\n'
                '    for (int x : v) { cur->next = new ListNode(x); cur = cur->next; }\n'
                '    return dummy.next;\n'
                '}\n', '')
        main = _gen_cpp_main(params, ret_kind)
        parts = [pre, user_part + '\n', main]
    else:
        pre = _JAVA_PROGRAM_PRE
        if 'class ListNode' in code or 'struct ListNode' in code:
            pre = pre.replace(
                '    static class ListNode { int val; ListNode next; ListNode(int v) { val = v; } }\n\n',
                '')
        if 'buildList' in code:
            pre = pre.replace(
                '    static ListNode buildList(int[] v) {\n'
                '        ListNode dummy = new ListNode(0);\n'
                '        ListNode cur = dummy;\n'
                '        for (int x : v) { cur.next = new ListNode(x); cur = cur.next; }\n'
                '        return dummy.next;\n'
                '    }\n', '')
        main = _gen_java_main(params, ret_kind)
        parts = [pre, user_part + '\n', main]
    return '\n'.join(parts), None


class NativeStepper:
    """C++ / Java 真执行引擎：编译插桩源码，在后台线程逐行回放输出。"""

    def __init__(self):
        self.q = queue.Queue()
        self.stop_flag = threading.Event()
        self.resume = threading.Event()     # 兼容 App.stop()/on_close() 的调用
        self.proc = None
        self.tmpdir = None

    def run(self, lang, nums, target, nums2=None,
            template_name=None, custom_code=None):
        try:
            if custom_code is not None:
                source, err = generate_native_program(lang, custom_code)
                if err:
                    self.q.put({'type': 'error', 'message': err})
                    return
            else:
                sources = (_CPP_NATIVE_SOURCES if lang == 'cpp'
                           else _JAVA_NATIVE_SOURCES)
                source = sources.get(template_name)
                if source is None:
                    self.q.put({'type': 'error',
                                'message': '该模板暂无真执行支持'})
                    return
            compiler = _find_compiler(lang)
            if not compiler:
                self.q.put({'type': 'error',
                            'message': '未找到 %s，请回退模拟模式'
                            % ('g++ (MinGW)' if lang == 'cpp' else 'javac (JDK)')})
                return
            exe = self._compile(lang, compiler, source)
            if exe is None:
                return
            self._run_process(lang, exe, nums, target, nums2)
        finally:
            self._cleanup()

    def _compile(self, lang, compiler, source):
        self.tmpdir = tempfile.mkdtemp(prefix='algo_viz_native_')
        try:
            if lang == 'cpp':
                src_path = os.path.join(self.tmpdir, 'main.cpp')
                exe_path = os.path.join(self.tmpdir, 'main.exe')
                with open(src_path, 'w', encoding='utf-8') as f:
                    f.write(source)
                proc = subprocess.run(
                    [compiler, 'main.cpp', '-O0', '-o', 'main.exe'],
                    cwd=self.tmpdir, capture_output=True, text=True,
                    encoding='utf-8', errors='replace', timeout=60)
            else:
                src_path = os.path.join(self.tmpdir, 'Main.java')
                exe_path = 'Main'
                with open(src_path, 'w', encoding='utf-8') as f:
                    f.write(source)
                proc = subprocess.run(
                    [compiler, 'Main.java'],
                    cwd=self.tmpdir, capture_output=True, text=True,
                    encoding='utf-8', errors='replace', timeout=60)
        except subprocess.TimeoutExpired:
            self.q.put({'type': 'error', 'message': '编译超时（60 秒）'})
            return None
        except OSError as e:
            self.q.put({'type': 'error', 'message': '编译失败：%s' % e})
            return None
        if proc.returncode != 0:
            self.q.put({'type': 'error',
                        'message': '编译失败：\n' + proc.stderr[:2000]})
            return None
        return exe_path

    def _run_process(self, lang, exe, nums, target, nums2):
        nums_s = ','.join(map(str, nums))
        target_s = '' if target is None else str(target)
        nums2_s = ','.join(map(str, nums2 or []))
        if lang == 'cpp':
            cmd = [exe, nums_s, target_s, nums2_s]
        else:
            java_exe = _find_java_runner()
            if not java_exe:
                self.q.put({'type': 'error',
                            'message': '未找到可用的 java（JDK 安装不完整？）'})
                return
            cmd = [java_exe, '-cp', self.tmpdir, 'Main',
                   nums_s, target_s, nums2_s]
        try:
            self.proc = subprocess.Popen(
                cmd, cwd=self.tmpdir, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, encoding='utf-8',
                errors='replace', bufsize=1)
        except OSError as e:
            self.q.put({'type': 'error', 'message': '启动失败：%s' % e})
            return
        self._parse_output(self.proc)

    def _parse_output(self, proc):
        mode = None
        lineno = 0
        done_text = ''
        result_text = ''
        pending_func = ''
        pending_line = 0
        kv_lines = []
        call_stack = []

        def stack_snap():
            return [{'func': f['func'], 'args': dict(f['args']),
                     'lineno': f.get('lineno', 0)} for f in call_stack]

        try:
            for line in proc.stdout:
                if self.stop_flag.is_set():
                    self._kill_proc()
                    self.q.put({'type': 'stopped'})
                    return
                line = line.rstrip('\r\n')
                if line.startswith('@@STEP '):
                    mode = 'step'
                    try:
                        lineno = int(line[len('@@STEP '):].strip())
                    except ValueError:
                        lineno = 0
                    kv_lines = []
                elif line.startswith('@@CALL'):
                    mode = 'call'
                    parts = line[len('@@CALL'):].strip().split()
                    pending_func = parts[0] if parts else '?'
                    try:
                        pending_line = int(parts[1]) if len(parts) > 1 else 0
                    except ValueError:
                        pending_line = 0
                    kv_lines = []
                elif line.startswith('@@RET'):
                    mode = 'ret'
                    pending_func = line[len('@@RET'):].strip() or '?'
                    result_text = ''
                    kv_lines = []
                elif line.startswith('@@DONE'):
                    mode = 'done'
                    done_text = line[len('@@DONE '):].strip() \
                        if len(line) > len('@@DONE ') else ''
                    kv_lines = []
                elif line.startswith('@@result='):
                    result_text = line[len('@@result='):]
                elif line == '@@END':
                    vars_ = self._parse_vars(kv_lines)
                    if mode == 'step':
                        evt = {'type': 'line', 'lineno': lineno, 'vars': vars_}
                        if call_stack:
                            evt['call_stack'] = stack_snap()
                        self.q.put(evt)
                    elif mode == 'call':
                        call_stack.append({'func': pending_func,
                                           'args': vars_,
                                           'lineno': pending_line})
                        self.q.put({'type': 'call',
                                    'func': pending_func,
                                    'lineno': pending_line,
                                    'args': vars_,
                                    'vars': dict(vars_),
                                    'call_stack': stack_snap()})
                    elif mode == 'ret':
                        popped = None
                        if call_stack:
                            idx = len(call_stack) - 1
                            while idx >= 0 and call_stack[idx]['func'] != pending_func:
                                idx -= 1
                            if idx < 0:
                                idx = len(call_stack) - 1
                            popped = call_stack.pop(idx)
                        result = self._parse_result_text(result_text)
                        self.q.put({'type': 'return',
                                    'func': pending_func,
                                    'lineno': popped.get('lineno', 0) if popped else 0,
                                    'result': result,
                                    'result_text': fmt_value(result),
                                    'vars': vars_,
                                    'call_stack': stack_snap()})
                    elif mode == 'done':
                        self.q.put({'type': 'done',
                                    'result': self._parse_result(done_text),
                                    'vars': vars_})
                    mode = None
                    kv_lines = []
                    result_text = ''
                else:
                    kv_lines.append(line)
            proc.wait(timeout=10)
            err = proc.stderr.read()
            if proc.returncode != 0:
                detail = err.strip()[:2000] or '进程退出码 %s' % proc.returncode
                self.q.put({'type': 'error', 'message': '运行失败：\n' + detail})
            elif mode is not None:
                self.q.put({'type': 'error',
                            'message': '执行输出意外中断（未收到 @@END）'})
        except Exception as e:
            if self.stop_flag.is_set():
                self.q.put({'type': 'stopped'})
            else:
                self.q.put({'type': 'error', 'message': '运行失败：%s' % e})
            self._kill_proc()

    def _parse_result_text(self, text):
        """解析 @@result= 后的返回值文本（标量 / 数组 / 链表）。"""
        text = (text or '').strip()
        if not text:
            return None
        if text.startswith('<LL>'):
            return self._parse_ll('result', text[4:])
        if text.startswith('[') and text.endswith(']'):
            inner = text[1:-1].strip()
            if not inner:
                return []
            try:
                return [int(x) for x in inner.split(',')]
            except ValueError:
                return [x.strip() for x in inner.split(',')]
        try:
            return int(text)
        except ValueError:
            pass
        try:
            return float(text)
        except ValueError:
            return text

    def _parse_vars(self, kv_lines):
        vars_ = {}
        for line in kv_lines:
            if '=' not in line:
                continue
            key, val = line.split('=', 1)
            key, val = key.strip(), val.strip()
            if val == 'None':
                vars_[key] = None
            elif val.startswith('<LL>'):
                vars_[key] = self._parse_ll(key, val[4:])
            elif val.startswith('[') and val.endswith(']'):
                inner = val[1:-1].strip()
                vars_[key] = [] if not inner \
                    else [int(x) for x in inner.split(',')]
            else:
                try:
                    vars_[key] = int(val)
                except ValueError:
                    vars_[key] = val
        return vars_

    def _parse_result(self, text):
        if not text:
            return None
        if text.startswith('result='):
            text = text[len('result='):].strip()
        if text.startswith('<LL>'):
            return self._parse_ll('result', text[4:])
        if text.startswith('[') and text.endswith(']'):
            inner = text[1:-1].strip()
            return [] if not inner else [int(x) for x in inner.split(',')]
        try:
            return int(text)
        except ValueError:
            return text

    @staticmethod
    def _parse_ll(name, body):
        values = [int(x) for x in body.split(',') if x.strip() != ''] \
            if body else []
        ids = ['%s%d' % (name, i) for i in range(len(values))]
        return {'__kind__': 'linked_list',
                'self_id': ids[0] if ids else None,
                'values': values,
                'ids': ids,
                'cycle_to': None}

    def _kill_proc(self):
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.kill()
            except OSError:
                pass

    def _cleanup(self):
        if self.tmpdir and os.path.isdir(self.tmpdir):
            shutil.rmtree(self.tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# 工具函数：从变量快照里找数组和指针
# ---------------------------------------------------------------------------

def get_array(vars_):
    """返回 (数组变量名, 数组)。优先常见数组名，否则取第一个 list。"""
    preferred = ['nums', 'arr', 'array', 'a', 'lst', 'data', 'items',
                 'numbers', 'list']
    for name in preferred:
        v = vars_.get(name)
        if isinstance(v, list) and all(isinstance(x, (int, float)) for x in v):
            return name, v
    for name, v in vars_.items():
        if isinstance(v, list) and all(isinstance(x, (int, float)) for x in v):
            return name, v
    return None, None


def get_pointers(vars_, arr):
    """把名字像指针、值落在数组下标范围内的 int 变量识别为指针。"""
    pointers = []
    for name, value in vars_.items():
        if name in ('target', 'key', 'n'):
            continue
        if isinstance(value, bool):
            continue
        if isinstance(value, int) and name in POINTER_NAMES \
                and 0 <= value < len(arr):
            pointers.append((name, value, POINTER_COLORS.get(name, '#546e7a')))
    return pointers


def get_stack(vars_):
    """识别栈变量（名字像栈的 list）。"""
    for name in STACK_NAMES:
        v = vars_.get(name)
        if isinstance(v, list) and all(isinstance(x, (int, float))
                                       for x in v):
            return name, v
    return None, None


def fmt_value(v):
    if isinstance(v, dict) and v.get('__kind__') == 'linked_list':
        return ' -> '.join(map(str, v.get('values', []))) + ' -> None'
    if isinstance(v, dict) and v.get('__kind__') == 'binary_tree':
        stack = [v.get('root')]
        count = 0
        while stack:
            node = stack.pop()
            if not node:
                continue
            count += 1
            stack.append(node.get('left'))
            stack.append(node.get('right'))
        return '<二叉树：%d 个节点>' % count
    if isinstance(v, list):
        if len(v) > 12:
            return '[' + ', '.join(map(str, v[:12])) + ', ...]'
        return '[' + ', '.join(map(str, v)) + ']'
    if isinstance(v, float):
        return '%g' % v
    return str(v)


def sorted_var_names(vars_):
    def rank(k):
        try:
            return VAR_ORDER.index(k)
        except ValueError:
            return 100
    return sorted(vars_.keys(), key=lambda k: (rank(k), k))


def parse_nums(text):
    text = text.strip().replace(',', ' ')
    if not text:
        return None
    try:
        return [int(x) for x in text.split()]
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Web 版渲染快照：把变量快照转成前端可直接绘制的纯数据
# ---------------------------------------------------------------------------

def _ll_chain_pointers(ll, chains):
    """把链表变量（self_id）映射到链名 + 节点下标。"""
    pointers = []
    chain_names = {c['name'] for c in chains}
    for name, info in ll.items():
        if name in chain_names:
            continue
        sid = info.get('self_id')
        if sid is None:
            continue
        for chain in chains:
            if sid in chain['ids']:
                pointers.append({
                    'name': name, 'chain': chain['name'],
                    'index': chain['ids'].index(sid),
                    'color': LL_POINTER_COLORS.get(name, '#546e7a')})
                break
    return pointers


def _ll_single_state(ll, vars_):
    def key_of(item):
        name, info = item
        rank = 0 if name == 'head' else 1 if name == 'dummy' else 2
        # 优先显示节点最多的那条链（如合并链表时 dummy 链才是完整结果），
        # 同样长度再按 head / dummy / 其它 优先，避免只剩 head 末尾一个节点时画布只看得到单节点
        return (-len(info.get('values', [])), rank)
    main_name, main_info = min(ll.items(), key=key_of)
    ids = main_info.get('ids', [])
    chain = {'name': main_name, 'values': main_info.get('values', []),
             'ids': ids, 'cycle_to': main_info.get('cycle_to')}
    pointers = [{'name': main_name, 'chain': main_name, 'index': 0,
                 'color': LL_POINTER_COLORS.get(main_name, '#546e7a')}]
    float_lines = []
    for name, info in ll.items():
        if name == main_name:
            continue
        sid = info.get('self_id')
        if sid in ids:
            pointers.append({'name': name, 'chain': main_name,
                             'index': ids.index(sid),
                             'color': LL_POINTER_COLORS.get(name, '#546e7a')})
        else:
            vals = info.get('values', [])
            float_lines.append('%s -> %s' % (
                name, ' -> '.join(map(str, vals[:3]))
                + (' ...' if len(vals) > 3 else '')))
    for name in ('prev', 'cur', 'curr', 'nxt', 'tail', 'head', 'dummy',
                 'slow', 'fast', 'p', 'q', 'head2'):
        if name in vars_ and vars_[name] is None:
            float_lines.append('%s = None' % name)
    return {'kind': 'linked_list', 'chains': [chain],
            'pointers': pointers, 'float_lines': float_lines}


def _ll_two_state(ll, vars_, pair):
    chains = []
    for name in pair:
        info = ll.get(name)
        if info is None:
            chains.append({'name': name, 'values': [], 'ids': [],
                           'cycle_to': None})
        else:
            chains.append({'name': name, 'values': info.get('values', []),
                           'ids': info.get('ids', []),
                           'cycle_to': info.get('cycle_to')})
    pointers = []
    for chain in chains:
        if chain['values']:
            pointers.append({'name': chain['name'], 'chain': chain['name'],
                             'index': 0,
                             'color': LL_POINTER_COLORS.get(chain['name'],
                                                            '#546e7a')})
    pointers.extend(_ll_chain_pointers(ll, chains))
    float_lines = []
    for name in ('dummy', 'cur', 'curr', 'slow', 'fast', 'nxt', 'tail'):
        if name in vars_ and vars_[name] is None:
            float_lines.append('%s = None' % name)
    chain_names = {c['name'] for c in chains}
    for name, info in ll.items():
        if name in chain_names:
            continue
        if not any(p['name'] == name for p in pointers):
            vals = info.get('values', [])
            float_lines.append('%s -> %s' % (
                name, ' -> '.join(map(str, vals[:3]))
                + (' ...' if len(vals) > 3 else '')))
    return {'kind': 'linked_list_two', 'chains': chains,
            'pointers': pointers, 'float_lines': float_lines}


def _array_range_highlight(vars_, arr, highlight):
    hl = set(highlight)
    lv = vars_.get('l')
    rv = vars_.get('r')
    if isinstance(lv, int) and not isinstance(lv, bool) \
            and isinstance(rv, int) and not isinstance(rv, bool) \
            and 0 <= lv <= rv < len(arr):
        hl.update(range(lv, rv + 1))
    return sorted(hl)


def get_tree(vars_):
    """识别二叉树变量（序列化后 __kind__ = 'binary_tree'），优先 root。"""
    for name in ('root', 'tree', 'node', 'head'):
        v = vars_.get(name)
        if isinstance(v, dict) and v.get('__kind__') == 'binary_tree':
            return name, v
    for name, v in vars_.items():
        if isinstance(v, dict) and v.get('__kind__') == 'binary_tree':
            return name, v
    return None, None


def tree_layout(tree):
    """二叉树布局：中序遍历分配横坐标（任意形状都不重叠），纵坐标 = 深度。

    这是各家二叉树绘制工具通用的 in-order-x / depth-y 做法，
    比按 hgap/2 逐层缩窄的老画法更适合非满二叉树与斜树。
    返回 (nodes, edges)：nodes = [{id, val, x, y}]，edges = [{from, to}]。
    """
    root = tree.get('root') if isinstance(tree, dict) else None
    if not root:
        return [], []

    nodes = []
    seq = [0]

    def walk(node, depth):
        if not node:
            return
        walk(node.get('left'), depth + 1)
        nodes.append({'id': node['id'], 'val': node.get('val'),
                      'x': seq[0], 'y': depth})
        seq[0] += 1
        walk(node.get('right'), depth + 1)

    walk(root, 0)

    edges = []
    seen = set()

    def collect(node):
        if not node or node['id'] in seen:
            return
        seen.add(node['id'])
        for side in ('left', 'right'):
            child = node.get(side)
            if child:
                edges.append({'from': node['id'], 'to': child['id']})
                collect(child)

    collect(root)
    return nodes, edges


def build_render_state(vars_, highlight=(), result=None):
    """把变量快照转成前端可直接绘制的纯数据（Web 版渲染用）。

    result：可选，done 事件的返回值。返回链表时优先展示完整的返回链表
    （如合并有序链表返回 dummy.next，而栈帧里的 head 可能只剩末尾节点）。
    """
    if isinstance(result, dict) and result.get('__kind__') == 'linked_list':
        values = result.get('values', [])
        chain = {'name': 'result', 'values': values,
                 'ids': result.get('ids', []),
                 'cycle_to': result.get('cycle_to')}
        pointers = []
        if values:
            pointers.append({'name': 'result', 'chain': 'result', 'index': 0,
                             'color': LL_POINTER_COLORS.get('result', '#26a69a')})
        return {'kind': 'linked_list', 'chains': [chain],
                'pointers': pointers, 'float_lines': []}
    if isinstance(result, dict) and result.get('__kind__') == 'binary_tree':
        nodes, edges = tree_layout(result)
        return {'kind': 'binary_tree', 'name': 'result',
                'nodes': nodes, 'edges': edges, 'highlight': []}
    ll = {k: v for k, v in vars_.items()
          if isinstance(v, dict) and v.get('__kind__') == 'linked_list'}
    if ll:
        if 'prev' in ll and 'cur' in ll:
            return _ll_two_state(ll, vars_, ['prev', 'cur'])
        if 'head' in ll and 'head2' in ll:
            return _ll_two_state(ll, vars_, ['head', 'head2'])
        return _ll_single_state(ll, vars_)

    tree_name, tree = get_tree(vars_)
    if tree is not None:
        nodes, edges = tree_layout(tree)
        # 当前节点（node / cur 指向的子树根）按值高亮；节点值重复时可能多点高亮
        cur = vars_.get('node') or vars_.get('cur')
        hl = []
        if (isinstance(cur, dict) and cur.get('__kind__') == 'binary_tree'
                and cur.get('root')):
            hl = [cur['root'].get('val')]
        return {'kind': 'binary_tree', 'name': tree_name,
                'nodes': nodes, 'edges': edges, 'highlight': hl}

    stack_name, stack = get_stack(vars_)
    arr_name, arr = get_array(vars_)
    if arr is None and isinstance(result, list) and result \
            and all(isinstance(x, (int, float)) for x in result):
        # 返回新数组而变量里没有数组可画时，直接画返回值
        return {'kind': 'array', 'arr': result, 'arr_name': 'result',
                'pointers': [], 'highlight': []}
    if stack is not None:
        if arr is not None and arr_name != stack_name:
            return {'kind': 'array_stack', 'arr': arr, 'arr_name': arr_name,
                    'pointers': get_pointers(vars_, arr),
                    'highlight': _array_range_highlight(vars_, arr, highlight),
                    'stack': stack, 'stack_name': stack_name}
        return {'kind': 'stack', 'stack': stack, 'stack_name': stack_name}
    if arr is not None:
        return {'kind': 'array', 'arr': arr, 'arr_name': arr_name,
                'pointers': get_pointers(vars_, arr),
                'highlight': _array_range_highlight(vars_, arr, highlight)}
    return {'kind': 'empty'}


# ---------------------------------------------------------------------------
# 数组可视化 Canvas
# ---------------------------------------------------------------------------

class ArrayView:
    def __init__(self, canvas):
        self.canvas = canvas
        self.last = None
        self._redraw_job = None
        canvas.bind('<Configure>', self._on_resize)

    def draw(self, arr, pointers, highlight=()):
        """直接画数组（旧接口，保留兼容）。"""
        self.last = ('array', list(arr), list(pointers), set(highlight))
        self._render()

    def draw_state(self, vars_, highlight=()):
        """统一入口：根据变量快照自动选择数组/栈/链表视图。"""
        self.last = ('state', dict(vars_), set(highlight))
        self._render()

    def _on_resize(self, _event):
        if self._redraw_job is not None:
            self.canvas.after_cancel(self._redraw_job)
        self._redraw_job = self.canvas.after(80, self._render)

    def _render(self):
        if self.last is None:
            return
        if self.last[0] == 'array':
            _, arr, pointers, highlight = self.last
            self._render_array(arr, pointers, highlight)
        else:
            _, vars_, highlight = self.last
            self._render_state(vars_, highlight)

    # ---------------- 数组 ----------------

    def _render_array(self, arr, pointers, highlight, y_offset=30):
        c = self.canvas
        c.delete('all')
        w = max(10, c.winfo_width())
        h = max(10, c.winfo_height())

        n = len(arr)
        if n == 0:
            c.create_text(w // 2, h // 2, text='数组为空',
                          font=('Microsoft YaHei UI', 14), fill='#78909c')
            return

        margin = 36
        gap = 6
        box_w = (w - 2 * margin - (n - 1) * gap) / n
        box_w = max(16, min(88, box_w))
        box_h = 56
        total_w = n * box_w + (n - 1) * gap
        x0 = (w - total_w) / 2
        y_top = y_offset + 16

        small_font = box_w < 34
        val_font = ('Consolas', 10 if small_font else 14, 'bold')
        idx_font = ('Consolas', 9 if small_font else 10)

        for i, val in enumerate(arr):
            x = x0 + i * (box_w + gap)
            fill, outline = '#f7f9fb', '#b0bec5'
            if i in highlight:
                fill, outline = '#fff3cd', '#e0a800'
            c.create_rectangle(x, y_top, x + box_w, y_top + box_h,
                               fill=fill, outline=outline, width=2)
            c.create_text(x + box_w / 2, y_top + box_h / 2, text=str(val),
                          font=val_font, fill='#263238')
            c.create_text(x + box_w / 2, y_top + box_h + 15, text=str(i),
                          font=idx_font, fill='#90a4ae')

        # 指针箭头：按 index 分组
        by_index = {}
        for name, idx, color in pointers:
            if 0 <= idx < n:
                by_index.setdefault(idx, []).append((name, color))

        arrow_base = y_top + box_h + 34
        for idx, lst in by_index.items():
            x = x0 + idx * (box_w + gap) + box_w / 2
            for k, (name, color) in enumerate(lst):
                start_x = x + (k - (len(lst) - 1) / 2.0) * 26
                end_y = arrow_base + 16
                c.create_line(start_x, arrow_base, x, end_y,
                              arrow=tk.LAST, fill=color, width=2)
                c.create_text(start_x, end_y + 14 + (k % 3) * 14, text=name,
                              font=('Consolas', 11, 'bold'), fill=color)

    # ---------------- 统一分派 ----------------

    def _render_state(self, vars_, highlight):
        c = self.canvas
        c.delete('all')
        w = max(10, c.winfo_width())
        h = max(10, c.winfo_height())

        ll = {k: v for k, v in vars_.items()
              if isinstance(v, dict) and v.get('__kind__') == 'linked_list'}
        if ll:
            self._render_linked_list(ll, vars_, w, h, highlight)
            return

        tree_name, tree = get_tree(vars_)
        if tree is not None:
            cur = vars_.get('node') or vars_.get('cur')
            hl = []
            if (isinstance(cur, dict) and cur.get('__kind__') == 'binary_tree'
                    and cur.get('root')):
                hl = [cur['root'].get('val')]
            self._render_tree(tree, w, h, hl)
            return

        stack_name, stack = get_stack(vars_)
        arr_name, arr = get_array(vars_)
        if stack is not None:
            if arr is not None and arr_name != stack_name:
                self._render_array_and_stack(arr, stack, vars_, w, h,
                                             highlight)
            else:
                self._render_stack(stack, stack_name, w, h, top_y=30,
                                   bottom_y=h - 30)
            return

        if arr is not None:
            hl = set(highlight)
            lv = vars_.get('l')
            rv = vars_.get('r')
            if isinstance(lv, int) and not isinstance(lv, bool) \
                    and isinstance(rv, int) and not isinstance(rv, bool) \
                    and 0 <= lv <= rv < len(arr):
                hl.update(range(lv, rv + 1))
            self._render_array(arr, get_pointers(vars_, arr), hl)
        else:
            c.create_text(w // 2, h // 2,
                          text='当前没有可绘制的数组 / 链表 / 栈',
                          font=('Microsoft YaHei UI', 14), fill='#78909c')

    # ---------------- 二叉树 ----------------

    def _render_tree(self, tree, w, h, highlight=()):
        """按 tree_layout 的中序横坐标 + 深度纵坐标画节点与边。"""
        c = self.canvas
        nodes, edges = tree_layout(tree)
        if not nodes:
            c.create_text(w // 2, h // 2, text='空树',
                          font=('Microsoft YaHei UI', 14), fill='#78909c')
            return

        max_x = max(n['x'] for n in nodes)
        max_y = max(n['y'] for n in nodes)
        margin = 44
        col_w = (w - 2 * margin) / max(1, max_x + 1)
        row_h = min(86, (h - 2 * margin) / max(1, max_y + 1))
        pos = {}
        for n in nodes:
            pos[n['id']] = (margin + (n['x'] + 0.5) * col_w,
                            margin + n['y'] * row_h + 18)

        r = 18
        for e in edges:
            if e['from'] not in pos or e['to'] not in pos:
                continue
            x1, y1 = pos[e['from']]
            x2, y2 = pos[e['to']]
            c.create_line(x1, y1 + r, x2, y2 - r, fill='#b0bec5', width=2)

        for n in nodes:
            x, y = pos[n['id']]
            hot = n['val'] in highlight
            c.create_oval(x - r, y - r, x + r, y + r,
                          fill='#fff3cd' if hot else '#e3f2fd',
                          outline='#e0a800' if hot else '#1e88e5', width=2)
            c.create_text(x, y, text=str(n['val']),
                          font=('Consolas', 12, 'bold'), fill='#0d47a1')

    # ---------------- 栈 ----------------

    def _render_stack(self, stack, name, w, h, top_y=30, bottom_y=None):
        c = self.canvas
        if bottom_y is None:
            bottom_y = h - 30
        n = len(stack)
        c.create_text(w // 2, top_y, text='栈 %s（栈顶在上，%d 个元素）'
                      % (name, n),
                      font=('Microsoft YaHei UI', 12, 'bold'),
                      fill='#37474f')
        if n == 0:
            c.create_text(w // 2, (top_y + bottom_y) // 2, text='栈为空',
                          font=('Microsoft YaHei UI', 14), fill='#78909c')
            return
        box_w = 150
        gap = 6
        box_h = max(22, min(42, (bottom_y - top_y - 30) / n - gap))
        total_h = n * box_h + (n - 1) * gap
        x0 = w // 2 - box_w // 2
        y_bottom = bottom_y
        y_start = y_bottom - total_h
        for i in range(n):
            idx = n - 1 - i          # i=0 是栈顶
            y = y_start + i * (box_h + gap)
            is_top = (idx == n - 1)
            fill = '#e3f2fd' if is_top else '#f7f9fb'
            outline = '#1565c0' if is_top else '#b0bec5'
            c.create_rectangle(x0, y, x0 + box_w, y + box_h,
                               fill=fill, outline=outline, width=2)
            c.create_text(x0 + box_w / 2, y + box_h / 2,
                          text='%s [%d]' % (stack[idx], idx),
                          font=('Consolas', 12, 'bold'), fill='#263238')
            if is_top:
                c.create_text(x0 + box_w + 16, y + box_h / 2, text='栈顶',
                              anchor='w', font=('Microsoft YaHei UI', 11,
                                                'bold'), fill='#1565c0')

    # ---------------- 数组 + 栈 ----------------

    def _render_array_and_stack(self, arr, stack, vars_, w, h, highlight):
        c = self.canvas
        split = int(h * 0.52)
        hl = set(highlight)
        lv = vars_.get('l')
        rv = vars_.get('r')
        if isinstance(lv, int) and not isinstance(lv, bool) \
                and isinstance(rv, int) and not isinstance(rv, bool) \
                and 0 <= lv <= rv < len(arr):
            hl.update(range(lv, rv + 1))
        self._render_array(arr, get_pointers(vars_, arr), hl,
                           y_offset=4)
        c.create_line(10, split + 2, w - 10, split + 2,
                      fill='#cfd8dc', dash=(4, 4))
        stack_name = get_stack(vars_)[0] or 'stack'
        self._render_stack(stack, stack_name, w, h, top_y=split + 10,
                           bottom_y=h - 16)

    # ---------------- 链表 ----------------

    def _render_linked_list(self, ll_vars, vars_, w, h, highlight):
        c = self.canvas
        # 双链场景：反转（prev/cur）、合并（head/head2）
        if 'prev' in ll_vars and 'cur' in ll_vars:
            self._render_two_chains(ll_vars, vars_, w, h, highlight,
                                    ['prev', 'cur'])
            return
        if 'head' in ll_vars and 'head2' in ll_vars:
            self._render_two_chains(ll_vars, vars_, w, h, highlight,
                                    ['head', 'head2'])
            return

        def key_of(item):
            name = item[0]
            info = item[1]
            rank = 0 if name == 'head' else 1 if name == 'dummy' else 2
            return (rank, -len(info.get('values', [])))

        main_name, main_info = min(ll_vars.items(), key=key_of)
        values = main_info.get('values', [])
        ids = main_info.get('ids', [])

        c.create_text(w // 2, 18, text='链表（主链：%s）' % main_name,
                      font=('Microsoft YaHei UI', 12, 'bold'),
                      fill='#37474f')
        if not values:
            c.create_text(w // 2, h // 2, text='链表为空（None）',
                          font=('Microsoft YaHei UI', 14), fill='#78909c')
            return

        box_w = 58
        box_h = 44
        gap = 48
        y_top = 64
        centers, _ = self._draw_chain(main_info, main_name, w, y_top,
                                      box_w, box_h, gap, highlight)

        k = 0
        self._draw_ll_arrow(c, centers[0], main_name,
                            LL_POINTER_COLORS.get(main_name, '#546e7a'),
                            y_top, box_h, k)
        k += 1
        float_lines = []
        for name, info in ll_vars.items():
            if name == main_name:
                continue
            sid = info.get('self_id')
            if sid in ids:
                self._draw_ll_arrow(c, centers[ids.index(sid)], name,
                                    LL_POINTER_COLORS.get(name, '#546e7a'),
                                    y_top, box_h, k)
                k += 1
            else:
                vals = info.get('values', [])
                text = '%s -> %s' % (name,
                                      ' -> '.join(map(str, vals[:3]))
                                      + (' ...' if len(vals) > 3 else ''))
                float_lines.append(text)
        for name in ('prev', 'cur', 'curr', 'nxt', 'tail', 'head', 'dummy',
                     'slow', 'fast', 'p', 'q', 'head2'):
            if name in vars_ and vars_[name] is None:
                float_lines.append('%s = None' % name)

        fy = y_top + box_h + 52
        for line in float_lines:
            c.create_text(w // 2, fy, text=line,
                          font=('Consolas', 11), fill='#607d8b')
            fy += 18

    def _render_two_chains(self, ll_vars, vars_, w, h, highlight, pair):
        c = self.canvas
        box_w = 52
        box_h = 40
        gap = 44
        y_split = h // 2
        chain_data = []
        for idx, name in enumerate(pair):
            info = ll_vars.get(name)
            top = 26 if idx == 0 else y_split + 6
            centers, ids = self._draw_chain(info, name, w, top, box_w,
                                            box_h, gap, highlight)
            chain_data.append((name, centers, ids))
            if centers:
                self._draw_ll_arrow(c, centers[0], name,
                                    LL_POINTER_COLORS.get(name, '#546e7a'),
                                    top, box_h, 0)

        k = 0
        for name, info in ll_vars.items():
            if name in pair:
                continue
            sid = info.get('self_id')
            placed = False
            for (pname, centers, ids) in chain_data:
                if sid in ids:
                    top = 26 if pname == pair[0] else y_split + 6
                    self._draw_ll_arrow(
                        c, centers[ids.index(sid)], name,
                        LL_POINTER_COLORS.get(name, '#546e7a'),
                        top, box_h, 1 + (k % 2))
                    k += 1
                    placed = True
                    break
            if not placed and name in ('dummy', 'cur', 'curr', 'slow',
                                       'fast', 'nxt', 'tail'):
                vals = info.get('values', [])
                c.create_text(
                    w // 2, h - 24 - k * 15,
                    text='%s -> %s' % (name,
                                       ' -> '.join(map(str, vals[:3]))
                                       + (' ...' if len(vals) > 3 else '')),
                    font=('Consolas', 10), fill='#607d8b')
                k += 1

    def _draw_chain(self, info, name, w, top, box_w, box_h, gap, highlight):
        """画一条链，返回 (节点中心 x 列表, 节点 id 列表)。"""
        c = self.canvas
        if info is None:
            return [], []
        values = info.get('values', [])
        ids = info.get('ids', [])
        cycle_to = info.get('cycle_to')
        c.create_text(w // 2, top - 6, text=name,
                      font=('Consolas', 11, 'bold'),
                      fill=LL_POINTER_COLORS.get(name, '#546e7a'))
        if not values:
            c.create_text(w // 2, top + box_h / 2 + 4, text='%s = None' % name,
                          font=('Consolas', 12), fill='#78909c')
            return [], []
        n = len(values)
        total_w = n * box_w + (n - 1) * gap
        x0 = max(20, (w - total_w) / 2)
        y = top + 12
        centers = []
        for i, val in enumerate(values):
            x = x0 + i * (box_w + gap)
            fill = '#fff3cd' if i in highlight else '#f7f9fb'
            outline = '#e0a800' if i in highlight else '#b0bec5'
            c.create_rectangle(x, y, x + box_w, y + box_h,
                               fill=fill, outline=outline, width=2)
            c.create_text(x + box_w / 2, y + box_h / 2, text=str(val),
                          font=('Consolas', 12, 'bold'), fill='#263238')
            centers.append(x + box_w / 2)
            if i < n - 1:
                c.create_line(x + box_w + 3, y + box_h / 2,
                              x + box_w + gap - 3, y + box_h / 2,
                              arrow=tk.LAST, fill='#78909c', width=2)
        # 环回箭头：尾节点 -> 环入口
        if cycle_to is not None and 0 <= cycle_to < n:
            last_x = x0 + (n - 1) * (box_w + gap) + box_w / 2
            cy = centers[cycle_to]
            c.create_line(last_x, y + box_h, last_x, y + box_h + 16,
                          fill='#e53935', width=2)
            c.create_line(last_x, y + box_h + 16, cy, y + box_h + 16,
                          fill='#e53935', width=2)
            c.create_line(cy, y + box_h + 16, cy, y + box_h + 4,
                          arrow=tk.LAST, fill='#e53935', width=2)
            c.create_text((last_x + cy) / 2, y + box_h + 26, text='环入口',
                          font=('Microsoft YaHei UI', 9), fill='#e53935')
        return centers, ids

    def _draw_ll_arrow(self, c, cx, name, color, y_top, box_h, k):
        arrow_y = y_top - 12 - (k % 3) * 18
        c.create_line(cx, arrow_y, cx, y_top - 4, arrow=tk.LAST,
                      fill=color, width=2)
        c.create_text(cx, arrow_y - 11, text=name,
                      font=('Consolas', 10, 'bold'), fill=color)


# ---------------------------------------------------------------------------
# 语法高亮（零依赖：tk.Text tag + 正则按行着色）
# ---------------------------------------------------------------------------

_SYNTAX_KEYWORDS = {
    'python': (
        'False None True and as assert async await break class continue def '
        'del elif else except finally for from global if import in is lambda '
        'nonlocal not or pass raise return try while with yield'
    ),
    'cpp': (
        'alignas alignof and asm auto bitand bitor bool break case catch char '
        'class const constexpr continue decltype default define delete do '
        'double else enum explicit extern false float for friend goto if '
        'include inline int long mutable namespace new noexcept not nullptr '
        'operator or private protected public register return short signed '
        'sizeof static struct swap switch template this throw true try typedef '
        'typeid typename union unsigned using vector virtual void volatile '
        'wchar_t while xor NULL size_t string'
    ),
    'java': (
        'abstract assert boolean break byte case catch char class const '
        'continue default do double else enum extends final finally float for '
        'goto if implements import instanceof int interface long native new '
        'package private protected public return short static strictfp super '
        'switch synchronized this throw throws transient try void volatile '
        'while true false null String Integer List ArrayList Arrays System'
    ),
}

_SYNTAX_BUILTINS = {
    'python': (
        'abs all any bool dict enumerate filter float format frozenset input '
        'int len list map max min next print range reversed round set sorted '
        'str sum tuple type zip'
    ),
    'cpp': '',
    'java': '',
}


def _build_syntax_pattern(lang):
    """按语言构建组合正则；组名即 tag 名，匹配顺序即优先级。"""
    kws = '|'.join(sorted(_SYNTAX_KEYWORDS[lang].split(),
                          key=len, reverse=True))
    bts = '|'.join(sorted(_SYNTAX_BUILTINS[lang].split(),
                          key=len, reverse=True))

    if lang == 'python':
        preproc = r''
        comment = r'(?P<comment>\#[^\n]*)'
        string = (r'(?P<string>""".*?"""|\'\'\'.*?\'\'\'|'
                  r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')')
    elif lang == 'cpp':
        preproc = r'(?P<preprocessor>^\s*\#[^\n]*)'
        comment = r'(?P<comment>//[^\n]*|/\*.*?\*/)'
        string = r'(?P<string>"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')'
    else:  # java
        preproc = r''
        comment = r'(?P<comment>//[^\n]*|/\*.*?\*/)'
        string = r'(?P<string>"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')'

    number = r'(?P<number>\b0[xX][0-9a-fA-F]+\b|\b\d+(?:\.\d+)?\b)'
    keyword = r'(?P<keyword>\b(?:%s)\b)' % kws if kws else r'(?P<keyword>$)'
    builtin = r'(?P<builtin>\b(?:%s)\b)' % bts if bts else r'(?P<builtin>$)'
    funcname = r'(?P<funcname>\b[A-Za-z_]\w*(?=\s*\())'

    parts = [p for p in (preproc, comment, string, number, keyword,
                         builtin, funcname) if p]
    return re.compile('|'.join(parts))


_SYNTAX_PATTERNS = {lang: _build_syntax_pattern(lang)
                    for lang in _SYNTAX_KEYWORDS}

_SYNTAX_TAGS = {
    'comment':      {'foreground': '#8c8c8c'},
    'string':       {'foreground': '#067d17'},
    'number':       {'foreground': '#1750eb'},
    'keyword':      {'foreground': '#0033b3'},
    'builtin':      {'foreground': '#00627a'},
    'funcname':     {'foreground': '#7a3e9d'},
    'preprocessor': {'foreground': '#9c640c'},
}


def infer_lang_from_path(path):
    """按文件扩展名推断语言；未知时按 Python 规则执行。"""
    ext = path.rsplit('.', 1)[-1].lower() if '.' in path else ''
    if ext in ('c', 'cc', 'cpp', 'cxx', 'h', 'hpp'):
        return 'cpp'
    if ext == 'java':
        return 'java'
    return 'python'


class SyntaxHighlighter:
    """给代码编辑器加语法 tag；只做单行级匹配（跨行三引号/块注释视为普通文本）。"""

    def __init__(self, text_widget):
        self.text = text_widget
        self._configure_tags()

    def _configure_tags(self):
        for name, opts in _SYNTAX_TAGS.items():
            self.text.tag_config('syn_' + name, **opts)

    def _clear(self):
        for name in _SYNTAX_TAGS:
            self.text.tag_remove('syn_' + name, '1.0', 'end')

    def apply(self, lang):
        self._clear()
        pattern = _SYNTAX_PATTERNS.get(lang)
        if pattern is None:
            return
        text = self.text.get('1.0', 'end-1c')
        if len(text) > 200000:      # 超大文件跳过，避免卡 UI
            return
        for line_no, line in enumerate(text.split('\n'), start=1):
            for m in pattern.finditer(line):
                tag = m.lastgroup
                if not tag:
                    continue
                self.text.tag_add('syn_' + tag,
                                  '%d.%d' % (line_no, m.start()),
                                  '%d.%d' % (line_no, m.end()))


# ---------------------------------------------------------------------------
# 主程序
# ---------------------------------------------------------------------------

class App:
    def __init__(self, root):
        self.root = root
        root.title('算法可视化 — 二分查找 / 排序')
        root.geometry('1180x780')
        root.minsize(960, 640)

        self.current_vars = None
        self.stepper = None
        self.thread = None
        self.running = False
        self.playing = False
        self.play_job = None
        self.poll_job = None
        self.step_count = 0
        self.current_template = None
        self.current_path = None
        self.line_map = None
        self.current_lang = 'python'
        self.current_lineno = 1
        self.highlight_job = None

        self.nums_var = tk.StringVar()
        self.nums2_var = tk.StringVar()
        self.target_var = tk.StringVar()
        self.speed_var = tk.DoubleVar(value=0.5)
        self.status_var = tk.StringVar(value='就绪')

        self._build_ui()
        self.highlighter = SyntaxHighlighter(self.code_text)
        self.load_template('Python - 二分查找')

    # ---------------- UI 搭建 ----------------

    def _build_ui(self):
        root = self.root

        # 顶部：模板 / 打开文件 / 输入
        top = ttk.Frame(root, padding=(10, 8))
        top.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(top, text='算法模板:').pack(side=tk.LEFT)
        self.template_combo = ttk.Combobox(
            top, values=list(TEMPLATES.keys()), state='readonly', width=24)
        self.template_combo.pack(side=tk.LEFT, padx=(4, 10))
        self.template_combo.bind('<<ComboboxSelected>>',
                                 self.on_template_selected)

        self.open_btn = ttk.Button(top, text='打开文件...',
                                   command=self.open_file)
        self.open_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.new_btn = ttk.Button(top, text='新建自定义代码',
                                  command=self.new_custom)
        self.new_btn.pack(side=tk.LEFT, padx=(0, 16))

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y,
                                                    padx=8)

        ttk.Label(top, text='数组 nums:').pack(side=tk.LEFT, padx=(4, 4))
        ttk.Entry(top, textvariable=self.nums_var, width=34).pack(
            side=tk.LEFT)
        ttk.Label(top, text='target:').pack(side=tk.LEFT, padx=(10, 4))
        ttk.Entry(top, textvariable=self.target_var, width=6).pack(
            side=tk.LEFT)
        ttk.Label(top, text='第二组(可选):').pack(side=tk.LEFT, padx=(10, 4))
        ttk.Entry(top, textvariable=self.nums2_var, width=18).pack(
            side=tk.LEFT)

        # 控制栏
        ctrl = ttk.Frame(root, padding=(10, 0))
        ctrl.pack(side=tk.TOP, fill=tk.X)

        self.run_btn = ttk.Button(ctrl, text='运行 (重置)',
                                  command=self.run)
        self.run_btn.pack(side=tk.LEFT)
        self.step_btn = ttk.Button(ctrl, text='下一步', command=self.step)
        self.step_btn.pack(side=tk.LEFT, padx=(6, 0))
        self.play_btn = ttk.Button(ctrl, text='自动播放',
                                   command=self.toggle_play)
        self.play_btn.pack(side=tk.LEFT, padx=(6, 0))
        self.stop_btn = ttk.Button(ctrl, text='停止', command=self.stop)
        self.stop_btn.pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(ctrl, text='每步间隔(秒):').pack(side=tk.LEFT, padx=(18, 4))
        self.speed_scale = ttk.Scale(ctrl, from_=0.05, to=2.0,
                                     variable=self.speed_var, length=140)
        self.speed_scale.pack(side=tk.LEFT)

        # 主体：左（数组 + 变量），右（代码 + 输出）
        paned = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
        paned.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=8)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=11)
        paned.add(right, weight=10)

        # 左：数组视图
        arr_frame = ttk.LabelFrame(left, text='数组视图（彩色箭头 = 指针）',
                                   padding=4)
        arr_frame.pack(fill=tk.BOTH, expand=True)
        self.array_canvas = tk.Canvas(arr_frame, background='white',
                                      height=300, highlightthickness=1,
                                      highlightbackground='#cfd8dc')
        self.array_canvas.pack(fill=tk.BOTH, expand=True)
        self.array_view = ArrayView(self.array_canvas)

        # 左：变量面板
        var_frame = ttk.LabelFrame(left, text='变量', padding=4)
        var_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self.var_tree = ttk.Treeview(var_frame, columns=('name', 'value'),
                                     show='headings', height=8)
        self.var_tree.heading('name', text='变量')
        self.var_tree.heading('value', text='值')
        self.var_tree.column('name', width=110, anchor='w')
        self.var_tree.column('value', width=380, anchor='w')
        var_scroll = ttk.Scrollbar(var_frame, orient=tk.VERTICAL,
                                   command=self.var_tree.yview)
        self.var_tree.configure(yscrollcommand=var_scroll.set)
        self.var_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        var_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # 右：代码编辑器
        self.code_frame = ttk.LabelFrame(
            right, text='代码（可修改，必须定义 solve(nums, target)）',
            padding=4)
        self.code_frame.pack(fill=tk.BOTH, expand=True)
        text_frame = ttk.Frame(self.code_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.line_text = tk.Text(text_frame, width=4, padx=6, takefocus=0,
                                 bd=0, background='#f5f5f5',
                                 font=('Consolas', 12), state='disabled',
                                 wrap='none')
        self.line_text.pack(side=tk.LEFT, fill=tk.Y)

        self.code_text = tk.Text(text_frame, wrap='none',
                                 font=('Consolas', 12), undo=True,
                                 background='#fafafa', insertbackground='#000000')
        self.code_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.code_scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL)
        self.code_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.code_text.configure(yscrollcommand=self._on_code_scroll)
        self.line_text.configure(yscrollcommand=lambda *a: None)
        self.code_scroll.configure(command=self._on_scrollbar_move)

        self.code_text.tag_config('current', background='#fff59d')
        self.line_text.tag_config('current', background='#fdd835')

        self.code_text.bind('<MouseWheel>', self._on_mousewheel)
        self.line_text.bind('<MouseWheel>', self._on_mousewheel)
        self.code_text.bind('<<Modified>>', self._on_code_modified)

        # 右：输出
        out_frame = ttk.LabelFrame(right, text='输出', padding=4)
        out_frame.pack(fill=tk.BOTH, pady=(8, 0))
        self.log_text = tk.Text(out_frame, height=6, wrap='none',
                                state='disabled', font=('Consolas', 10),
                                background='#263238', foreground='#eceff1')
        out_scroll = ttk.Scrollbar(out_frame, orient=tk.VERTICAL,
                                   command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=out_scroll.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        out_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # 底部状态栏
        status = ttk.Label(root, textvariable=self.status_var,
                           anchor='w', padding=(10, 4),
                           relief=tk.SUNKEN)
        status.pack(side=tk.BOTTOM, fill=tk.X)

        self.set_buttons_running(False)

    # ---------------- 代码编辑器 ----------------

    def set_code(self, text):
        self.code_text.delete('1.0', 'end')
        self.code_text.insert('1.0', text)
        self._update_line_numbers()
        self.code_text.edit_reset()
        self.apply_syntax_highlight()

    def _update_line_numbers(self):
        n = int(self.code_text.index('end-1c').split('.')[0])
        self.line_text.config(state='normal')
        self.line_text.delete('1.0', 'end')
        self.line_text.insert('1.0',
                              '\n'.join(str(i) for i in range(1, n + 1)))
        self.line_text.config(state='disabled')

    def highlight_line(self, lineno):
        self.current_lineno = lineno
        self._update_line_numbers()
        for txt in (self.code_text, self.line_text):
            txt.tag_remove('current', '1.0', 'end')
            if lineno >= 1:
                txt.tag_add('current', '%d.0' % lineno,
                            '%d.0' % (lineno + 1))
                txt.see('%d.0' % lineno)

    # ---------------- 语法高亮 ----------------

    def set_language(self, lang):
        self.current_lang = lang
        self.apply_syntax_highlight()

    def _on_code_modified(self, _event=None):
        if not self.code_text.edit_modified():
            return
        self.code_text.edit_modified(False)
        if self.highlight_job is not None:
            self.root.after_cancel(self.highlight_job)
        self.highlight_job = self.root.after_idle(self.apply_syntax_highlight)

    def apply_syntax_highlight(self):
        self.highlight_job = None
        self.highlighter.apply(self.current_lang)
        self._reapply_current_tag()

    def _reapply_current_tag(self):
        """重加当前行高亮（不滚动），避免语法 tag 覆盖运行高亮。"""
        for txt in (self.code_text, self.line_text):
            txt.tag_remove('current', '1.0', 'end')
        if self.current_lineno >= 1:
            for txt in (self.code_text, self.line_text):
                txt.tag_add('current', '%d.0' % self.current_lineno,
                            '%d.0' % (self.current_lineno + 1))

    def _on_code_scroll(self, first, last):
        self.code_scroll.set(first, last)
        self.line_text.yview_moveto(first)

    def _on_scrollbar_move(self, *args):
        self.code_text.yview(*args)
        self.line_text.yview(*args)

    def _on_mousewheel(self, event):
        delta = -int(event.delta / 120)
        self.code_text.yview_scroll(delta, 'units')
        self.line_text.yview_scroll(delta, 'units')
        return 'break'

    # ---------------- 模板 / 文件 ----------------

    def load_template(self, name):
        meta = TEMPLATES[name]
        lang = meta.get('lang', 'python')
        self.current_lang = lang
        self.set_code(meta['code'].strip() + '\n')
        self.nums_var.set(meta['nums'])
        self.nums2_var.set(meta.get('nums2', ''))
        self.target_var.set(meta['target'])
        self.current_template = name
        self.current_path = None
        self.line_map = meta.get('line_map')
        self.template_combo.set(name)
        if lang == 'python':
            mode_text = '真执行'
            frame_text = ('代码（可修改：定义 solve 逐步执行该函数；'
                          '不定义 solve 则逐步执行整个文件）')
        elif _find_compiler(lang):
            mode_text = '真执行（编译运行）'
            frame_text = ('代码（%s 真执行：已检测到编译器，将编译运行模板内置源码；'
                          '改代码不会改变步骤）' % lang.upper())
        else:
            mode_text = '模拟模式'
            frame_text = ('代码（%s 模拟模式：未检测到编译器，按内置演示逻辑执行；'
                          '改代码不会改变步骤）' % lang.upper())
        self.code_frame.config(text=frame_text)
        self.root.title('算法可视化 — %s' % name)
        self.status_var.set('已载入模板：%s（%s）' % (name, mode_text))
        self.log('[就绪] 已载入模板：%s（%s）' % (name, mode_text))

    def new_custom(self):
        """切到自定义代码模板：给出可编辑的 solve 起步代码。"""
        name = 'Python - 自定义代码'
        current = self.code_text.get('1.0', 'end-1c').strip()
        if current and current != TEMPLATES[name]['code'].strip():
            if not messagebox.askyesno(
                    '新建自定义代码', '这会覆盖当前编辑器里的代码，确定吗？'):
                return
        self.load_template(name)

    def on_template_selected(self, _event=None):
        name = self.template_combo.get()
        if name not in TEMPLATES:
            return
        current = self.code_text.get('1.0', 'end-1c').strip()
        if current and current != TEMPLATES[name]['code'].strip():
            if not messagebox.askyesno(
                    '载入模板',
                    '载入「%s」会覆盖当前编辑器里的代码，确定吗？' % name):
                self.template_combo.set(self.current_template
                                        or list(TEMPLATES)[0])
                return
        self.load_template(name)

    def open_file(self):
        path = filedialog.askopenfilename(
            title='打开代码文件',
            filetypes=[('Python 文件', '*.py'),
                       ('C/C++ 文件', '*.cpp *.c *.h'),
                       ('Java 文件', '*.java'),
                       ('文本文件', '*.txt'),
                       ('所有文件', '*.*')])
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
        except OSError as e:
            messagebox.showerror('打开失败', str(e))
            return
        self.set_language(infer_lang_from_path(path))
        self.set_code(content)
        self.current_path = path
        self.current_template = None
        self.line_map = None
        self.code_frame.config(
            text='代码（已打开文件：按 Python 执行；定义 solve 则逐步执行该函数，'
                 '否则逐步执行整个文件）')
        self.root.title('算法可视化 — %s' % path)
        self.status_var.set('已打开文件：%s（将停留在这个文件）' % path)
        self.log('[就绪] 已打开文件：%s' % path)

    # ---------------- 运行控制 ----------------

    def set_buttons_running(self, running):
        self.run_btn.config(state='disabled' if running else 'normal')
        state = 'normal' if running else 'disabled'
        self.step_btn.config(state=state)
        self.play_btn.config(state=state)
        self.stop_btn.config(state=state)
        # 运行中锁定代码编辑器，防止行号和 trace 错位
        self.code_text.config(state='disabled' if running else 'normal')

    def run(self):
        if self.running:
            messagebox.showinfo('提示', '正在运行中，请先点“停止”或等它结束')
            return
        code = self.code_text.get('1.0', 'end-1c')
        meta = TEMPLATES.get(self.current_template)
        lang = meta.get('lang', 'python') if meta else 'python'
        # 模板给显式 setup/entry；自定义代码 / 打开文件时为 None，
        # 由 AlgorithmStepper 根据 solve 的签名自动推断。
        setup = meta.get('setup') if meta else None
        entry = meta.get('entry') if meta else None
        if lang == 'python':
            exec_code = code
            self.line_map = None
            if not code.strip():
                messagebox.showerror('提示', '代码为空，请输入要运行的 Python 代码')
                return
        else:
            # cpp/java：优先真执行（检测到编译器时），否则回退模拟模式
            exec_code = meta['python_ref']
            self.line_map = meta.get('line_map')
        nums = parse_nums(self.nums_var.get())
        if nums is None:
            messagebox.showerror('提示',
                                 '数组输入有误：请输入用空格隔开的整数，'
                                 '例如 1 3 5 7 9')
            return
        target_text = self.target_var.get().strip()
        target = None
        if target_text:
            try:
                target = int(target_text)
            except ValueError:
                messagebox.showerror('提示',
                                     'target 必须是整数，排序算法可以留空')
                return
        nums2 = None
        if self.nums2_var.get().strip():
            nums2 = parse_nums(self.nums2_var.get())
            if nums2 is None:
                messagebox.showerror('提示',
                                     '第二组数据输入有误：请输入用空格隔开的整数')
                return

        self.step_count = 0
        self.current_vars = None
        self._clear_log()
        if lang != 'python' and _find_compiler(lang):
            self._start_native(lang, code, meta, nums, target, nums2)
            return
        if lang != 'python':
            self.log('[模拟模式] 未检测到 %s，使用内置等价脚本演示 %s'
                     % ('g++ (MinGW)' if lang == 'cpp' else 'javac (JDK)',
                        self.current_template))
            if code.strip() != meta['code'].strip():
                if not messagebox.askyesno(
                        '模拟模式',
                        '当前是 %s 模拟模式：演示步骤按内置逻辑执行，'
                        '你对代码的修改不会改变执行过程。\n\n继续运行吗？'
                        % lang.upper()):
                    return
        self.log('[开始] 正在运行...')
        self.highlight_line(1)
        self.stepper = AlgorithmStepper()
        self.running = True
        self.set_buttons_running(True)
        self.thread = threading.Thread(
            target=self.stepper.run,
            args=(exec_code, nums, target, setup, entry, nums2),
            daemon=True)
        self.thread.start()
        self._schedule_poll()

    def _start_native(self, lang, code, meta, nums, target, nums2):
        """启动 C++/Java 真执行：内置模板用插桩源码，改动代码用自定义生成。"""
        template_code = meta['code'].strip()
        custom = None
        tname = None
        if code.strip() != template_code:
            if not code.strip():
                messagebox.showerror('提示',
                                     '代码为空，请输入要运行的 %s 代码'
                                     % lang.upper())
                return
            custom = code
        else:
            tname = self.current_template
        self.line_map = None
        tool = 'g++ (MinGW)' if lang == 'cpp' else 'javac (JDK)'
        what = self.current_template if tname else '自定义代码'
        self.log('[真执行] 检测到 %s，正在编译运行 %s' % (tool, what))
        self.log('[开始] 正在运行...')
        self.highlight_line(1)
        self.stepper = NativeStepper()
        self.running = True
        self.set_buttons_running(True)
        self.thread = threading.Thread(
            target=self.stepper.run,
            args=(lang, nums, target, nums2),
            kwargs={'template_name': tname, 'custom_code': custom},
            daemon=True)
        self.thread.start()
        self._schedule_poll()

    def step(self):
        if self.running and self.stepper is not None \
                and self.stepper.paused.is_set():
            self.stepper.resume.set()

    def toggle_play(self):
        if not self.running:
            messagebox.showinfo('提示', '请先点“运行”开始执行')
            return
        self.playing = not self.playing
        if self.playing:
            self.play_btn.config(text='暂停播放')
            self.play_tick()
        else:
            self.play_btn.config(text='自动播放')

    def play_tick(self):
        if self.playing and self.running:
            self.step()
            delay = max(30, int(self.speed_var.get() * 1000))
            self.play_job = self.root.after(delay, self.play_tick)
        else:
            self.stop_play()

    def stop_play(self):
        self.playing = False
        self.play_btn.config(text='自动播放')
        if self.play_job is not None:
            self.root.after_cancel(self.play_job)
            self.play_job = None

    def stop(self):
        if self.stepper is not None:
            self.stepper.stop_flag.set()
            self.stepper.resume.set()

    # ---------------- 队列轮询 / 渲染 ----------------

    def _schedule_poll(self):
        if self.poll_job is not None:
            self.root.after_cancel(self.poll_job)
        self.poll_job = self.root.after(50, self.poll_queue)

    def poll_queue(self):
        try:
            while True:
                item = self.stepper.q.get_nowait()
                self.handle_item(item)
        except queue.Empty:
            pass
        if self.running:
            self.poll_job = self.root.after(50, self.poll_queue)
        else:
            self.poll_job = None

    def handle_item(self, item):
        t = item['type']
        if t == 'line':
            self.step_count += 1
            self.current_vars = item['vars']
            lineno = item['lineno']
            display = self.line_map.get(lineno, lineno) \
                if self.line_map else lineno
            self.highlight_line(display)
            self.render_state(item['vars'], highlight=set())
            self.status_var.set('第 %d 步 — 黄色高亮行 = 下一步将要执行'
                                % self.step_count)
            self.log('[第 %d 步] 高亮第 %d 行' % (self.step_count,
                                                   display))
        elif t == 'done':
            self.current_vars = item.get('vars') or self.current_vars
            result = item.get('result')
            highlight = set()
            if isinstance(result, int) and not isinstance(result, bool):
                _, arr = get_array(self.current_vars or {})
                if arr is not None and 0 <= result < len(arr):
                    highlight = {result}
            self.render_state(self.current_vars or {}, highlight)
            self.running = False
            self.set_buttons_running(False)
            self.stop_play()
            if result is None:
                self.status_var.set('执行完成')
                self.log('[完成] 执行完成')
            else:
                self.status_var.set('执行完成，返回值 = %s' % fmt_value(result))
                self.log('[完成] 返回值 = %s' % fmt_value(result))
        elif t == 'error':
            self.running = False
            self.set_buttons_running(False)
            self.stop_play()
            self.status_var.set('运行出错')
            self.log('[出错] %s' % item['message'])
            messagebox.showerror('运行出错', item['message'])
        elif t == 'stopped':
            self.running = False
            self.set_buttons_running(False)
            self.stop_play()
            self.status_var.set('已停止')
            self.log('[停止] 已手动停止')

    def render_state(self, vars_, highlight=()):
        self.array_view.draw_state(vars_, highlight)
        self.update_var_panel(vars_)

    def update_var_panel(self, vars_):
        self.var_tree.delete(*self.var_tree.get_children())
        for name in sorted_var_names(vars_):
            self.var_tree.insert('', 'end', values=(name,
                                                     fmt_value(vars_[name])))

    # ---------------- 日志 ----------------

    def log(self, message):
        self.log_text.config(state='normal')
        self.log_text.insert('end', message + '\n')
        self.log_text.see('end')
        self.log_text.config(state='disabled')

    def _clear_log(self):
        self.log_text.config(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.config(state='disabled')

    # ---------------- 退出 ----------------

    def on_close(self):
        self.stop_play()
        if self.stepper is not None:
            self.stepper.stop_flag.set()
            self.stepper.resume.set()
        self.root.destroy()


def main():
    if tk is None:
        print('未检测到 tkinter，无法启动 tkinter 桌面版；'
              '请改用 Electron 版（npm run dev）或安装带 tkinter 的 Python。')
        return
    root = tk.Tk()
    app = App(root)
    root.protocol('WM_DELETE_WINDOW', app.on_close)
    root.mainloop()


if __name__ == '__main__':
    main()
