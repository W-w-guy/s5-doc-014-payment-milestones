# -*- coding: utf-8 -*-
"""契约层：API 形状、触发类型与日期规则、复核队列、金额不用浮点。

这些不是编号 AC，但工单正文明确写了，属于【交付物】与【统一技术约定】的硬要求。
"""
import re
import os
import sys

import pytest

import doc010
import engine as E
import extractor

SPAN_KEYS = {"seq", "name", "ratio_bp", "amount_fen", "trigger_type",
             "trigger_text", "due_date", "quote", "page_no"}
RESULT_KEYS = {"contract_id", "source", "total_fen", "milestones", "issues",
               "llm_calls", "review_status", "approved_by"}


def test_result_shape():
    r = extractor.extract("含税总价为 100.00 元。\n", contract_id="x")
    assert set(r.keys()) == RESULT_KEYS
    assert r["review_status"] == "pending_review"
    assert r["approved_by"] is None


def test_milestone_shape(contracts):
    r = extractor.extract(contracts["t1_table_basic"])
    for m in r["milestones"]:
        assert set(m.keys()) == SPAN_KEYS, set(m.keys()) ^ SPAN_KEYS
        assert isinstance(m["seq"], int)
        assert isinstance(m["page_no"], int)
        assert isinstance(m["ratio_bp"], (int, type(None)))
        assert isinstance(m["amount_fen"], (int, type(None)))


def test_trigger_types_and_due_date_rules(contracts):
    """「签约后 N 个工作日」只留 trigger_text，不推算日期；固定日期才落 due_date。"""
    r = extractor.extract(contracts["t1_table_basic"])
    m1, m3 = r["milestones"][0], r["milestones"][2]
    assert m1["trigger_type"] == "after_sign"
    assert m1["due_date"] is None
    assert "签约后5个工作日" in m1["trigger_text"]
    assert m3["trigger_type"] == "fixed_date"
    assert m3["due_date"] == "2026-12-31"


def test_sign_trigger_text_containing_a_date_still_gets_no_due_date():
    """★ 反证：即使 trigger_text 里出现了具体日期，after_sign 也不许落 due_date。

    这条专门防「把 NO_DUE_DATE_TRIGGERS 删掉也不算错」——本例里 DATE_RE 能匹配到
    2026-12-05，一旦开关失效 due_date 就会变成该日期。
    """
    text = ("| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n"
            "| --- | --- | --- | --- |\n"
            "| 首付款 | 100% | 1,000.00 | 签约后5个工作日内（预计 2026-12-05 前） |\n")
    r = extractor.extract(text, contract_id="due")
    m = r["milestones"][0]
    assert m["trigger_type"] == "after_sign"
    assert E.DATE_RE.search(m["trigger_text"]) is not None   # 日期确实在原文里
    assert m["due_date"] is None                            # 但仍然不落日期


def test_due_date_format_is_iso():
    text = ("| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n"
            "| --- | --- | --- | --- |\n"
            "| 尾款 | 100% | 1,000.00 | 2027年3月9日 |\n")
    r = extractor.extract(text, contract_id="iso")
    assert r["milestones"][0]["due_date"] == "2027-03-09"


def test_review_queue_blocks_export():
    """工单：抽取结果进入人工核对队列，不得直接对外发送。"""
    r = extractor.extract("含税总价为 100.00 元。\n", contract_id="q")
    q = []
    item = extractor.to_review_queue(r, q)
    assert q and item["review_status"] == "pending_review"
    with pytest.raises(extractor.ReviewRequired):
        extractor.export(item)


def test_export_after_approve():
    r = extractor.extract("含税总价为 100.00 元。\n", contract_id="q2")
    ok = extractor.approve(r, "reviewer-a")
    out = extractor.export(ok)
    assert out["approved_by"] == "reviewer-a"
    assert out["contract_id"] == "q2"


