# 验收证据

逐条对应工单四条验收标准，给出可复核命令与真实输出原文。所有输出均为实际运行结果（Windows 11 / Python 3.11.7 与 Ubuntu 22.04 / Python 3.12.3 各跑一遍，见 docs/）。

【验收证据（四元组）】

AC1 原文：8 份夹具的节点数量、顺序、ratio_bp 与期望输出一致（pytest 通过）
判定方式：8 份虚构合同放在 data/contracts/，期望输出是【手写】在 tools/gen_fixtures.py 里的字面量并导出到 data/expected.json，与被测实现相互独立；测试从磁盘读合同正文、跑 pkg/extractor.py、逐字段与手写期望比对（节点数、seq 顺序、name、ratio_bp、amount_fen、trigger_type、due_date、page_no 八项）。另单独断言 30% 必须等于 3000 基点、跨页表格 4 行不丢且页号为 1/1/2/2。
复核命令：python -m pytest tests/test_ac1_fixtures.py -v
实际输出原文：35 passed。test_fixture_count_is_eight PASS（8 份，4 类各 2 份）；test_node_count_and_order[8 份] 全 PASS；test_ratio_bp_matches[8 份] 全 PASS；test_amount_fen_matches[8 份] 全 PASS；test_trigger_and_due_date[8 份] 全 PASS；test_ratio_bp_unit_is_basis_points PASS（ratio_bp=3000，合计 10000）；test_cross_page_table_keeps_all_rows PASS（page_no=[1,1,2,2]）。

AC2 原文：比例合计不等于 100% 的夹具输出 milestone_sum_mismatch
判定方式：三组判据互相独立——① 比例不平的 t2/p2/r2 必须报且 detail 含「比例合计」；② 平的 t1/p1/r1/a1 不许误报；③ 只有金额不平的 a2 报的必须是「金额合计」而不是「比例合计」（归因断言）。另用两条自造文本测容差边界：差 1 分不报、差 2 分必须报（金额 44,999.99+45,000.00 对总额 90,000.00，用会产生尾差的输入，不用整元）。
复核命令：python -m pytest tests/test_ac2_ratio_sum.py -v
实际输出原文：8 passed。test_ratio_mismatch_fixtures_are_flagged PASS（t2『比例合计 10500 基点 != 10000（差 500）』、p2 与 r2『比例合计 9000 基点 != 10000（差 -1000）』）；test_ratio_mismatch_detail_mentions_ratio PASS；test_matching_fixtures_are_not_flagged PASS（4 份全无 issue）；test_amount_only_mismatch_blames_amount_not_ratio PASS（detail 为『金额合计 10000000 分 != 含税总额 14000000 分（差 -4000000）』且不含「比例合计」）；test_ratio_sum_is_exactly_10000_bp PASS（detail 末尾「（差 500）」）；test_tolerance_boundary_one_fen_passes_two_fails PASS（差 1 分 issues=[]、差 2 分报 code=milestone_sum_mismatch）；test_missing_ratio_skips_ratio_check_only PASS；test_missing_amount_skips_amount_check_only PASS。

AC3 原文：只写比例的夹具中各节点 amount_fen 为空（测试断言）
判定方式：r1/r2 两份只写比例的夹具，其含税总额在正文里是【已知】的（12 万），所以「总额 × 比例推算金额」在技术上完全可行——断言 amount_fen 全为 None 才能证明「不推算」这条口径真的生效。配二条反证：① 总额与比例都齐全（说明 None 不是算不出来，而是不许算）；② 对称口径 a1 只写金额时 ratio_bp 也全为 None（不许用金额÷总额反算）。
复核命令：python -m pytest tests/test_ac3_ratio_only.py -v
实际输出原文：5 passed。test_ratio_only_amounts_are_all_none PASS（r1=[None,None]、r2=[None,None]）；test_ratio_only_total_is_known_so_inference_was_possible PASS（total_fen=12000000、比例齐全，按比例算出来的金额分别为 3600000/8400000，均 > 0）；test_ratio_only_does_not_invent_amounts PASS；test_amount_only_ratios_are_all_none PASS（a1 ratio_bp=[None,None]，total_fen=9000000）；test_ratio_text_is_preserved_in_quote PASS。

