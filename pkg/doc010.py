# -*- coding: utf-8 -*-
"""DOC-010「金额与付款」抽取服务的接口桩（本单【依赖】为空，按约定用桩先行）。

为什么要桩而不是真调模型：
  1) 工单本单范围写明「优先走规则路径……没有表格时调用 DOC-010 抽取服务」，
     表格路径必须完全不经过这里；AC4 要证明的就是这一点。
  2) 桩自带调用计数，测试可以断言「表格式夹具调用次数 == 0」，
     并配一条反向用例「段落式夹具调用次数 > 0」——否则计数为 0 也可能
     只是因为桩压根没接上，是假绿。

真实对接点：把 CALLS 自增换成 HTTP 调用即可，返回结构保持不变。
"""
from __future__ import annotations

import re
import sys
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import engine as E

CALLS = 0            # 本进程内被调用的次数
LOG = []             # 每次调用的入参长度，便于排查


def reset():
    global CALLS
    CALLS = 0
    del LOG[:]


def call_count() -> int:
    return CALLS


def extract_amount_payment(text: str):
    """返回原始片段（不做任何数值换算——换算是程序的事，不是模型的事）。"""
    global CALLS
    CALLS += 1
    LOG.append(len(text or ""))

    rows = []
    # 按句切分：中文句号、分号、换行
    parts = re.split(r"[。；\n]+", text or "")
    for seg in parts:
        seg = seg.strip()
        if not seg:
            continue
        name = None
        for nm in E.MILESTONE_NAMES:
            if nm in seg:
                name = nm
                break
        if not name:
            continue
        ratio = E.RATIO_RE.search(seg)
        amount = E.AMOUNT_RE.search(seg)
        rows.append({
            "name": name,
            "ratio_text": ratio.group(1) + "%" if ratio else None,
            "amount_text": amount.group(0).replace(" 元", "元") if amount else None,
            "time_text": seg,
        })
    return rows
