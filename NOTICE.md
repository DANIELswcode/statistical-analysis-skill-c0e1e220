# NOTICE — 来源、署名与本次修改

本提交的 **v3.0.0** 基于公开的 MIT 许可作品：

- 仓库：`https://github.com/Sulv-yi/bohr-product-weekly-skills`
- 目录：`p2/stats-analysis-c0e1e220/`
- 作者/版权：Copyright (c) 2026 Yi Sulu (Sulv-yi)
- 许可：MIT License（见本提交根目录 `LICENSE`；原版权声明完整保留）

该公开仓库是本题（challenge-c0e1e220）同题的一个 v1 作品。本次以它为基线做了实质性修复与增强，
**不代表原作者的官方版本，也不将原作者的公开链接冒充为本次提交的作品链接**；
本提交已附 `GITHUB_URL.txt`，指向公开仓库
https://github.com/DANIELswcode/statistical-analysis-skill-c0e1e220 （匿名可访问）。

## v3.0.0 的修改（第二轮复盘；全部见 CHANGELOG.md）

- **顶层兼容标量 + primary_result**：p_value/effect_size/effect_size_name/ci_lower/ci_upper/test/
  statistic/df/n/mean/sd/median/conclusion 等由同一主检验/主模型派生；primary_result 给主结果对象。
- 新增 `scripts/contract_parse.py`：case.json plain dict/list/list-of-dict/JSON Schema + task.md/文档
  的 JSON 代码块、Markdown 字段表、句子提取；`contract` 核验 + `contract_status`；材料路径发现
  （case.json 引用、environment/resources.yaml）+ CLI 兼容参数（--group/--target/--alpha/--out/
  --case-json/--task-md；--input 可文件）。
- **重复记录改回题面口径**：默认去重（精确+归一化近重复，逐条 row->duplicate_of）；原始完整快照保留
  records_full；duplicate_sensitivity 改为“含重复数据”的对照（Iris 150→149、Concrete 1030→1005）。
- 新增 **Welch ANOVA**（k≥3 正态但方差不齐；两两 Welch t+Holm）；其余选法不变。
- 新增 analysis_status/delivery_status/status_reason/change_summary/qa/human_review；
  修正 loader 漏 import re；更新 edge_tests（含顶层别名/JSON Schema 契约断言）。
- 重生成 examples/mini_case_expected、eval/baseline_result.json；文档 SKILL/README/SUBMISSION/
  references/methods.md 升级 v3，新增 references/contract_parsing.md；VERSION=3.0.0。

## v2.0.0 的历史修改（保留）

- 修复 stats_core.py：OLS 标准化系数列错位；Breusch-Pagan 递归调用；scipy Tukey HSD CI 签名兼容。
- 新增回归诊断 VIF/条件数/Durbin-Watson/Cohen f²；相关/回归效应量与 CI 汇总；相关族 BH-FDR；
  缺失>50%/最小分组 n<5/异常>10% uncertainty；顶层异常兜底 failed result；防误判数值分组。
- 性能：BP 去递归、Spearman bootstrap 600 次；三套真实 UCI 模拟总耗时约 45s（无 scipy）。
- 注：v2 曾采用“无唯一 ID 的重复行保留主分析+去重敏感性”的口径；v3 已按题面
  “重复记录没有去重，样本量凭空变大”改回**默认去重**，但原始完整快照与含重复敏感性仍保留。

本次未使用其它受限数据或第三方答案；`examples/mini_case_expected` 是**示意输出**，由本 Skill 实际运行
`examples/mini_case` 生成，不是平台正式案例答案。真实 UCI 数据的本地模拟只用于稳健性自测，也没有写进
交付包作为预制答案。
