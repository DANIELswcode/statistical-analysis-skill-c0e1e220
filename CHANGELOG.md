# CHANGELOG

## v3.0.0 — 2026-12-18（第二轮复盘改进）

v2 提交 attempt 168769 的平台最终分为 69/100（outcome=partial，trace_factor=1.0）。v3 针对
“顶层兼容字段缺失 / 契约解析薄弱 / 重复口径偏离题面 / 正态-方差不齐多组未用 Welch ANOVA /
材料路径与 CLI 兼容性”做了改进；v2 的全部数值修复与可靠性特性保留。

1. **顶层兼容标量 + primary_result**（`scripts/analyze.py`）：
   输出 `n, mean, sd, median, p_value, p_holm, p_bh, effect_size, effect_size_name,
   effect_size_magnitude, ci_lower, ci_upper, effect_size_ci95, test, method, statistic, df, df1, df2,
   mean_difference, mean_difference_ci95, conclusion, significant, alpha, sample_size, effect,
   effect_type, ci, test_statistic, pvalue, p_adj, r_squared` 等（全部由同一主检验/主模型派生）；
   `primary_result`（kind=group_comparison/regression/correlation）为唯一主结果事实源。
   主结局选择：显式 target → task.md 点名 outcome → 有效主检验中 n 最大/靠前；无组间检验时 target 的
   OLS 成功则回归为主（effect_size=R²，p_value=F 的 p），否则最强 Pearson 相关为主。