AC4 原文：表格式夹具不调用大模型（mock 调用次数为 0）
判定方式：DOC-010 抽取服务用接口桩 pkg/doc010.py 实现，桩内维护调用计数。三条一起判：① 6 份含表格的夹具 llm_calls 必须为 0 且 source=table；② 2 份段落式夹具 llm_calls 必须为 1 且 source=doc010（反向证明计数器活着、两条路径真的分开）；③ 不经 extractor、直接调一次桩，计数必须 0→1→2（直证计数机制本身有效）。另加同内容 A/B：同一段文字加一张付款表 llm_calls=0，改成纯段落 llm_calls=1，两者节点数都是 3；以及表头缺列（只有序号/事项）时必须回落到服务路径。
复核命令：python -m pytest tests/test_ac4_no_llm.py -v
实际输出原文：6 passed。test_table_fixtures_make_zero_llm_calls PASS（6 份全 source=table、llm_calls=0）；test_paragraph_fixtures_do_call_the_service PASS（2 份全 source=doc010、llm_calls=1）；test_counter_itself_is_alive PASS（0→1→2→reset→0）；test_extract_resets_counter_each_call PASS（两次调用都是 1）；test_same_content_table_vs_paragraph PASS（表格版 llm_calls=0、段落版 llm_calls=1，各 3 个节点）；test_header_without_required_columns_falls_back PASS。

