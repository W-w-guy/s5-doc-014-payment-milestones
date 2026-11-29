# -*- coding: utf-8 -*-
"""AC2：比例合计不等于 100% 的夹具必须输出 milestone_sum_mismatch。

三条判据互相独立，任何一条坏了都必须单独变红：
  · 不平的夹具要报（t2 / p2 / r2 比例不平）
  · 平的夹具不许误报（t1 / p1 / r1 / a1）
  · 只有金额不平的夹具（a2）报的必须是「金额合计」而不是「比例合计」
最后一条是归因断言：如果两条判据的触发条件总是一起成立，变红了也说不清是谁失效。
"""
import extractor

CODE = "milestone_sum_mismatch"

RATIO_BAD = ["t2_table_ratio_mismatch", "p2_paragraph_ratio_mismatch", "r2_ratio_only_mismatch"]
CLEAN = ["t1_table_basic", "p1_paragraph_basic", "r1_ratio_only", "a1_amount_only"]


def _codes(res):
    return [i["code"] for i in res["issues"]]


def test_ratio_mismatch_fixtures_are_flagged(contracts):
    for fid in RATIO_BAD:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert _codes(got) == [CODE], (fid, got["issues"])


def test_ratio_mismatch_detail_mentions_ratio(contracts):
    for fid in RATIO_BAD:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert "比例合计" in got["issues"][0]["detail"], (fid, got["issues"])


def test_matching_fixtures_are_not_flagged(contracts):
    """平的夹具不许误报——只判「坏的要报」而不判「好的不报」，规则改坏一半也能过。"""
    for fid in CLEAN:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert got["issues"] == [], (fid, got["issues"])


def test_amount_only_mismatch_blames_amount_not_ratio(contracts):
    """a2 的比例全空（跳过比例判据），只有金额不平，报错必须指向金额。"""
    got = extractor.extract(contracts["a2_amount_only_mismatch"], contract_id="a2")
    assert _codes(got) == [CODE]
    assert "金额合计" in got["issues"][0]["detail"]
    assert "比例合计" not in got["issues"][0]["detail"]


def test_ratio_sum_is_exactly_10000_bp(contracts):
    """判别式是 == 10000，不是 >= 或「差不多」。"""
    got = extractor.extract(contracts["t2_table_ratio_mismatch"], contract_id="t2")
    assert sum(m["ratio_bp"] for m in got["milestones"]) == 10500
    assert got["issues"][0]["detail"].endswith("（差 500）")


def test_tolerance_boundary_one_fen_passes_two_fails():
    """金额合计容差 ±1 分：差 1 分不报，差 2 分必须报。

    ★ 必须用会产生尾差的输入（…99 / …98），差整元的话容差等于没测。
    """
    head = ("| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n"
            "| --- | --- | --- | --- |\n")
    ok = ("本合同含税总价为人民币 90,000.00 元。\n" + head +
          "| 首付款 | 50% | 44,999.99 | 签约后5个工作日 |\n"
          "| 尾款 | 50% | 45,000.00 | 验收后10个工作日 |\n")
    r = extractor.extract(ok, contract_id="tol1")
    assert r["total_fen"] == 9000000
    assert r["issues"] == [], r["issues"]

    bad = ("本合同含税总价为人民币 90,000.00 元。\n" + head +
           "| 首付款 | 50% | 44,999.98 | 签约后5个工作日 |\n"
           "| 尾款 | 50% | 45,000.00 | 验收后10个工作日 |\n")
    r2 = extractor.extract(bad, contract_id="tol2")
    assert [i["code"] for i in r2["issues"]] == [CODE], r2["issues"]
    assert "金额合计" in r2["issues"][0]["detail"]


def test_missing_ratio_skips_ratio_check_only():
    """缺一个比例时跳过比例判据，但金额判据该照常工作。

    构造：金额 30,000 + 20,000 = 50,000 == 含税总额 50,000（金额平），
    比例只填了一个（30%），比例合计不可判 → 不许拿「只有 3000 基点」当不平报出来。
    """
    head = ("| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n"
            "| --- | --- | --- | --- |\n")
    txt = ("本合同含税总价为人民币 50,000.00 元。\n" + head +
           "| 首付款 | 30% | 30,000.00 | 签约后5个工作日 |\n"
           "| 进度款 | | 20,000.00 | 验收后10个工作日 |\n")
    r = extractor.extract(txt, contract_id="partial")
    assert [m["ratio_bp"] for m in r["milestones"]] == [3000, None]
    assert r["issues"] == [], r["issues"]


def test_missing_amount_skips_amount_check_only():
    """对称：缺一个金额时跳过金额判据，比例不平仍要报。"""
    head = ("| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n"
            "| --- | --- | --- | --- |\n")
    txt = ("本合同含税总价为人民币 50,000.00 元。\n" + head +
           "| 首付款 | 30% | 30,000.00 | 签约后5个工作日 |\n"
           "| 尾款 | 60% | | 验收后10个工作日 |\n")
    r = extractor.extract(txt, contract_id="partial2")
    assert [i["code"] for i in r["issues"]] == [CODE]
    assert "比例合计" in r["issues"][0]["detail"]
