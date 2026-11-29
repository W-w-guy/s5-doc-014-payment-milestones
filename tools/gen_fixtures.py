# -*- coding: utf-8 -*-
"""生成 8 份虚构合同夹具与期望输出。

★ 两条独立路径：
  · 合同正文与期望输出都是【手写】的（本文件下方 CONTRACTS 全为字面量）；
  · 被测实现（pkg/）不参与生成，测试拿实现去比对这份手写期望。
  所以不是「自己算一遍再自己比一遍」。

用法：
    python tools/gen_fixtures.py           # 写 data/contracts/*.txt 与 data/expected.json
    python tools/gen_fixtures.py --check   # 只校验磁盘上的夹具与手写定义一致
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data", "contracts")
EXP = os.path.join(HERE, "data", "expected.json")

HEAD = "| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n| --- | --- | --- | --- |\n"


def _rows(rows):
    out = []
    for r in rows:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out) + "\n"


C = []

# ---------- 表格式 ----------
t1 = ("【第 1 页】\n设备采购与付款协议（虚构样本，仅供测试）\n"
      "本合同含税总价为人民币 140,000.00 元。\n付款安排见下表：\n" + HEAD +
      _rows([["首付款", "30%", "42,000.00", "签约后5个工作日内（预计 2026-12-05 前）"],
             ["进度款", "50%", "70,000.00", "验收后10个工作日"],
             ["尾款", "20%", "28,000.00", "2026-12-31"]]))
C.append({
    "id": "t1_table_basic", "kind": "table",
    "text": t1,
    "expected": {
        "source": "table", "total_fen": 14000000, "llm_calls_zero": True,
        "issues": [],
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": 3000, "amount_fen": 4200000,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "进度款", "ratio_bp": 5000, "amount_fen": 7000000,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
            {"seq": 3, "name": "尾款", "ratio_bp": 2000, "amount_fen": 2800000,
             "trigger_type": "fixed_date", "due_date": "2026-12-31", "page_no": 1},
        ],
    },
})

t2 = ("【第 1 页】\n工程分包付款协议（虚构样本）\n"
      "本合同含税总价为人民币 105,000.00 元。\n" + HEAD +
      _rows([["首付款", "30%", "30,000.00", "签约后5个工作日"],
             ["进度款", "50%", "50,000.00", "验收后10个工作日"]]) +
      "\n【第 2 页】\n" +
      _rows([["第三期款", "15%", "15,000.00", "2026-11-30"],
             ["尾款", "10%", "10,000.00", "2027-01-15"]]))
C.append({
    "id": "t2_table_ratio_mismatch", "kind": "table",
    "text": t2,
    "expected": {
        "source": "table", "total_fen": 10500000, "llm_calls_zero": True,
        "issues": ["milestone_sum_mismatch"],
        "issue_contains": "比例合计",
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": 3000, "amount_fen": 3000000,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "进度款", "ratio_bp": 5000, "amount_fen": 5000000,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
            {"seq": 3, "name": "第三期款", "ratio_bp": 1500, "amount_fen": 1500000,
             "trigger_type": "fixed_date", "due_date": "2026-11-30", "page_no": 2},
            {"seq": 4, "name": "尾款", "ratio_bp": 1000, "amount_fen": 1000000,
             "trigger_type": "fixed_date", "due_date": "2027-01-15", "page_no": 2},
        ],
    },
})

# ---------- 段落式（走 DOC-010 桩） ----------
p1 = ("【第 1 页】\n技术服务合同（虚构样本）\n"
      "本合同含税总价为人民币 200,000.00 元，分三期支付。\n"
      "甲方应于合同签订后支付首付款，金额为 60,000.00 元（含税），占合同总价的 30%。\n"
      "进度款金额为 120,000.00 元，占 60%，于设备验收后 10 个工作日支付。\n"
      "尾款金额为 20,000.00 元，占 10%，付款日为 2027-02-28。\n")
C.append({
    "id": "p1_paragraph_basic", "kind": "paragraph",
    "text": p1,
    "expected": {
        "source": "doc010", "total_fen": 20000000, "llm_calls_zero": False,
        "issues": [],
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": 3000, "amount_fen": 6000000,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "进度款", "ratio_bp": 6000, "amount_fen": 12000000,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
            {"seq": 3, "name": "尾款", "ratio_bp": 1000, "amount_fen": 2000000,
             "trigger_type": "fixed_date", "due_date": "2027-02-28", "page_no": 1},
        ],
    },
})

p2 = ("【第 1 页】\n运维服务合同（虚构样本）\n"
      "本合同含税总价为人民币 135,000.00 元。\n"
      "甲方应于合同签订后支付首付款，金额为 54,000.00 元，占 40%。\n"
      "进度款金额为 54,000.00 元，占 40%，于验收后支付。\n"
      "尾款金额为 27,000.00 元，占 10%，付款日为 2027-03-31。\n")
C.append({
    "id": "p2_paragraph_ratio_mismatch", "kind": "paragraph",
    "text": p2,
    "expected": {
        "source": "doc010", "total_fen": 13500000, "llm_calls_zero": False,
        "issues": ["milestone_sum_mismatch"], "issue_contains": "比例合计",
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": 4000, "amount_fen": 5400000,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "进度款", "ratio_bp": 4000, "amount_fen": 5400000,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
            {"seq": 3, "name": "尾款", "ratio_bp": 1000, "amount_fen": 2700000,
             "trigger_type": "fixed_date", "due_date": "2027-03-31", "page_no": 1},
        ],
    },
})

# ---------- 只写比例 ----------
r1 = ("【第 1 页】\n框架采购协议（虚构样本）\n"
      "本合同含税总价为人民币 120,000.00 元。\n" + HEAD +
      _rows([["首付款", "30%", "", "签约后5个工作日"],
             ["尾款", "70%", "", "验收后10个工作日"]]))
C.append({
    "id": "r1_ratio_only", "kind": "ratio_only",
    "text": r1,
    "expected": {
        "source": "table", "total_fen": 12000000, "llm_calls_zero": True,
        "issues": [], "amount_all_none": True,
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": 3000, "amount_fen": None,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "尾款", "ratio_bp": 7000, "amount_fen": None,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
        ],
    },
})

r2 = ("【第 1 页】\n咨询服务协议（虚构样本）\n"
      "本合同含税总价为人民币 120,000.00 元。\n" + HEAD +
      _rows([["首付款", "50%", "", "签约后5个工作日"],
             ["进度款", "40%", "", "验收后10个工作日"]]))
C.append({
    "id": "r2_ratio_only_mismatch", "kind": "ratio_only",
    "text": r2,
    "expected": {
        "source": "table", "total_fen": 12000000, "llm_calls_zero": True,
        "issues": ["milestone_sum_mismatch"], "issue_contains": "比例合计",
        "amount_all_none": True,
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": 5000, "amount_fen": None,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "进度款", "ratio_bp": 4000, "amount_fen": None,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
        ],
    },
})

# ---------- 只写金额 ----------
a1 = ("【第 1 页】\n设备维保合同（虚构样本）\n"
      "本合同含税总价为人民币 90,000.00 元。\n" + HEAD +
      _rows([["首付款", "", "45,000.00", "签约后5个工作日"],
             ["尾款", "", "45,000.00", "验收后10个工作日"]]))
C.append({
    "id": "a1_amount_only", "kind": "amount_only",
    "text": a1,
    "expected": {
        "source": "table", "total_fen": 9000000, "llm_calls_zero": True,
        "issues": [], "ratio_all_none": True,
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": None, "amount_fen": 4500000,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "尾款", "ratio_bp": None, "amount_fen": 4500000,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
        ],
    },
})

a2 = ("【第 1 页】\n仓储服务合同（虚构样本）\n"
      "本合同含税总价为人民币 140,000.00 元。\n" + HEAD +
      _rows([["首付款", "", "50,000.00", "签约后5个工作日"],
             ["尾款", "", "50,000.00", "验收后10个工作日"]]))
C.append({
    "id": "a2_amount_only_mismatch", "kind": "amount_only",
    "text": a2,
    "expected": {
        "source": "table", "total_fen": 14000000, "llm_calls_zero": True,
        "issues": ["milestone_sum_mismatch"], "issue_contains": "金额合计",
        "ratio_all_none": True,
        "milestones": [
            {"seq": 1, "name": "首付款", "ratio_bp": None, "amount_fen": 5000000,
             "trigger_type": "after_sign", "due_date": None, "page_no": 1},
            {"seq": 2, "name": "尾款", "ratio_bp": None, "amount_fen": 5000000,
             "trigger_type": "after_acceptance", "due_date": None, "page_no": 1},
        ],
    },
})


def all_fixtures():
    return C


def main(argv):
    os.makedirs(OUT, exist_ok=True)
    exp = {}
    for c in C:
        body = c["text"].replace("\r\n", "\n")
        if not body.endswith("\n"):
            body += "\n"
        path = os.path.join(OUT, c["id"] + ".txt")
        if "--check" in argv:
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            if old != body:
                print("[FAIL] 夹具与手写定义不一致：%s" % c["id"])
                return 2
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
        exp[c["id"]] = dict(c["expected"], kind=c["kind"])
    payload = json.dumps(exp, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if "--check" in argv:
        old = open(EXP, encoding="utf-8").read() if os.path.exists(EXP) else None
        if old != payload:
            print("[FAIL] 期望输出与手写定义不一致")
            return 2
        print("[CHECK] 夹具与期望输出一致  8/8  %s" % "PASS")
        return 0
    with open(EXP, "w", encoding="utf-8", newline="\n") as f:
        f.write(payload)
    print("写出 %d 份夹具 -> %s" % (len(C), OUT))
    print("写出期望输出 -> %s（%d 份）" % (EXP, len(exp)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