E1 原文（工单【交付物】清单：付款节点抽取模块、8 份虚构合同夹具与期望输出、pytest 测试、README）
判定方式：逐项清点文件，且分项测试数之和必须等于全量（漏跑文件会立刻暴露）。
复核命令：python -m pytest -v --no-header -p no:cacheprovider -o addopts=
实际输出原文：69 passed。分项之和 = 全量：AC1 35 + AC2 8 + AC3 5 + AC4 6 + 契约 15 = 69。交付物对应：抽取模块 pkg/extractor.py + pkg/engine.py + pkg/doc010.py；夹具 data/contracts/*.txt 8 份 + data/expected.json；测试 tests/ 五个文件 69 条；README.md。

E2 原文（质量要求）：变异测试——把规则改坏后断言必须变红，且不许把坏代码留在交付件里
判定方式：16 处关键规则逐个改坏，每轮跑全量业务测试必须变红；三类结果分开计（CAUGHT 抓到 / MISSED 仍全绿 / INVALID 锚点没命中）。所有变异只在系统临时目录的副本里做，交付树全程只读，跑完比对 pkg/*.py 的 sha256；打包环节另设闸门，源树出现任何被改坏的写法即拒绝打包（rc=2 并报编号），闸门自身另有 20 项自测含「失效则检不出」的自证。
复核命令：python tools/mutate.py ; python tools/selftest_gate.py
实际输出原文：变异 16 个：CAUGHT 16，MISSED 0，INVALID 0；「交付树未被改动 PASS | 4 个文件 sha256 一致」。GATE SELFTEST PASS（0 项失败），含 16 条逐条注入被拒 + 清单置空后检不出 + 排除规则不误伤 __init__.py + 每条 PII 模式各一条违规样例必须命中。

【一键复跑】

复核命令：python verify.py --strict
实际输出原文（Windows 11 / Python 3.11.7，把交付 zip 解压到全新目录后运行，同 docs/verify_win.log）：
[PASS] AC0 夹具与手写定义一致（可复现）  [CHECK] 夹具与期望输出一致  8/8  PASS
[PASS] AC0.1 8 份夹具覆盖 4 类各 2 份  n=8 {'amount_only': 2, 'paragraph': 2, 'ratio_only': 2, 'table': 2}
[PASS] AC1 节点数量/顺序/ratio_bp 与期望一致  35 passed
[PASS] AC2 比例合计不等 100% 报 milestone_sum_mismatch  8 passed
[PASS] AC3 只写比例时 amount_fen 为空  5 passed
[PASS] AC4 表格式夹具不调用大模型  6 passed
[PASS] AC5 契约/日期规则/复核队列  15 passed
[PASS] AC6 全量测试  69 passed
[PASS] AC6.1 分项之和 == 全量  35 + 8 + 5 + 6 + 15 = 69 / 全量 69
[PASS] AC7 变异自测  CAUGHT 16 / MISSED 0 / INVALID 0
[PASS] AC8 包内无真实个人信息/客户名称  scanned=30 hits=0
[PASS] AC9 打包闸门与扫描器自测  GATE SELFTEST PASS（0 项失败）
[PASS] AC10 打包幂等（连打两次同 sha256）  两次一致

SUMMARY 13/13 PASS | SKIP 0（未真跑，不计入通过）

实际输出原文（Ubuntu 22.04 / Python 3.12.3，git clone 后运行，同 docs/verify_ubuntu.log）：
[PASS] AC0 夹具与手写定义一致（可复现）  [CHECK] 夹具与期望输出一致  8/8  PASS
[PASS] AC0.1 8 份夹具覆盖 4 类各 2 份  n=8 {'amount_only': 2, 'paragraph': 2, 'ratio_only': 2, 'table': 2}
[PASS] AC1 节点数量/顺序/ratio_bp 与期望一致  35 passed
[PASS] AC2 比例合计不等 100% 报 milestone_sum_mismatch  8 passed
[PASS] AC3 只写比例时 amount_fen 为空  5 passed
[PASS] AC4 表格式夹具不调用大模型  6 passed
[PASS] AC5 契约/日期规则/复核队列  15 passed
[PASS] AC6 全量测试  69 passed
[PASS] AC6.1 分项之和 == 全量  35 + 8 + 5 + 6 + 15 = 69 / 全量 69
[PASS] AC7 变异自测  CAUGHT 16 / MISSED 0 / INVALID 0
[PASS] AC8 包内无真实个人信息/客户名称  scanned=30 hits=0
[PASS] AC9 打包闸门与扫描器自测  GATE SELFTEST PASS（0 项失败）
[PASS] AC10 打包幂等（连打两次同 sha256）  两次一致

SUMMARY 13/13 PASS | SKIP 0（未真跑，不计入通过）

跨平台一致性说明：两侧 13 项结论与 69 条测试、16 处变异完全一致；SHA256SUMS 内 30 个文件在两侧 sha256sum -c 均 0 条 FAILED。zip 自身字节不跨平台可比——同一份源码在不同 zlib 实现下 deflate 输出不同（Windows 侧 3696909d…、Ubuntu 侧 07e7a21f…），故幂等性只声明同平台连打两次一致（AC10），跨平台比对对象是文件内容而非 zip 字节。

【实现过程中修掉的四个真实缺陷】

1. **时间列用「付款」当兜底键，被「付款比例」命中**：表头 `期次|付款比例|付款金额（元）|付款时间` 按包含匹配取列，`_col_index(header, "时间", "付款")` 会把「付款比例」当成时间列，于是 8 份夹具的 `trigger_type` 全部变成 `other`、`due_date` 全为 None。是手写期望输出（AC1）把它抓出来的——如果期望也是实现算出来的，这个 bug 会一路带到交付。

2. **跨页表格中间夹空行 → 后两行被截断**：`【第 N 页】` 前面通常有空行，第一版遇到空行就判定表格结束，t2 只解析出 4 行中的 2 行。

3. **含税总额正则不容「人民币」**：原文写「含税总价为人民币 140,000.00 元」，`含税总价\s*(?:为|是)?\s*` 与数字之间的「人民币」导致 `total_fen` 全为 None，合计校验整条失效。

4. **含税总额曾被「（含税），占合同总价的 30%」骗到**：宽松写法 `含税[^0-9]{0,8}(\d+)` 会跨过分句把「30」当总额。改为要求「含税」紧跟 总价/总额/金额，并用一条测试专门锁住这个陷阱。

【交付件不含客户名称】

工单要求交付物中不出现客户名称。全文以「会员空间平台」「集成方」这类通用行业描述指代，
`tools/pii_scan.py` 对整包做手机号/身份证/邮箱/银行卡与禁用词扫描，实测「PII 与客户名称命中：无」。
该扫描器自身也有反向自测：每条模式都配一条违规样例，必须真能命中（见 AC9）。