def test_approve_requires_reviewer():
    r = extractor.extract("含税总价为 100.00 元。\n", contract_id="q3")
    with pytest.raises(ValueError):
        extractor.approve(r, "")


def test_no_float_in_money_path():
    """金额一律以分存整数：pkg/ 的 AST 里不许出现浮点常量或 float() 调用。

    ★ 不能用「按行正则找小数」：文档字符串里的例句（如「42,000.00」）会被误判，
      而真正的浮点运算也可能写成 1e3 / float 变量间接传入。
      用 ast 逐节点判，既能放过字符串，也不会漏掉 1e3 这种写法。
    """
    import ast
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pkg = os.path.join(here, "pkg")
    bad = []
    for name in sorted(os.listdir(pkg)):
        if not name.endswith(".py"):
            continue
        src = open(os.path.join(pkg, name), encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, float):
                bad.append((name, node.lineno, "浮点常量", repr(node.value)))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "float":
                bad.append((name, node.lineno, "float() 调用", ""))
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                # 除法只允许出现在 Decimal 定标（bp_from_text）里
                bad.append((name, node.lineno, "真除法 /", ""))
    allowed = [b for b in bad if b[0] == "engine.py" and b[2] == "真除法 /"]
    assert len(allowed) <= 1, allowed
    others = [b for b in bad if b not in allowed]
    assert others == [], others


def test_money_path_is_integer_only():
    """运行期直证：算出来的每一个分和基点都是 int，不是 float 也不是 bool。"""
    import engine as E
    for args in [("1", None), ("1", "5"), ("1,234,567", "89"), ("0", "01")]:
        v = E.fen_from_text(*args)
        assert type(v) is int, (args, type(v))
    for raw in ["30", "30.5", "33.33", "100", "0.5"]:
        v = E.bp_from_text(raw)
        assert type(v) is int, (raw, type(v))


def test_fen_conversion_is_exact():
    """分换算逐位核对，避免精度问题。"""
    assert E.fen_from_text("1", None) == 100
    assert E.fen_from_text("1", "5") == 150
    assert E.fen_from_text("1", "05") == 105
    assert E.fen_from_text("1,234,567", "89") == 123456789
    assert E.fen_from_text("0", "01") == 1


def test_bp_conversion_is_exact():
    assert E.bp_from_text("30") == 3000
    assert E.bp_from_text("30.5") == 3050
    assert E.bp_from_text("33.33") == 3333
    assert E.bp_from_text("100") == 10000
    assert E.bp_from_text("0.5") == 50


def test_total_regex_not_fooled_by_incidental_numbers():
    """含税总额不许被「…元（含税），占合同总价的 30%」这种句子骗成 30。"""
    text = ("本合同含税总价为人民币 200,000.00 元。\n"
            "甲方应于合同签订后支付首付款，金额为 60,000.00 元（含税），占合同总价的 30%。\n"
            "进度款金额为 120,000.00 元，占 60%，于验收后支付。\n"
            "尾款金额为 20,000.00 元，占 10%，付款日为 2027-02-28。\n")
    r = extractor.extract(text, contract_id="tricky")
    assert r["total_fen"] == 20000000, r["total_fen"]


def test_empty_and_degenerate_input():
    for bad in ("", None, "   ", "没有任何金额的说明文字。"):
        r = extractor.extract(bad, contract_id="empty")
        assert r["milestones"] == [] or isinstance(r["milestones"], list)
        assert r["issues"] == []
        assert r["total_fen"] is None


def test_doc010_stub_returns_raw_only():
    """桩只返回原始片段，不做换算——换算是程序的事（工单明文）。"""
    doc010.reset()
    rows = doc010.extract_amount_payment("首付款金额为 60,000.00 元，占 30%。")
    assert rows and rows[0]["ratio_text"] == "30%"
    assert "60,000.00" in rows[0]["amount_text"]
    assert "ratio_bp" not in rows[0] and "amount_fen" not in rows[0]
