# 数据来源与可复核性

## 一句话

本交付件里所有合同样本都是**虚构的**，由 `tools/gen_fixtures.py` 用固定字面量生成，
不含任何真实个人信息或企业信息；生成与校验都可一条命令复跑。

## 生成物与生成方式

| 产出 | 生成脚本 | 规模 | 重跑命令 |
|---|---|---|---|
| `data/contracts/*.txt` | `tools/gen_fixtures.py` | 8 份虚构合同（表格式 2 / 段落式 2 / 只写比例 2 / 只写金额 2） | `python tools/gen_fixtures.py` |
| `data/expected.json` | `tools/gen_fixtures.py` | 8 份手写期望输出 | `python tools/gen_fixtures.py` |

**为什么不需要随机种子**：合同正文与期望输出都是脚本里的**字面量**，不是随机采样结果，
因此每次生成逐字节相同。`python tools/gen_fixtures.py --check` 会比对磁盘上的文件与
字面量是否一致，不一致返回 rc=2——这样「夹具被人手改过」也能被发现。

**为什么期望输出是手写的**：如果期望输出由被测实现算出来，那么实现有 bug 时期望会跟着错，
测试永远是绿的。本次靠这份独立的期望抓出了 3 个真实实现缺陷（见 ACCEPTANCE.md 末节）。

## 不是真实数据的三条保证

1. 公司名、人名一律不出现：合同标题只写「设备采购与付款协议（虚构样本，仅供测试）」这类通用描述。
2. 金额、比例、日期全部为构造值：如 140,000.00 / 30% / 2026-12-31。
3. 交付物中不出现客户名称，全文以「会员空间平台」「集成方」指代。

## PII 扫描（可复核）

复核命令：`python tools/pii_scan.py`

```
扫描文件 25 个（跳过：SHA256SUMS, data/forbidden_terms.txt, tools/pii_scan.py, tools/selftest_gate.py）
禁用词 2 个（来源 forbidden_terms.txt）
PII 与客户名称命中：无
RESULT scanned=25 hits=0
```

跳过的四个文件及原因：`tools/pii_scan.py` 含正则原文与示例；`data/forbidden_terms.txt` 是词表本身；
`tools/selftest_gate.py` 必须内置违规样例才能证明扫描器真能命中（否则「0 命中」无法证伪）；
`SHA256SUMS` 只是哈希清单。跳过的文件名会逐个打印，所以「0 命中」是可复核的，不是靠隐藏。

`scanned=` 的数字会随运行产物变化（跑过 pytest 会多出 `docs/` 下的日志），
**契约只有一条：`hits=0`**。

## 扫描器自己的反向自测

`python tools/selftest_gate.py` 的第 5 组：为每条禁止模式（手机号/身份证/邮箱/银行卡/禁用词）
各构造一条违规样例，断言必须命中；再对整包扫描断言 0 命中。两条都过才算扫描器有效。
