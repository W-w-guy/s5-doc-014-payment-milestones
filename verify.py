# -*- coding: utf-8 -*-
"""一键复跑：夹具一致性 -> 四条 AC 分项 -> 全量 -> 变异 -> 闸门 -> PII -> 幂等。

用法：
    python verify.py            # 全量（含变异，约 30 秒）
    python verify.py --fast     # 跳过变异与闸门自测
    python verify.py --strict   # 缺任何依赖即判 FAIL（交付方自验用）

退出码 0 表示全过。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = FAIL = SKIP = 0
FAILED = []

PYTEST_BASE = [sys.executable, "-m", "pytest", "-v", "--no-header",
               "-p", "no:cacheprovider", "-o", "addopts="]


def rec(ok, name, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] %s%s" % (name, ("  " + detail) if detail else ""))
    else:
        FAIL += 1
        FAILED.append(name)
        print("[FAIL] %s%s" % (name, ("  " + detail) if detail else ""))


def skip(name, why):
    global SKIP
    SKIP += 1
    print("[SKIP] %s  %s" % (name, why))


def run(args, **kw):
    r = subprocess.run(args, cwd=HERE, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", **kw)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def count_passed(out):
    """数 PASSED 行，不解析汇总行。

    坑：包内 pytest.ini 若已含 addopts=-q，再传 -q 就是双重静默，输出全是进度点、
    没有汇总行，正则取总数会拿到 0（看起来像一条都没跑）。统一 -o addopts= + -v。
    """
    return len(re.findall(r"\bPASSED\b", out))


def pytest_file(rel, label):
    rc, out = run(PYTEST_BASE + [rel])
    n = count_passed(out)
    rec(rc == 0 and n > 0, label, "%d passed" % n)
    return n


def main(argv):
    strict = "--strict" in argv
    fast = "--fast" in argv

    rc, out = run([sys.executable, "tools/gen_fixtures.py", "--check"])
    rec(rc == 0, "AC0 夹具与手写定义一致（可复现）",
        (out.strip().splitlines() or [""])[-1][:70])

    exp = json.load(open(os.path.join(HERE, "data", "expected.json"), encoding="utf-8"))
    kinds = {}
    for fid, e in exp.items():
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    want = {"table": 2, "paragraph": 2, "ratio_only": 2, "amount_only": 2}
    rec(len(exp) == 8 and kinds == want, "AC0.1 8 份夹具覆盖 4 类各 2 份",
        "n=%d %s" % (len(exp), kinds))

    n1 = pytest_file("tests/test_ac1_fixtures.py", "AC1 节点数量/顺序/ratio_bp 与期望一致")
    n2 = pytest_file("tests/test_ac2_ratio_sum.py", "AC2 比例合计不等 100% 报 milestone_sum_mismatch")
    n3 = pytest_file("tests/test_ac3_ratio_only.py", "AC3 只写比例时 amount_fen 为空")
    n4 = pytest_file("tests/test_ac4_no_llm.py", "AC4 表格式夹具不调用大模型")
    n5 = pytest_file("tests/test_contract.py", "AC5 契约/日期规则/复核队列")

    rc, out = run(PYTEST_BASE)
    total = count_passed(out)
    rec(rc == 0 and total > 0, "AC6 全量测试", "%d passed" % total)
    s = n1 + n2 + n3 + n4 + n5
    rec(s == total, "AC6.1 分项之和 == 全量",
        "%d + %d + %d + %d + %d = %d / 全量 %d" % (n1, n2, n3, n4, n5, s, total))

    if fast:
        skip("AC7 变异自测", "--fast")
        skip("AC9 打包闸门自测", "--fast")
    else:
        rc, out = run([sys.executable, "tools/mutate.py"])
        m = re.search(r"变异 (\d+) 个：CAUGHT (\d+)，MISSED (\d+)，INVALID (\d+)", out)
        if m:
            tot, c, ms, inv = (int(x) for x in m.groups())
            rec(rc == 0 and ms == 0 and inv == 0 and c == tot,
                "AC7 变异自测", "CAUGHT %d / MISSED %d / INVALID %d" % (c, ms, inv))
        else:
            rec(False, "AC7 变异自测", "输出无法解析")

    rc, out = run([sys.executable, "tools/pii_scan.py"])
    mm = re.search(r"RESULT scanned=(\d+) hits=(\d+)", out)
    rec(rc == 0 and mm and mm.group(2) == "0", "AC8 包内无真实个人信息/客户名称",
        ("scanned=%s hits=%s" % mm.groups()) if mm else "无 RESULT 行")

    if not fast:
        rc, out = run([sys.executable, "tools/selftest_gate.py"])
        rec(rc == 0, "AC9 打包闸门与扫描器自测",
            (out.strip().splitlines() or [""])[-1][:60])

    # AC10 打包幂等：同一份源树连打两次，zip 的 sha256 必须相同
    rc1, o1 = run([sys.executable, "tools/make_zip.py"])
    h1 = re.search(r"zip sha256 = ([0-9a-f]{64})", o1)
    rc2, o2 = run([sys.executable, "tools/make_zip.py"])
    h2 = re.search(r"zip sha256 = ([0-9a-f]{64})", o2)
    rec(bool(h1 and h2 and h1.group(1) == h2.group(1)),
        "AC10 打包幂等（连打两次同 sha256）",
        "两次一致" if (h1 and h2) else "未产出")

    print()
    print("SUMMARY %d/%d PASS | SKIP %d（未真跑，不计入通过）"
          % (PASS, PASS + FAIL, SKIP))
    if strict and SKIP:
        print("STRICT: 有 %d 项被跳过，判 FAIL" % SKIP)
        return 1
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
