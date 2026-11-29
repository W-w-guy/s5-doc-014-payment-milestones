# -*- coding: utf-8 -*-
"""AC1：8 份夹具的节点数量、顺序、ratio_bp 与期望输出一致。

期望输出是【手写】在 tools/gen_fixtures.py 里的字面量（不是被测实现算出来的），
两者的独立性保证了这条断言真的能抓错——本次就是靠它抓出三个实现缺陷：
  ① 时间列用「付款」当兜底键，被「付款比例」命中 → trigger_type 全变 other
  ② 跨页表格中间夹空行 → 后两行被截断
  ③ 含税总额正则不容「人民币」→ total_fen 全为 None
"""
import os

import pytest

import extractor


FIXTURES = [
    "t1_table_basic", "t2_table_ratio_mismatch",
    "p1_paragraph_basic", "p2_paragraph_ratio_mismatch",
    "r1_ratio_only", "r2_ratio_only_mismatch",
    "a1_amount_only", "a2_amount_only_mismatch",
]


def test_fixture_count_is_eight(contracts, expected):
    assert len(contracts) == 8, sorted(contracts)
    assert set(contracts) == set(expected)
    assert sorted(contracts) == sorted(FIXTURES)


@pytest.mark.parametrize("fid", FIXTURES)
def test_node_count_and_order(fid, contracts, expected):
    got = extractor.extract(contracts[fid], contract_id=fid)
    exp = expected[fid]["milestones"]
    assert len(got["milestones"]) == len(exp), (fid, [m["name"] for m in got["milestones"]])
    assert [m["seq"] for m in got["milestones"]] == [1, 2, 3, 4][:len(exp)]
    assert [m["name"] for m in got["milestones"]] == [m["name"] for m in exp]


@pytest.mark.parametrize("fid", FIXTURES)
def test_ratio_bp_matches(fid, contracts, expected):
    got = extractor.extract(contracts[fid], contract_id=fid)
    exp = expected[fid]["milestones"]
    assert [m["ratio_bp"] for m in got["milestones"]] == [m["ratio_bp"] for m in exp], fid


@pytest.mark.parametrize("fid", FIXTURES)
def test_amount_fen_matches(fid, contracts, expected):
    got = extractor.extract(contracts[fid], contract_id=fid)
    exp = expected[fid]["milestones"]
    assert [m["amount_fen"] for m in got["milestones"]] == [m["amount_fen"] for m in exp], fid


@pytest.mark.parametrize("fid", FIXTURES)
def test_trigger_and_due_date(fid, contracts, expected):
    got = extractor.extract(contracts[fid], contract_id=fid)
    exp = expected[fid]["milestones"]
    assert [m["trigger_type"] for m in got["milestones"]] == [m["trigger_type"] for m in exp]
    assert [m["due_date"] for m in got["milestones"]] == [m["due_date"] for m in exp]


def test_ratio_bp_unit_is_basis_points(contracts):
    """30% 必须是 3000 基点，不是 30 也不是 0.3。"""
    got = extractor.extract(contracts["t1_table_basic"])
    assert got["milestones"][0]["ratio_bp"] == 3000
    assert sum(m["ratio_bp"] for m in got["milestones"]) == 10000


def test_cross_page_table_keeps_all_rows(contracts):
    """t2 的表格跨两页，4 行一行都不能丢。"""
    got = extractor.extract(contracts["t2_table_ratio_mismatch"])
    assert len(got["milestones"]) == 4
    assert [m["page_no"] for m in got["milestones"]] == [1, 1, 2, 2]
