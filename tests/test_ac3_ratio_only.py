# -*- coding: utf-8 -*-
"""AC3：只写比例的夹具里，各节点 amount_fen 必须为空（不许用总额乘比例推算）。

★ 关键：这两份夹具的含税总额是【已知】的，所以「推算得出金额」在技术上是
  完全可行的。断言 amount_fen is None 才能真正证明「不推算」这条口径生效；
  若总额缺失，None 是唯一可能的结果，断言就等于没测。
"""
import extractor

RATIO_ONLY = ["r1_ratio_only", "r2_ratio_only_mismatch"]


def test_ratio_only_amounts_are_all_none(contracts):
    for fid in RATIO_ONLY:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert got["milestones"], fid
        for m in got["milestones"]:
            assert m["amount_fen"] is None, (fid, m)


def test_ratio_only_total_is_known_so_inference_was_possible(contracts):
    """反证：总额存在且比例齐全，所以 None 不是「算不出来」而是「不许算」。"""
    for fid in RATIO_ONLY:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert got["total_fen"] and got["total_fen"] > 0, fid
        assert all(m["ratio_bp"] is not None for m in got["milestones"]), fid
        would_be = [got["total_fen"] * m["ratio_bp"] // 10000 for m in got["milestones"]]
        assert all(v > 0 for v in would_be), fid


def test_ratio_only_does_not_invent_amounts(contracts):
    """逐节点核对：不能出现任何金额（哪怕只填了一个也不行）。"""
    got = extractor.extract(contracts["r1_ratio_only"])
    assert [m["amount_fen"] for m in got["milestones"]] == [None, None]


def test_amount_only_ratios_are_all_none(contracts):
    """对称口径：只写金额时比例也不许用「金额 ÷ 总额」反算。"""
    got = extractor.extract(contracts["a1_amount_only"])
    assert [m["ratio_bp"] for m in got["milestones"]] == [None, None]
    assert got["total_fen"] == 9000000


def test_ratio_text_is_preserved_in_quote(contracts):
    """原文片段要留在 quote 里，便于人工复核时回看。"""
    got = extractor.extract(contracts["r1_ratio_only"])
    assert all("30%" in m["quote"] or "70%" in m["quote"] for m in got["milestones"])
