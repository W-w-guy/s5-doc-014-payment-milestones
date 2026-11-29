# -*- coding: utf-8 -*-
"""AC4：表格式夹具不调用大模型（mock 调用次数为 0）。

这条最容易写成假绿：如果计数器根本没接上，「== 0」永远成立。
所以必须同时具备三条：
  · 正向：表格式夹具 llm_calls == 0
  · 反向：段落式夹具 llm_calls == 1（证明计数器活着、分支真的分开了）
  · 直证：直接调一次 doc010，计数从 0 变 1（证明计数机制本身有效）
"""
import doc010
import extractor

TABLE = ["t1_table_basic", "t2_table_ratio_mismatch",
         "r1_ratio_only", "r2_ratio_only_mismatch",
         "a1_amount_only", "a2_amount_only_mismatch"]
PARA = ["p1_paragraph_basic", "p2_paragraph_ratio_mismatch"]

HEAD = ("| 期次 | 付款比例 | 付款金额（元） | 付款时间 |\n"
        "| --- | --- | --- | --- |\n")


def test_table_fixtures_make_zero_llm_calls(contracts):
    for fid in TABLE:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert got["source"] == "table", (fid, got["source"])
        assert got["llm_calls"] == 0, (fid, got["llm_calls"])


def test_paragraph_fixtures_do_call_the_service(contracts):
    """反向对照：段落式必须调一次，否则「0 次」可能只是因为桩没接上。"""
    for fid in PARA:
        got = extractor.extract(contracts[fid], contract_id=fid)
        assert got["source"] == "doc010", (fid, got["source"])
        assert got["llm_calls"] == 1, (fid, got["llm_calls"])


def test_counter_itself_is_alive():
    """直证计数机制：不经过 extractor，直接调桩也必须让计数 +1。"""
    doc010.reset()
    assert doc010.call_count() == 0
    doc010.extract_amount_payment("首付款 30% 60,000.00 元")
    assert doc010.call_count() == 1
    doc010.extract_amount_payment("尾款 70% 140,000.00 元")
    assert doc010.call_count() == 2
    doc010.reset()
    assert doc010.call_count() == 0


def test_extract_resets_counter_each_call(contracts):
    """每次 extract 前清零，否则连续调用时计数会累积，判据就失真。"""
    a = extractor.extract(contracts["p1_paragraph_basic"])
    b = extractor.extract(contracts["p1_paragraph_basic"])
    assert a["llm_calls"] == b["llm_calls"] == 1


def test_same_content_table_vs_paragraph():
    """同内容的 A/B：加一张表就必须完全不调服务。

    这段文本里既有表格也有「首付款……30%」这种段落句，如果实现是「先扫段落
    再补表格」，计数就会是 1；只有真正「有表就走规则路径」才是 0。
    """
    text = ("本合同含税总价为人民币 100,000.00 元。\n"
            "双方约定首付款按合同总价的 30% 支付，进度款 50%，尾款 20%。\n" + HEAD +
            "| 首付款 | 30% | 30,000.00 | 签约后5个工作日 |\n"
            "| 进度款 | 50% | 50,000.00 | 验收后10个工作日 |\n"
            "| 尾款 | 20% | 20,000.00 | 2026-12-31 |\n")
    got = extractor.extract(text, contract_id="ab")
    assert got["source"] == "table"
    assert got["llm_calls"] == 0
    assert len(got["milestones"]) == 3
    assert got["issues"] == []

    no_table = ("本合同含税总价为人民币 100,000.00 元。\n"
                "首付款金额为 30,000.00 元，占 30%，签约后5个工作日支付。\n"
                "进度款金额为 50,000.00 元，占 50%，验收后10个工作日支付。\n"
                "尾款金额为 20,000.00 元，占 20%，付款日为 2026-12-31。\n")
    got2 = extractor.extract(no_table, contract_id="ab2")
    assert got2["source"] == "doc010"
    assert got2["llm_calls"] == 1
    assert len(got2["milestones"]) == 3


def test_header_without_required_columns_falls_back():
    """表头缺列时不认成付款表，必须回落到服务路径（否则会抽出空节点）。"""
    text = ("本合同含税总价为人民币 100,000.00 元。\n"
            "| 序号 | 事项 |\n| --- | --- |\n| 1 | 交付设备 |\n"
            "首付款金额为 30,000.00 元，占 30%，签约后5个工作日支付。\n")
    got = extractor.extract(text, contract_id="noheader")
    assert got["source"] == "doc010"
    assert got["llm_calls"] == 1
