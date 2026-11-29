# S5-DOC-014 付款节点的结构化抽取与比例合计校验

从合同文本中抽取付款节点列表 `payment_milestones`，并校验比例/金额合计。
纯 Python 标准库实现，零第三方依赖、零网络调用。

## 运行与测试

```bash
python -m pytest -v                 # 全部测试（69 条）
python verify.py --strict           # 一键复跑：夹具→四条 AC→全量→变异→闸门→PII→幂等
python tools/gen_fixtures.py --check   # 确认夹具与手写定义一致
python tools/mutate.py              # 变异测试（16 处改坏必须全被抓到）
python tools/pii_scan.py            # 包内 PII 与客户名称扫描
python tools/make_zip.py            # 打包（含变异残留闸门与幂等校验）
```

## 对外 API

```python
from pkg import extractor
r = extractor.extract(contract_text, contract_id="c-001")
# r = {contract_id, source, total_fen, milestones, issues, llm_calls,
#      review_status, approved_by}
```

每个节点：

| 字段 | 说明 |
|---|---|
| seq | 节点序号，从 1 开始，按原文顺序 |
| name | 首付款 / 进度款 / 第三期款 / 尾款 / 质保金… |
| ratio_bp | 比例，单位**基点**（30% → 3000） |
| amount_fen | 金额，单位**分**（42,000.00 元 → 4200000）；原文没写则为 None |
| trigger_type | after_sign / after_acceptance / fixed_date / other |
| trigger_text | 原文片段，人工复核用 |
| due_date | 仅 fixed_date 落具体日期（ISO），其余一律 None |
| quote | 该节点所在原文行/句的前 80 字 |
| page_no | 所在页码（识别 `【第 N 页】` 标记，表格跨页不会丢行） |

复核闸门：`to_review_queue()` 入队，`approve()` 通过后才能 `export()`，
未复核就导出会抛 `ReviewRequired`。

## 规则说明

**抽取路径**

1. 表头识别：一行里命中 ≥3 个列名关键词（期次/比例/金额/时间/付款）且含 `|`，
   即认定为付款表；随后的 `|` 行逐行读取，**跨页时遇到 `【第 N 页】` 更新页码继续读**。
   不是表就跳过。
2. 没有表 → 调 DOC-010「金额与付款」抽取服务（本单按【依赖】约定用接口桩
   `pkg/doc010.py`，返回原始片段，**不做任何换算**）。真接时把桩里的计数换成 HTTP 即可。
3. 数值换算全部由程序完成：比例用 `Decimal` 定标成基点、金额按字符串切分算分，
   **全程不出现浮点**（`verify.py` 的 AC5 用 AST 检查 pkg/ 里没有浮点常量、
   没有 `float()`、没有真除法）。

**比例与金额的合计校验**

- 比例合计必须等于 `RATIO_TOTAL_BP = 10000`；不等则 `milestone_sum_mismatch`。
- 金额合计必须等于含税总额，容差 `AMOUNT_TOLERANCE_FEN = 1` 分（±1 分内放过）。
- **字段不齐时跳过对应判据**，不把「没填」当成「加起来不对」：
  缺任意一个比例 → 跳过比例判据；缺任意一个金额 → 跳过金额判据。
- 因此单条 issue 的 `detail` 会写明是「比例合计」还是「金额合计」不平，便于归因。

**不推算**

- 只写比例 → `amount_fen` 一律 None，**不用「总额 × 比例」反推**。
- 只写金额 → `ratio_bp` 一律 None，**不用「金额 ÷ 总额」反算**。
- 「签约后 N 个工作日」只保留 `trigger_text`，**不推算具体日期**；
  即使这句话里顺带出现了某个日期（如「预计 2026-12-05 前」），`due_date` 仍为 None。
  只有 `fixed_date` 类型才落 `due_date`。

**触发类型判定**（顺序敏感，先具体后笼统）

```
含「签约」/「签订」 -> after_sign
含「验收」/「质保」 -> after_acceptance
能匹配到具体日期     -> fixed_date
其余                -> other
```

## 目录

```
pkg/engine.py      规则常量、正则、换算（变异测试只改这里）
pkg/extractor.py   对外 API、表头识别、节点组装、合计校验、复核闸门
pkg/doc010.py      DOC-010 抽取服务接口桩（带调用计数，供 AC4 断言）
data/contracts/    8 份虚构合同（4 类 × 2）
data/expected.json 手写的期望输出（与被测实现相互独立）
tests/             69 条测试，按 AC 分项
tools/             夹具生成、变异测试、打包闸门、PII 扫描、闸门自测
docs/              双平台运行日志
```

## 数据说明

全部合同均为虚构样本，公司名、金额、日期都是构造值，不含任何真实个人信息或
企业信息；交付物中不出现客户名称（`tools/pii_scan.py` 实测 0 命中）。
