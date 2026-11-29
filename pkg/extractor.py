# -*- coding: utf-8 -*-
"""付款节点抽取：优先规则路径（表格），没有表格才走 DOC-010 桩。

对外 API：
    extract(contract_text, contract_id=None) -> Result(dict)
    to_review_queue(result)                   -> 进入人工复核队列（不对外发送）
    approve(result, reviewer) / export(result) -> 复核通过后才允许导出

设计要点（都对应工单原文）：
  · 「AI 不计算金额，所有数值换算由程序完成」——换算全在 engine.fen_from_text /
    bp_from_text，DOC-010 只返回原始片段。
  · 「只有比例没有金额的节点，金额留空，不用总额乘比例推算」——见 RATIO_ONLY_NO_AMOUNT。
  · 「各节点比例合计须等于 10000，金额合计须等于含税总额（容差 ±1 分）」——
    两者都只在「该字段齐全」时校验，缺字段不误判。
  · 「签约后 N 个工作日只保留 trigger_text，不推算具体日期」——见 NO_DUE_DATE_TRIGGERS。
"""
from __future__ import annotations

import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import doc010
import engine as E

PAGE_RE = re.compile(r"【\s*第\s*(\d+)\s*页\s*】")


class ReviewRequired(RuntimeError):
    """未复核就导出。"""


def _page_of(line, cur):
    m = PAGE_RE.search(line)
    return int(m.group(1)) if m else cur


def _find_table(lines):
    """返回 (start_idx, header_cells, rows, page) 或 None。

    rows 里每项是 (cells, page_no)。表格跨页时允许中间出现【第 N 页】标记：
    遇到标记就更新当前页并继续收集，不当成表格结束——否则跨页表格会被截成半张。
    """
    page_at = 1
    for i, line in enumerate(lines):
        if E.is_header_line(line) and "|" in line:
            header = E.split_row(line)
            rows = []
            rows_page = page_at
            j = i + 1
            while j < len(lines):
                s = lines[j].strip()
                if PAGE_RE.search(s):
                    rows_page = int(PAGE_RE.search(s).group(1))
                    j += 1
                    continue
                if not s:
                    j += 1
                    continue
                if not s.startswith("|"):
                    break
                cells = E.split_row(s)
                if not E.is_separator_row(cells):
                    rows.append((cells, rows_page))
                j += 1
            if rows:
                return i, header, rows, page_at
        page_at = _page_of(line, page_at)
    return None


def _col_index(header, *keys):
    for idx, cell in enumerate(header):
        for k in keys:
            if k in cell:
                return idx
    return None


def _cell(cells, idx):
    if idx is None or idx >= len(cells):
        return ""
    return cells[idx].strip()


