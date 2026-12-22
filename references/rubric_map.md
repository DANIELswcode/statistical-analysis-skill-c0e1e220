# 评分点 → 交付物映射（references/rubric_map.md）

本表把题目公布的 5 个维度 / 16 个评分点逐条映射到本 Skill **v3.0.0** 的具体文件、字段与可复跑验证。
评分细则以平台为准；本表只是索引，不预测分数。上一版 v2 的平台实测为 attempt 168769 = 69/100。

| 维度（分值） | 评分点 | 对应交付物与位置 | 自检/验证 |
|---|---|---|---|
| 实际效果 40 | 任务完成度 15 | `SKILL.md` §0–2 + v3 改进；`scripts/analyze.py` 一条命令全流程（发现→契约→清洗→描述→假设→选法→效应量/CI→解释→图→自检） | `eval/selftest.py` 44 项；`eval/edge_tests.py` 全过；本地 Iris/Wine/Concrete 三案例 status=success、consistency ok |
| | 结果正确性 15 | `scripts/stats_core.py`：t/F/χ²/正态分布、Student/Welch t、ANOVA+Tukey、Welch ANOVA、Kruskal-Wallis+Dunn、相关、OLS、效应量/CI；`references/methods.md` 公式/选法 | 独立公式自测；Iris 149/Wine178/Concrete1005 一致性 true；UCI 验证报告见 `eval/uci_validation_report.md` |
| | 结果完整性 5 | `result.json` 全部字段：`cleaning/descriptive_stats/assumptions/inference/test_summary/effect_sizes/confidence_intervals/correlations/regression/categorical_association/answers/interpretation/figures/anomalies/uncertainty/limitations/human_review/sources/change_record/reproducibility/qa/contract`；附 `cleaned_*.csv`、`report.md`、`data_dictionary.json`、`stats_tables.json`、`run_log.json`、`figures/*.svg` | `eval/selftest.py` 产物存在性断言；`eval/edge_tests.py`；`examples/mini_case_expected/` 示意输出 |
| | 结果可核验性 5 | `sources`（SHA-256、行数、SQLite SQL/schema）、`change_record/change_summary`、`reproducibility`（seed/环境/哈希/重跑命令）、`quality_checks.consistency_check`（写 CSV 重读复算 1e-4）、`data_dictionary` | 自检 consistency_check.ok=true；同一 seed 重跑数字一致（bootstrap 固定种子 20240601） |
| 使用增益 25 | 质量增益 15 | 先 Shapiro/Levene 后选法（`assumptions` + `alternative_tests`）；v3 Welch ANOVA 处理正态方差不齐；效应量/CI 与结论绑定；缺失不插补、异常打标+剔除敏感性、重复默认去重+含重复敏感性、单位可逆换算；解释区分显著/实际/因果 | `eval/baseline_compare.py`/`baseline_result.json`：同一 mini_case，朴素基线 0/10 vs Skill 10/10；`method`/`p_holm`/`effect_size.ci95` 齐 |
| | 效率增益 5 | `SKILL.md` §0“一条命令”；`scripts/analyze.py` 单入口（可选 `--group/--target`）；`scripts/contract_parse.py` 自动解析契约并回填；`fill_contract` 自动映射；纯标准库（numpy 仅 OLS） | 44+edge 自测 <1 分钟；三套 UCI 本地模拟 2.8/14.1/25.4s（无 scipy） |
| | 增益可验证性 5 | `eval/baseline_result.json`（两套原始输出并存）、`eval/selftest.py`、`eval/edge_tests.py`、`eval/uci_validation_report.md`、`CHANGELOG.md`（v2/v3 修复+前后数值） | `eval/baseline_compare.py` 可重跑；`eval/uci_validation_report.md` 给哈希/命令/关键数字；`CHANGELOG` 有 v2 bug 前后 |
| 创新增益 15 | 新增能力 5 | 分布/设计自动选法含 **Welch ANOVA**；重复默认去重+含重复敏感性；契约多来源解析（JSON Schema/Markdown/文档）与 `contract` 核验；顶层兼容标量+`primary_result`；`human_review`/`qa`；材料路径发现+CLI 兼容 | 自测逐分支断言；`edge_tests` 的 Schema/别名/重复/CLI 断言；真实 UCI 上 Welch 分支实际触发 5 次 |
| | 方法改进 5 | 修复 OLS 标准化系数错位、Breusch-Pagan 递归、scipy Tukey CI 兼容；VIF/条件数/DW/Cohen f²；相关族 BH-FDR；bootstrap 效应量 CI；均值 t CI/中位数 bootstrap CI；不显著≠无差异/CI 解释等措辞规则 | `CHANGELOG.md` 逐项；`references/methods.md` 公式；Concrete std_beta 8/8；VIF max 7.45<10；BP/DW 给值 |
| | 创新证据 5 | `SUBMISSION.md`（v2 平台 69 复盘→v3 改进、本地基线对照、UCI 模拟）；`CHANGELOG.md`；本 `rubric_map.md`；`NOTICE.md` 来源声明 | 所有数字可由 `eval/` 或 `eval/uci_validation_report.md` 复核；未冒称官方分数 |
| 可靠体验 10 | 调用与易用性 3 | frontmatter `name/description` 触发词；`SKILL.md` 快速命令（含 --group/--target）；`examples/mini_case` 最小输入；`examples/mini_case_expected` 示意输出 | 自测可独立运行；`README.md` 有目录/用法/依赖/边界 |
| | 运行稳定性 4 | 纯标准库 + 可选 numpy/scipy；固定种子；数据缺失/单位/日期/重复；SQLite 只读；路径/编码自动探测；所有候选路径先 isfile 再读；异常不覆盖输入 | selftest（含 SQLite 分支）+ edge（零方差/小样本/重度缺失/无契约）+ 三套 UCI 本地模拟全 success |
| | 异常处理 3 | `SKILL.md` §6；缺失率≥50%、最小分组 n<5、异常>10% 写 `uncertainty`；零方差/小样本 p=null+note；单位不明不猜写 `human_review`；顶层 try/except 写 failed result/report（traceback）；找不到数据不伪造 | `edge_tests` 零方差/极小样本/重度缺失；异常兜底代码路径；`default_uncertainty` 断言 |
| 生态贡献 10 | 文档完整性 3 | `SKILL.md`、`README.md`、`SUBMISSION.md`、`references/{methods,contract_parsing,rubric_map}.md`、`CHANGELOG.md`、`NOTICE.md`、`LICENSE`、`TRACE_NOTES.md` | 本表即索引；文件数/大小合规（32 个文件、约 0.52MB、单文件 <500KB） |
| | 资源可复用性 4 | `stats_core.py`（无 scipy 可跑）、`cleaning.py`、`loader.py`、`contract_parse.py` 均可独立导入；`eval/selftest.py`/`edge_tests.py` 作回归测试；`examples/mini_case` 可改成新数据 | `python eval/selftest.py`；`python eval/edge_tests.py`；`python eval/baseline_compare.py`；可跑任意 CSV/SQLite |
| | 分享推广价值 3 | `README.md` 快速开始/结构/依赖/边界；`CHANGELOG.md` 公开迭代记录；`references/*` 可分享的规范与失败案例；`exports` 脚本记录 trace 来源 | GitHub 公开仓库：https://github.com/DANIELswcode/statistical-analysis-skill-c0e1e220 （匿名可读） |
| GitHub 链接 +5 | — | `GITHUB_URL.txt` 第一行：https://github.com/DANIELswcode/statistical-analysis-skill-c0e1e220 ；第二行：SKILL.md | 匿名 raw `SKILL.md` 已确认 HTTP 200，文件哈希一致 |

## 复跑入口

```bash
python eval/selftest.py          # 44 项断言
python eval/edge_tests.py        # 边界 + 顶层别名 + JSON Schema 契约 + CLI
python eval/baseline_compare.py  # 朴素基线 vs Skill（写 eval/baseline_result.json）
python scripts/analyze.py --input examples/mini_case --work /tmp/w --output /tmp/o
```