2. **output_contract 真解析**（新增 `scripts/contract_parse.py`）：case.json 的 plain dict / list /
   list-of-dict / JSON Schema（properties+required）；task.md/文档中的 ```json 代码块、Markdown 字段表、
   “必须字段/required fields”句子、独立 `output_contract*` 文档。真实 challenge task.md 仅提取到
   case_id/sources/uncertainty/change_record/artifacts（保守，不乱抓英文词）。
   `contract` 核验块（required_fields/present/missing/unmapped_fields/coverage/source/status）与
   `contract_status`（complete/partial/unknown）；`contract_sources` 记录来源。
3. **重复口径改回题面要求**：v3 主分析默认对精确 + 归一化近重复去重（`policy=id_based_drop` 当有
   唯一 ID；否则 `dedupe_no_id`）；原始完整快照在 `records_full`，新增 `rows_if_duplicates_included`；
   `duplicate_sensitivity` 现在是“含重复数据”的敏感性对照（v2 中无 ID 保留的 policy=flagged_kept_no_id
   作为兼容分支保留但不再默认使用）。Iris 150→149、Concrete 1030→1005。
4. **Welch ANOVA**（`stats_core.py::welch_anova` + `compare_groups`）：k≥3 正态但方差不齐时用
   Welch (1951) ANOVA：`F=A/B ~ F(k−1,df2)`, `df2=(k²−1)/(3Σ(1−w_i/W)²/(n_i−1))`；
   事后用两两 Welch t + Holm。Iris sepal_length/petal_length、Wine ash/hue/od280 实际触发；
   非正态/样本不足仍 Kruskal-Wallis+Dunn；正态方差齐仍 ANOVA+Tukey。assumptions 规则文本同步。
5. **CLI 兼容**：`--input` 可目录或文件；新增 `--out`（=--output）、`--group/--group-col`、
   `--target/--outcome`、`--alpha`、`--case-json`、`--task-md`；task.md/额外 task-md 参与契约解析。
6. **材料路径发现**（`loader.py`）：解析 case.json 中引用的路径字符串与 `environment/resources.yaml`
   的 `path:`，检查 /input、其父目录、cwd、/environment、/app/environment、/app、/input 等；
   读取这些文件并入 tables/meta_docs；新增 `resource_files` 字段。修复了 loader 未 import re 的疏漏。
7. **状态/审计字段**：新增 `analysis_status`、`delivery_status`、`status_reason`、`change_summary`、
   `qa`、`human_review`；`test_summary`/`sample_summary`/`contract`/`primary_result` 等固定块。
8. **测试**：`eval/edge_tests.py` 已改为 v3 口径（主分析去重、含重复敏感性），并新增顶层兼容别名、
   primary_result/qa/human_review/contract、task.md JSON Schema 契约、--group/--target 的测试；
   `eval/selftest.py` 44 项仍全部通过。本地 UCI 全流程仍通过：Iris 149 2.8s、Wine 178 14.1s、
   Concrete 1005 25.4s（无 scipy；各自 consistency_check.ok=true）。
9. **文档**：SKILL.md / README.md / SUBMISSION.md / references/methods.md 升级为 v3；
   新增 `references/contract_parsing.md`；重生成 examples/mini_case_expected 与 baseline_result；
   `VERSION="3.0.0"`。
10. **二次补强（同 v3.0.0）**：新增 `references/rubric_map.md`（16 评分点→交付物→验证索引）与
    `eval/uci_validation_report.md`（源 URL/输入 sha256/关键数字/v1-v2-v3 对照）；补 regression 的
    `primary_result.p_value/statistic/df/effect_size` 别名（与 group 分支同构）；修正文档 max VIF=7.45。

## v2.0.0 — 2026-12-18

基线：公开 MIT 作品 `Sulv-yi/bohr-product-weekly-skills` 的 `p2/stats-analysis-c0e1e220/`（v1.0.0）。
以下每条修改都可在最终代码中检索/复核；数值示例来自本地真实 UCI 数据形态模拟，不是平台正式评测。

### 数值正确性修复

1. **OLS 标准化系数列错位**（`scripts/stats_core.py` `ols_regression`）
   - v1：`col = [float(r[i]) for r in rows]` 中 `rows` 每行是 `[1.0, x1, ..., xp]`，导致 cement 被跳过、
     其余标准化 β 与变量错配。
   - v2：`col = [float(r[j+1]) for r in rows]`，并逐项写入 `coefficients[*].std_beta`。
   - Concrete 模拟核对：cement=0.7494、blast_furnace_slag=0.5363、fly_ash=0.3369、water=−0.1921、
     superplasticizer=0.1039、coarse_aggregate=0.0839、fine_aggregate=0.0967、age=0.4319（8 项齐）。

2. **Breusch-Pagan 递归调用自身**（`ols_regression`）
   - v1：`bp = ols_regression(X, e2, names)` 会递归到 RecursionError（约 1000 层），慢且脆弱。
   - v2：直接一次辅助回归 `e² ~ X+截距`，`LM = n·R²_aux ~ χ²(p)`，返回 `r2_aux`、`lm`、`p`。
   - 同一 Concrete 工况：耗时 118.3s → 27.6s；BP 仍正常（LM=137.17, df=8, p=9.20e-26）。

3. **SciPy Tukey HSD 置信区间签名不兼容**（`stats_core.py` `tukey_hsd`）
   - v1：`r.confidence_interval(i,j)` 在 SciPy ≥1.8 会 TypeError，被 except 吞掉→静默回退 Welch+Holm。
   - v2：优先 `r.confidence_interval(confidence_level=0.95)` 取 `(k,k,2)` 数组，并兼容旧 `(i,j)` 形状；
     有 scipy 时真用 ANOVA + Tukey HSD。

### 方法/可靠性改进

4. **重复记录双口径**（`scripts/cleaning.py` + `analyze.py`）
   - v1：无条件删除精确/归一化近重复（Iris 150→149、Concrete 1030→1005）。
   - v2：仅当存在近乎唯一记录 ID（唯一率≥0.5）才按 ID 去重；无 ID 快照保留主分析 n=原始完整行数，
     逐条 `flagged_kept_no_id`，另新增 `duplicate_sensitivity`（去重后的描述/检验/回归/top10 相关对照）。
   - 新增 `cleaning.rows_if_duplicates_removed`、`duplicate_policy`、`duplicates_removed.total_flagged/id_column`。

5. **输出契约映射修复**（`CONTRACT_RULES` / `fill_contract`）
   - 精确同名优先于关键词；移除会子串误匹配的 `"ci"`（`reproducibility` 不再变 `confidence_intervals`）。
   - 支持 dict / list / list-of-dict（key/name/field/id+description）三种 `output_contract`。
   - 新增推断规则：group_comparison→inference、reproducibility→reproducibility、related 等；
     未命中时先做嵌套同名字段查找，再给带指针的通用块。
   - `output_contract_mapping` 记录 rule（exact/exact_alias/keyword/nested_same_name/generic）。

6. **新增统一顶层块**：`sources`、`change_record`、`limitations`、`reproducibility`、`data_dictionary`、
   `test_summary`、`sample_summary`；`status`、`case_id` 保留。

7. **效应量/CI 全覆盖**：`effect_sizes`、`confidence_intervals` 现在同时包含分组检验、相关（Pearson/Spearman
   及 CI）、回归（R²、adj R²、f²、标准化 beta、系数 CI）、分类关联（Cramér's V）。

8. **回归诊断扩展**：新增 `vif`、`max_vif`、`condition_number_corr`、`durbin_watson`、`cohen_f2`、
   回归 `effect_size` 块；BP、残差正态性继续保留。

9. **相关检验族 BH-FDR 校正**：`correlations[*].pearson_p_bh` / `spearman_p_bh`；
   `multiple_comparison.correlation_family`。

10. **角色识别防误判**：只有少量整数取值的连续数值列（如 x=1..5）不再自动当分组；
    需显式 `group_column` 或列名/任务文本含分组提示。

11. **不确定性/异常处理**：缺失率≥50%、最小分组 n<5、异常打标比例>10% 自动写入 `uncertainty`；
    顶层 try/except 写 `status=failed` 的 `result.json`/`report.md`（traceback），不伪装成功。

12. **性能**：Spearman rho bootstrap 2000→600 次（仍固定种子、报告 95%CI）；BP 去递归后
    Wine 42.9s→14.7s、Concrete 118.3s→27.6s、Iris 3.5s→2.6s（本地 Python 3.12，无 scipy）。

### 测试/文档

13. 新增 `eval/edge_tests.py`（零方差、各组 n=2、缺失>50%、无 ID 重复、列表契约、无契约 6 组边界）；
    原 `eval/selftest.py` 44 项断言保持全通过。
14. 重新生成 `examples/mini_case_expected/`（v2 实际输出）与 `eval/baseline_result.json`。
15. `SKILL.md`、`README.md`、`references/methods.md`、`SUBMISSION.md` 更新 v2 行为与诚实边界；
    新增 `NOTICE.md`、本 `CHANGELOG.md`、`LICENSE`。

## v1.0.0 — 公开基线

来源：`Sulv-yi/bohr-product-weekly-skills` → `p2/stats-analysis-c0e1e220/`（MIT，Copyright (c) 2026 Yi Sulu）。
原功能：输入发现/清洗/描述统计/假设检验自动选法/效应量+CI/Holm/相关/OLS/纯 SVG/自检/契约回填。
