# -*- coding: utf-8 -*-
"""变异测试：把关键规则逐处改坏，断言测试必须变红。

三条纪律（都是踩过的坑）：
  1) 变异只在系统临时目录的副本里做，交付树全程只读；跑完比对 pkg/ 的 sha256。
     不能「改了再 finally 还原」——进程被墙钟杀掉就会把坏代码留在包里。
  2) 结果分三类：CAUGHT / MISSED / INVALID。INVALID = 锚点没命中，意思是
     这条防线压根没被验证，必须当缺陷修，不能当噪声放过。
  3) 改完必须真的改变行为才算变异；只改注释、只改名字等于没变异。
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = "pkg/engine.py"

MUTATIONS = [
    ("M1 比例总基准 10000->9999", ENGINE,
     "RATIO_TOTAL_BP = 10000          # 100% 记 10000 基点，30% -> 3000",
     "RATIO_TOTAL_BP = 9999           # 100% 记 10000 基点，30% -> 3000"),
    ("M2 金额容差 1->0 分", ENGINE,
     "AMOUNT_TOLERANCE_FEN = 1        # 节点金额合计与含税总额的容差（±1 分）",
     "AMOUNT_TOLERANCE_FEN = 0        # 节点金额合计与含税总额的容差（±1 分）"),
    ("M3 关掉比例合计判据", ENGINE,
     "ENFORCE_RATIO_SUM = True        # 任一节点缺比例时跳过（不误判）",
     "ENFORCE_RATIO_SUM = False       # 任一节点缺比例时跳过（不误判）"),
    ("M4 关掉金额合计判据", ENGINE,
     "ENFORCE_AMOUNT_SUM = True       # 任一节点缺金额时跳过（不误判）",
     "ENFORCE_AMOUNT_SUM = False      # 任一节点缺金额时跳过（不误判）"),
    ("M5 只写比例时改用总额推算金额", ENGINE,
     "RATIO_ONLY_NO_AMOUNT = True", "RATIO_ONLY_NO_AMOUNT = False"),
    ("M6 只写金额时反算比例", ENGINE,
     "AMOUNT_ONLY_NO_RATIO = True", "AMOUNT_ONLY_NO_RATIO = False"),
    ("M7 取消「不推算日期」的触发类型", ENGINE,
     'NO_DUE_DATE_TRIGGERS = ("after_sign", "after_acceptance", "other")',
     "NO_DUE_DATE_TRIGGERS = ()"),
    ("M8 触发词只认长词，不认「签约」", ENGINE,
     '    ("签约", "after_sign"),', '    ("签订合同", "after_sign"),'),
    ("M9 due_date 判定恒为真（无视触发类型）", ENGINE,
     "    if trigger_type not in NO_DUE_DATE_TRIGGERS:",
     "    if True:"),
    ("M10 表头识别阈值 3->6（表不再被认出）", ENGINE,
     "    return sum(1 for k in HEADER_KEYS if k in line) >= 3",
     "    return sum(1 for k in HEADER_KEYS if k in line) >= 6"),
    ("M11 分换算漏乘 100", ENGINE,
     "    return int(ip) * 100 + int(frac)", "    return int(ip) + int(frac)"),
    ("M12 基点换算漏乘 100", ENGINE,
     "    return int((d * 100).to_integral_value(rounding=ROUND_HALF_UP))",
     "    return int(d.to_integral_value(rounding=ROUND_HALF_UP))"),
    ("M13 含税总额不容「人民币」", ENGINE,
     'TOTAL_RE = re.compile(r"含税(?:总价|总额|金额)\\s*(?:为|是)?\\s*(?:人民币)?\\s*([0-9][0-9,]*)(?:\\.(\\d{1,2}))?")',
     'TOTAL_RE = re.compile(r"含税(?:总价|总额|金额)\\s*(?:为|是)?\\s*([0-9][0-9,]*)(?:\\.(\\d{1,2}))?")'),
    ("M14 页标记正则失效（跨页页号丢失）", "pkg/extractor.py",
     'PAGE_RE = re.compile(r"【\\s*第\\s*(\\d+)\\s*页\\s*】")',
     'PAGE_RE = re.compile(r"【\\s*第\\s*(\\d+)\\s*頁\\s*】")'),
    ("M15 问题码改名", ENGINE,
     'ISSUE_RATIO = "milestone_sum_mismatch"', 'ISSUE_RATIO = "sum_mismatch"'),
    ("M16 复核闸门失效（未复核也能导出）", "pkg/extractor.py",
     '    if result.get("review_status") != "approved":',
     "    if False:"),
]

BUSINESS_TESTS = (
    "tests/test_ac1_fixtures.py",
    "tests/test_ac2_ratio_sum.py",
    "tests/test_ac3_ratio_only.py",
    "tests/test_ac4_no_llm.py",
    "tests/test_contract.py",
)
COPY_DIRS = ("pkg", "tests", "tools", "data")
COPY_FILES = ("pytest.ini",)


def _fingerprint(root):
    h = {}
    for dirpath, dirnames, filenames in os.walk(os.path.join(root, "pkg")):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for f in sorted(filenames):
            if f.endswith(".py"):
                p = os.path.join(dirpath, f)
                h[os.path.relpath(p, root).replace(os.sep, "/")] = \
                    hashlib.sha256(open(p, "rb").read()).hexdigest()
    return h


def _copy_tree(dst):
    for d in COPY_DIRS:
        src = os.path.join(HERE, d)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dst, d),
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc",
                                                          ".pytest_cache"))
    for f in COPY_FILES:
        src = os.path.join(HERE, f)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dst, f))


def _rm(path):
    for dirpath, dirnames, filenames in os.walk(path, topdown=False):
        for f in filenames:
            try:
                os.remove(os.path.join(dirpath, f))
            except OSError:
                pass
        for d in dirnames:
            try:
                os.rmdir(os.path.join(dirpath, d))
            except OSError:
                pass
    try:
        os.rmdir(path)
    except OSError:
        pass


def _run(root):
    args = [sys.executable, "-m", "pytest", "-v", "--no-header",
            "-p", "no:cacheprovider", "-o", "addopts="] + list(BUSINESS_TESTS)
    r = subprocess.run(args, cwd=root, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    failed = sorted({l.split("FAILED ")[1].split("::")[0].strip()
                     for l in out.splitlines() if "FAILED " in l})
    return r.returncode, failed


def main(argv):
    before = _fingerprint(HERE)
    tmp = tempfile.mkdtemp(prefix="mut1932_")
    root = os.path.join(tmp, "pkgroot")
    _copy_tree(root)

    rc0, failed0 = _run(root)
    if rc0 != 0:
        print("原件（未变异）就不绿，变异测试无意义：%s" % failed0)
        _rm(tmp)
        return 3
    print("%-46s %-8s 全部业务测试通过" % ("原件（未变异）", "PASS"))

    caught = missed = invalid = 0
    for name, rel, old, new in MUTATIONS:
        path = os.path.join(root, rel.replace("/", os.sep))
        src = open(path, encoding="utf-8").read()
        if old not in src:
            invalid += 1
            print("%-46s [INVALID] 锚点没命中（%s）" % (name, rel))
            continue
        open(path, "w", encoding="utf-8", newline="\n").write(src.replace(old, new, 1))
        rc, failed = _run(root)
        open(path, "w", encoding="utf-8", newline="\n").write(src)
        if rc != 0 and failed:
            caught += 1
            print("%-46s [CAUGHT]  %s" % (name, ",".join(f.split("/")[-1] for f in failed)))
        else:
            missed += 1
            print("%-46s [MISSED]  仍然全绿" % name)

    rc1, failed1 = _run(root)
    print("%-46s %-8s %s" % ("还原后复跑", "PASS" if rc1 == 0 else "FAIL", failed1))

    after = _fingerprint(HERE)
    same = before == after
    print("%-46s %-8s %s" % ("交付树未被改动", "PASS" if same else "FAIL",
                             "%d 个文件 sha256 一致" % len(after)))
    _rm(tmp)

    print()
    print("变异 %d 个：CAUGHT %d，MISSED %d，INVALID %d"
          % (len(MUTATIONS), caught, missed, invalid))
    if not same:
        return 4
    return 0 if (missed == 0 and invalid == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