def _mk(name, ratio_text, amount_text, time_text, page_no, quote, total_fen):
    """把一段原始片段换成结构化节点。所有数值换算在此完成。"""
    ratio_bp = None
    if ratio_text:
        m = E.RATIO_RE.search(ratio_text) or E.RATIO_RE.search(str(ratio_text))
        raw = m.group(1) if m else str(ratio_text).strip().rstrip("%")
        try:
            ratio_bp = E.bp_from_text(raw)
        except Exception:
            ratio_bp = None

    amount_fen = None
    if amount_text:
        txt = str(amount_text).strip()
        m = E.AMOUNT_RE.search(txt)
        if not m:
            # 表格单元格是裸数字（42,000.00），整串匹配才算数
            m = E.AMOUNT_BARE_RE.match(txt)
        if m:
            amount_fen = E.fen_from_text(m.group(1), m.group(2))

    tt = E.trigger_type_of(time_text or "")
    # 只写比例时不许用总额反推金额（开关关掉才会走这条路，用于变异自证）
    if amount_fen is None and ratio_bp is not None and not E.RATIO_ONLY_NO_AMOUNT:
        if total_fen:
            amount_fen = (total_fen * ratio_bp + E.RATIO_TOTAL_BP // 2) // E.RATIO_TOTAL_BP
    # 只写金额时不许用总额反算比例
    if ratio_bp is None and amount_fen is not None and not E.AMOUNT_ONLY_NO_RATIO:
        if total_fen:
            ratio_bp = (amount_fen * E.RATIO_TOTAL_BP + total_fen // 2) // total_fen

    return {
        "name": name,
        "ratio_bp": ratio_bp,
        "amount_fen": amount_fen,
        "trigger_type": tt,
        "trigger_text": (time_text or "").strip(),
        "due_date": E.due_date_of(time_text or "", tt),
        "quote": (quote or "").strip()[:80],
        "page_no": page_no,
    }


def _total_fen_of(text):
    m = E.TOTAL_RE.search(text or "")
    if not m:
        return None
    return E.fen_from_text(m.group(1), m.group(2))


def extract(contract_text, contract_id=None):
    doc010.reset()
    text = contract_text or ""
    lines = text.splitlines()
    total_fen = _total_fen_of(text)

    found = _find_table(lines)
    milestones = []
    source = "table"

    if found:
        start, header, rows, start_page = found
        # ★ 时间列不能拿「付款」当兜底键：表头里「付款比例」「付款金额」都含「付款」，
        #   按包含匹配会把比例列当成时间列，于是每个节点的 trigger_type 全变 other。
        #   实测踩过一次（8 份夹具全部 trigger_type=other）。
        i_name = _col_index(header, "期次", "期数")
        i_ratio = _col_index(header, "比例")
        i_amount = _col_index(header, "金额")
        i_time = _col_index(header, "时间")
        for idx, (cells, row_page) in enumerate(rows, start=1):
            name = _cell(cells, i_name) or ("第%d期" % idx)
            m = _mk(name, _cell(cells, i_ratio), _cell(cells, i_amount),
                    _cell(cells, i_time), row_page, "|".join(cells), total_fen)
            m["seq"] = idx
            milestones.append(m)
    else:
        # 没有表格 -> 调 DOC-010（接口桩），返回原始片段后由程序换算
        source = "doc010"
        page = 1
        for ln in lines:
            page = _page_of(ln, page)
        for idx, raw in enumerate(doc010.extract_amount_payment(text), start=1):
            m = _mk(raw["name"], raw["ratio_text"], raw["amount_text"],
                    raw["time_text"], page, raw["time_text"], total_fen)
            m["seq"] = idx
            milestones.append(m)

    issues = []
    ratios = [m["ratio_bp"] for m in milestones]
    if E.ENFORCE_RATIO_SUM and milestones and all(r is not None for r in ratios):
        s = sum(ratios)
        if s != E.RATIO_TOTAL_BP:
            issues.append({"code": E.ISSUE_RATIO,
                           "detail": "比例合计 %d 基点 != %d（差 %d）"
                                     % (s, E.RATIO_TOTAL_BP, s - E.RATIO_TOTAL_BP)})

    amounts = [m["amount_fen"] for m in milestones]
    if (E.ENFORCE_AMOUNT_SUM and milestones and total_fen is not None
            and all(a is not None for a in amounts)):
        s = sum(amounts)
        if abs(s - total_fen) > E.AMOUNT_TOLERANCE_FEN:
            issues.append({"code": E.ISSUE_RATIO,
                           "detail": "金额合计 %d 分 != 含税总额 %d 分（差 %d）"
                                     % (s, total_fen, s - total_fen)})

    return {
        "contract_id": contract_id,
        "source": source,
        "total_fen": total_fen,
        "milestones": milestones,
        "issues": issues,
        "llm_calls": doc010.call_count(),
        "review_status": "pending_review",
        "approved_by": None,
    }


def to_review_queue(result, queue=None):
    """进入人工复核队列。工单要求：抽取结果不得直接对外发送。"""
    item = dict(result)
    item["review_status"] = "pending_review"
    if queue is not None:
        queue.append(item)
    return item


def approve(result, reviewer):
    if not reviewer:
        raise ValueError("复核人不能为空")
    result = dict(result)
    result["review_status"] = "approved"
    result["approved_by"] = reviewer
    return result


def export(result):
    """只有复核通过才允许导出（对外发送）。"""
    if result.get("review_status") != "approved":
        raise ReviewRequired(
            "抽取结果必须先经人工复核通过才能对外发送（当前状态：%s）"
            % result.get("review_status"))
    return {
        "contract_id": result.get("contract_id"),
        "milestones": result.get("milestones") or [],
        "approved_by": result.get("approved_by"),
    }
