# -*- coding: utf-8 -*-
"""规则与常量集中在本文件（变异测试只改这里）。

为什么集中：变异脚本按 ENGINE_REL 逐个替换锚点，规则若散落在 extractor.py /
doc010.py 里，那些锚点会「没命中」，看起来是变异无效，实际是那条防线从未被验证。
"""
from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP

# ---- 金额与比例口径 ----
RATIO_TOTAL_BP = 10000          # 100% 记 10000 基点，30% -> 3000
AMOUNT_TOLERANCE_FEN = 1        # 节点金额合计与含税总额的容差（±1 分）
ENFORCE_RATIO_SUM = True        # 任一节点缺比例时跳过（不误判）
ENFORCE_AMOUNT_SUM = True       # 任一节点缺金额时跳过（不误判）

# 只写比例时，金额必须留空，禁止用「总额 × 比例」反推
RATIO_ONLY_NO_AMOUNT = True
# 只写金额时，比例也必须留空，禁止用「金额 ÷ 总额」反算
AMOUNT_ONLY_NO_RATIO = True

# 这些触发类型只保留 trigger_text，不推算具体日期
NO_DUE_DATE_TRIGGERS = ("after_sign", "after_acceptance", "other")

ISSUE_RATIO = "milestone_sum_mismatch"

# ---- 触发类型判定（顺序敏感：先具体后笼统） ----
TRIGGER_RULES = (
    ("签约", "after_sign"),
    ("签订", "after_sign"),
    ("验收", "after_acceptance"),
    ("质保", "after_acceptance"),
)

# ---- 名称词表：段落式抽取靠它定位节点 ----
MILESTONE_NAMES = (
    "首付款", "预付款", "进度款", "尾款", "质保金",
    "第一期款", "第二期款", "第三期款", "第四期款",
)

DATE_RE = re.compile(r"(\d{4})\s*[-/年]\s*(\d{1,2})\s*[-/月]\s*(\d{1,2})\s*日?")
RATIO_RE = re.compile(r"(\d{1,3}(?:\.\d{1,2})?)\s*%")
# 金额：允许千分位、允许带「元」；不带小数的整数元也接受
AMOUNT_RE = re.compile(r"([0-9][0-9,]*)(?:\.(\d{1,2}))?\s*元")
# 表格单元格里的金额不带「元」字，单独一条：必须整串就是一个数，
# 不能用上面的正则，否则表格列永远解析不出金额。
AMOUNT_BARE_RE = re.compile(r"^([0-9][0-9,]*)(?:\.(\d{1,2}))?$")
# 含税总额：必须「含税」紧跟 总价/总额/金额，中间不许夹其它字。
# 松写成 `含税[^0-9]{0,8}(\d+)` 会被「金额为 60,000.00 元（含税），占合同总价的 30%」
# 这种句子骗到，把 30 当成总额——实测踩过一次。
TOTAL_RE = re.compile(r"含税(?:总价|总额|金额)\s*(?:为|是)?\s*(?:人民币)?\s*([0-9][0-9,]*)(?:\.(\d{1,2}))?")

# 表头识别：至少命中 3 个列名关键词
HEADER_KEYS = ("期次", "比例", "金额", "时间", "付款")


def fen_from_text(int_part: str, frac_part: str) -> int:
    """「42,000.00」-> 4200000 分。全程整数运算，不出现 float。"""
    ip = int_part.replace(",", "").strip()
    frac = (frac_part or "0").ljust(2, "0")[:2]
    return int(ip) * 100 + int(frac)


def bp_from_text(s: str) -> int:
    """「30%」-> 3000；「30.5%」-> 3050。用 Decimal 定标，仍是整数结果。"""
    d = Decimal(s).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int((d * 100).to_integral_value(rounding=ROUND_HALF_UP))


def trigger_type_of(text: str) -> str:
    for kw, tt in TRIGGER_RULES:
        if kw in text:
            return tt
    if DATE_RE.search(text):
        return "fixed_date"
    return "other"


def due_date_of(trigger_text: str, trigger_type: str):
    """只有固定日期才落 due_date；「签约后 N 个工作日」一律只留原文。"""
    if trigger_type not in NO_DUE_DATE_TRIGGERS:
        m = DATE_RE.search(trigger_text)
        if m:
            return "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def is_header_line(line: str) -> bool:
    return sum(1 for k in HEADER_KEYS if k in line) >= 3


def split_row(line: str):
    s = line.strip().strip("|")
    cells = [c.strip() for c in s.split("|")]
    return [c for c in cells]


def is_separator_row(cells) -> bool:
    return all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells) and bool(cells)
