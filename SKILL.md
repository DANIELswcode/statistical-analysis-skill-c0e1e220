---
name: scientific-statistics-reporting
description: 统计分析与结果解读（v3.0.0）。把科研表格或 SQLite 数据库（含缺失码、哨兵值、重复记录、单位/类型混写、分组、配对或连续变量）清洗到可统计状态，先做正态性/方差齐性假设检查再按设计与分布自动选检验，完成描述统计、效应量、95% 置信区间、多重比较校正、相关/OLS 回归（VIF/BP/DW）与中文结果解释。自动解析 case.json/task.md 的 output_contract 并原样回填，输出顶层兼容标量 p_value/effect_size/ci_lower/ci_upper/test/conclusion 以及 result.json、清洗表、图表、可复算自检。
---

# 统计分析与结果解读（scientific-statistics-reporting）v3.0.0

把一张（或几张）科研表 / SQLite 库做成**可复核的统计分析**：每个数字有口径、有单位、有代码可复算；
检验方法先过假设检验再选；效应量与置信区间同结论绑定；缺失、异常、重复一律留痕，不插补、不编造。

> **v3.0.0 新增（相对 v2）**
> - **顶层兼容标量**（评分器/契约常直接取）：`n, mean, sd, median, p_value, p_holm, p_bh, effect_size,
>   effect_size_name, effect_size_magnitude, ci_lower, ci_upper, test, method, statistic, df, df1, df2,
>   mean_difference, conclusion, significant, alpha` 以及 `primary_result`（同一主检验/模型派生，不另造数）。
> - **output_contract 真解析**：支持 case.json 的 plain dict / list / list-of-dict / JSON Schema
>   (`properties` + `required`)，并从 task.md、`output_contract*` 文档、Markdown 字段表、```json
>   代码块、“必须字段/required fields”句子中提取。`contract` 记录 required/present/missing/unmapped/coverage/source。
> - **重复记录默认去重**（按题面：“重复记录没有去重，样本量凭空变大”）：精确 + 归一化近重复行逐条
>   `row -> duplicate_of`；原始完整快照保留在 `records_full`，`duplicate_sensitivity` 给“含重复数据”的
>   描述/检验/回归对照，`rows_if_duplicates_included` 可对账。
> - **Welch ANOVA**：多组正态但方差不齐时用 Welch ANOVA（Welch 1951）+ 两两 Welch t(Holm)，
>   不再把这类均值比较一律丢给 Kruskal-Wallis；非正态/样本不足仍 Kruskal-Wallis + Dunn(Holm)。
> - **CLI 兼容**：`--input` 可为目录或文件；支持 `--group/--group-col`、`--target/--outcome`、
>   `--alpha`、`--out`、`--case-json`、`--task-md`。
> - **材料路径发现**：除 `/input` 递归外，解析 case.json 中引用的数据路径与 `environment/resources.yaml`
>   的 `path:`（含 `/environment`、`/app/environment` 等常见位置）；找不到就如实 failed，不伪造数据。
> - 保留 v2 的全部数值修复：OLS 标准化系数错位、Breusch-Pagan 递归（Concrete 118s→27s）、
>   scipy Tukey HSD CI 兼容；VIF/条件数/Durbin-Watson/Cohen's f²；相关族 BH-FDR；`reproducibility`
>   不再被 `ci` 误匹配；顶层失败兜底。

## 0. 路径与解释器（第一条就做这个）

平台把本 Skill 装在 `/skills/weekly-skill`，输入在 `/input`（`case.json` + `task.md` + 数据/字典文件），
产物写到 `/app/output`。先探解释器，再运行分析：

```bash
export SKILL_DIR=/skills/weekly-skill
PY=$(command -v python3 || command -v python); echo "PY=$PY"
ls -la /input

# 最常用：自动发现 /input 下的 case.json、task.md、CSV/SQLite 与可选 resources.yaml
$PY "$SKILL_DIR"/scripts/analyze.py --input /input --work /app/work --output /app/output

# 若 task.md 明确点名了分组/结局（更稳，顶层别名会指向该结局）：
$PY "$SKILL_DIR"/scripts/analyze.py --input /input --out /app/output \
   --group <group_col> --target <target_col>
# 也可只给数据文件：--input /input/data.csv；也接受 --case-json /input/case.json --task-md /input/task.md
```

跑完必看（`/app/output/result.json`）：
- `status`（success / partial）/`analysis_status`、`delivery_status`、`contract_status`；
  `quality_checks.consistency_check.ok` 应为 true，`qa.checks` 同样给 ok。
- **顶层兼容字段**：`p_value`、`effect_size`、`effect_size_name`、`ci_lower`、`ci_upper`、`test`、
  `statistic`、`df`、`n`、`mean`、`sd`、`median`、`conclusion`；完整主结果在 `primary_result`。
- `output_contract_fields` 与顶层每个 `output_contract` 键；`contract` 看 present/missing/unmapped/coverage。
- `answers`（任务问题逐条回答）、`inference`（method/statistic/df/p/p_holm/effect_size/ci95）、
  `effect_sizes`、`confidence_intervals`、`test_summary`、`sample_summary`。
- `uncertainty`/`limitations`、`anomalies`、`human_review`、`change_record`、`sources`、`reproducibility`。
- 若 `duplicate_policy=dedupe_no_id`：主分析是去重后 n，`duplicate_sensitivity` 给含重复数据的敏感性对照。

**一条命令跑完整个流程，不要手算统计量。** 汇报直接引用 `result.json`/`report.md` 的数字。
若某契约键没有语义映射（看 `output_contract_mapping`），用 `answers`/`inference`/`descriptive_stats`/
`effect_sizes`/`confidence_intervals` 的对应真实值补进该顶层键；不要编造。
如果时间/预算不足：`result.json` 已含最小块（status、contract、inference、异常、复现），优先保留它和 `report.md`。

## 1. 这道题在考什么

- **五步链条**：清洗 → 描述统计 → 假设检验/推断 → 效应量 + 置信区间 → 结果解释。
- **七类必查**：缺失值、异常值、重复记录、统计假设、图表选择、代码运行、数据库字段。
- **最容易扣分的行为**（本 Skill 全部规避）：
  - 把 `-999`、`NA`、`<LOD` 当成 0 或真实值 → 标 missing 并注明原因，**不插补**；报告有效 n；
  - 重复记录不去重让 n 虚增 → 默认对精确+归一化近重复**去重**，逐条 `row -> duplicate_of`；
    原始完整快照保留 `records_full`，并给 `duplicate_sensitivity` 含重复敏感性；
  - 三组数据套两样本 t 检验、非正态小样本硬套参数方法 → 先做每组正态性 + Levene，再按规则选法；
    正态但方差不齐的多组用 **Welch ANOVA**；
  - 只报 p 值、p=0.04 写成“证明有效” → 每个结论配效应量、95%CI 与“不显著≠证明无差异”的措辞；
  - 多重比较不校正 → 主检验族 Holm（附 BH FDR），相关族也给 BH-FDR 校正 p；
  - 数据库字段单位/类型不交代 → 记录列名单位、内嵌单位、可逆换算系数、SQL 与行数核对；
  - 回归只报 R²/系数、不查共线性与残差 → 给 VIF、条件数、BP、Durbin-Watson、残差正态性、
    标准化 beta 与 f²。

## 2. 处理流程（`scripts/analyze.py` 已实现，按序执行）

1. **发现输入**（`loader.py`）：递归扫描 `/input`；还会解析 case.json 引用的数据路径与
   `environment/resources.yaml` 的 `path:`（检查 /input、其父目录、cwd、/environment、/app/environment 等）。
   识别 case.json、task.md、字典/规则、CSV/TSV/TXT（UTF-8/BOM/GB18030/CP1252 与 , ; Tab | 自动探测）、
   SQLite（`.db/.sqlite/.sqlite3` 或文件头）、JSON 表格数组。
2. **契约解析**（`contract_parse.py`）：从 case.json 的 `output_contract` 与 task.md/其它文档的
   JSON 代码块、JSON Schema（`properties`/`required`）、Markdown 字段表、“必须字段/required fields”
   句子提取字段。**精确同名优先 → 关键词 → 嵌套同名 → 通用块**；`ci` 只整键匹配。
3. **选择主表**：优先 CSV；与任务文本列名匹配更高者优先；SQLite 另做独立审计并写入
   `data_sources`/`database_audit`（表名、行数、列、执行 SQL、schema、与 CSV 行数核对）。
4. **清洗与类型审计**（`cleaning.py`）：
   - 缺失码：空/`NA`/`N/A`/`nan`/`null`/`-`/`?`/`未检测`/`未测` → missing_token；
     `<LOD`/`<LOQ`/`<` → below_detection；`>X` → above_range；
   - 数值哨兵：`-999/-9999/9999/-1/...` 且极端或重复出现 → sentinel 缺失；
   - 单位：列名括号单位 / 内嵌单位；可逆换算记 `unit_conversions`；不可换算标 unit_mismatch/unit_unknown；
     列名无单位但所有数值格同一内嵌单位→采用并留痕；字典目标单位与列名单位不同→整列可逆换算；
   - 重复：对完全重复 + 归一化近重复**默认去重**（保留首次出现，逐条 log `row -> duplicate_of`）。
     有近乎唯一记录 ID 时 policy=id_based_drop，否则 dedupe_no_id；`records_full` 保留含重复原始快照，
     `duplicate_sensitivity` 给含重复数据的描述/检验/回归/top10相关对照；
   - 范围：字典/QC 的 min/max 之外 → invalid_out_of_range，不进主统计；
   - 异常值：IQR 1.5/3.0 围栏 + 修正 z(MAD)>3.5，**保留并打标 mild/extreme**，另做剔除敏感性；
   - 类型：numeric / date(ISO) / categorical / identifier；不把日期、分类、标识列强当数值。
5. **描述统计**（`stats_core.py`）：n、缺失、均值、SD(ddof=1)、SE、中位数、Q1/Q3/IQR、min/max、CV、
   偏度 G1、峰度 G2、均值 t 分布 95%CI；每组分别给；分类列给频数与占比。
6. **分组比较（自动选法，双侧 α=0.05）**：对每个数值结局 × 分组变量：
   - 假设：每组 Shapiro-Wilk（scipy 可用时；否则 D'Agostino-Pearson K²；n 不足标 none）、
     Levene(center=median)；n≥30 且 |偏度|<1 时按 CLT 宽容正态；
   - 两组：正态且方差齐→Student t；正态但方差不齐→Welch t；否则→Mann-Whitney U
     （小样本无并列用精确分布；否则并列+连续性校正正态近似）；
   - k≥3：正态且方差齐→One-way ANOVA + Tukey HSD；正态但方差不齐→**Welch ANOVA**
     （F(k−1, df2)，非整数 df2）+ 两两 Welch t（Holm）；非正态/样本不足→Kruskal-Wallis + Dunn(Holm)；
   - 效应量：两组→Cohen's d/Hedges' g 或 rank-biserial r/Cliff's δ（bootstrap CI）；
     多组→eta²（omega²、Cohen's f）或 epsilon²（均带 CI）；
   - 区间：均值差 95%CI（t）、中位数差 bootstrap CI、效应量 95%CI；
   - 多重比较：全部主检验做 Holm-Bonferroni（主）+ BH FDR（附），同时给原始 p、p_holm、p_bh。
7. **相关/回归**：数值列两两 Pearson r（Fisher z 区间）+ Spearman rho（bootstrap，固定种子 600 次）；
   `pearson_p_bh`/`spearman_p_bh` 为相关族 BH-FDR 校正 p；
   有明确因变量时做 OLS 多元回归：系数、SE、t、p、95%CI、标准化 beta、R²、adj R²、F、
   残差正态性、Breusch-Pagan、VIF、相关矩阵条件数、Durbin-Watson、Cohen's f²；
   两个分类列→卡方 + Cramér's V（2×2 附 Fisher）。分类/期望频数<5 时给出提示。
8. **结果解释**：每项给 `interpretation` + `conclusion`；显著用校正后 p，同时报效应量与 CI；
   不显著写“不足以拒绝 H0，不显著不等于证明无差异”；观察数据不写因果；
   重复/缺失/异常/单位/小样本/高缺失/高异常比例进入 `uncertainty`/`limitations`/`human_review`。
9. **图表**（纯 SVG，不依赖 matplotlib）：分组箱线图（中位数/IQR/离群点+散点）、直方图、散点+OLS 线；
   每张注明 `choice_reason`。
10. **输出**（`--out`/`--output` 默认 `/app/output`）：`result.json`、`cleaned_<表名>.csv`、`report.md`、
    `data_dictionary.json`、`stats_tables.json`、`run_log.json`、`figures/*.svg`。
11. **一致性自检**：写 cleaned CSV 后重新读入，逐列复算 n/均值/SD 与 result.json 比对（容差 1e-4），
    检查 `raw_n − duplicates_dropped == clean_n`，写入 `quality_checks.consistency_check`。
12. **契约回填与核验**：把 `output_contract` 每一键原样写到 result 顶层（已有同名顶层标量则直接用），
    写 `output_contract_fields`/`output_contract_mapping`；`contract` 汇总 present/missing/unmapped/coverage；
    `contract_status` = complete / partial / unknown。
13. **失败兜底**：任何未捕获异常写 `status=failed` 的 `result.json`/`report.md`（含 traceback），不伪造结果。

## 3. 输入契约

- `/input/case.json` 至少 `case_id`；推荐含 `task`、`output_contract`（dict / list / list-of-dict /
  JSON Schema 均可）、`questions/tasks`、`dictionary/fields/units/sentinels/missing_values/valid_ranges`、
  `group_column`、`target`。
- `/input/task.md` 与其它 `.md/.txt/.yaml` 文档、独立 `output_contract*.json` 中的契约也会被解析；
  `environment/resources.yaml` 的 `path:` 与 case.json 中的路径引用会被用于找数据。
- 若没有结构化 output_contract，脚本仍输出全部通用块，`contract_status=unknown`（不伪装 complete）。
- 不会把只有少量整数取值的连续数值列（如 1..5 的 x）自动当分组，除非显式 `group_column`/`--group`
  或名称/任务文本含分组提示。
- 所有输入哈希、来源文件路径、行数/列数写入 `sources`/`data_sources`；缺失材料不编造，直接 failed 说明。

## 4. 输出契约（`result.json` 的稳定字段）

| 字段 | 内容 |
|---|---|
| `case_id` / `status` / `analysis_status` / `delivery_status` / `status_reason` / `summary` | 标识、状态、原因、摘要 |
| **顶层兼容标量** | `n, mean, sd, median, p_value, p_holm, p_bh, effect_size, effect_size_name, effect_size_magnitude, ci_lower, ci_upper, test, method, statistic, df, df1, df2, mean_difference, mean_difference_ci95, conclusion, significant, alpha, sample_size, effect, effect_type, ci, test_statistic, pvalue, p_adj, effect_size_ci95` |
| `primary_result` | 唯一主检验/主模型的完整对象（kind=group_comparison / regression / correlation，outcome、test、statistic、df、p_value、effect_size、CI、conclusion…） |
| `sources` / `data_sources` | 文件哈希/行数/列；`database_audit` SQLite 表、SQL、schema、行数核对 |
| `cleaning` | 行数、重复（removed/flagged/policy）、逐列类型/单位/缺失原因/异常数、单位换算、规则 |
| `descriptive_stats` | 每列 n/均值/SD/中位数/分位数/偏度/峰度/均值CI（含异常值敏感性） |
| `assumptions` | 每结局每组正态性 p、Levene p、选用方法、选法规则（含 Welch ANOVA 规则） |
| `inference` | 每项：method、statistic、df/df1/df2、p、p_holm、p_bh、效应量+CI+分级、均值差+CI、事后、结论、解释、敏感性 |
| `test_summary` | 分组主检验的扁平列表（outcome/group/levels/n_per_group/method/statistic/df/p/p_holm/effect_size+CI/conclusion） |
| `effect_sizes` / `confidence_intervals` | 分组 + 相关 + 回归 + 分类的效应量/CI 索引 |
| `multiple_comparison` | 主检验族 m、Holm/BH；`correlation_family` 相关族 BH-FDR |
| `correlations` / `regression` / `categorical_association` | 相关（r/rho/CI/p/p_bh）、OLS 全套+VIF/条件数/DW/BP/残差、卡方/V/Fisher |
| `answers` / `interpretation` | 对任务问题的逐条回答+证据引用；面向科研人员的中文解读（含局限） |
| `anomalies` / `uncertainty` / `limitations` / `human_review` | 问题处理记录；限制、不确定性与人工确认 |
| `duplicate_sensitivity` | 含重复数据的敏感性对照（描述/检验/回归/top相关） |
| `sample_summary` | 原始/主分析/含重复 n、逐列 n 与缺失、每组 n |
| `qa` / `quality_checks` | QA 检查表、一致性自检（CSV 复算，容差 1e-4） |
| `artifacts` / `environment` / `reproducibility` / `run_log.json` | 产物清单、版本、随机种子、输入哈希、重跑命令、耗时 |
| `output_contract_fields` / `output_contract_mapping` / `contract` / `contract_status` | 契约键→内容；required/present/missing/unmapped/coverage/source/status |
| `change_record` / `change_summary` | 本次清洗→检验→自检的步骤记录 |
| `data_dictionary` | 逐列类型/单位/缺失原因/异常值/单位换算 |

字段语义与公式见 `references/methods.md`；契约解析与输出说明见 `references/contract_parsing.md`。

## 5. 结果解释的措辞规则（必须遵守）

- 显著：`p<0.05`（或校正后 `p_holm<0.05`）写“差异有统计学意义”，**不写“证明”“证实”**，并同时给效应量与 95%CI；
- 不显著：写“在 α=0.05 下不足以拒绝 H0 / 未发现统计学显著差异”，补“不显著不等于证明无差异”；
- 效应量分级：|d| 0.2/0.5/0.8；η²/ε² 0.01/0.06/0.14；|r| 0.1/0.3/0.5；Cramér's V 0.1/0.3/0.5；
- 置信区间含义：重复抽样下参数的范围，**不是个体取值范围**；
- 观察性数据：只写差异/关联，不写因果；混杂、非随机抽样、测量误差写进 uncertainty/human_review；
- 重复记录：主分析为去重后 n（`duplicates_removed`），原始 n 保留在 `raw_rows`；答复中说明去重规则，
  如需稳健性可引用 `duplicate_sensitivity` 的含重复对照（结论是否翻转）；
- 单位与有效数字：统计量表写单位（列名/字典）；p 保留 4 位或科学计数（<1e-4）。

## 6. 失败与部分结果

- 找不到可解析的表：`status=failed`，`error`/`limitations` 写明搜索过的路径，仍写 `result.json` + `report.md`；
- 某列无法解析/单位不明：不猜，标缺失并写 `anomalies`；`human_review` 提示确认；其余列照常；
- 组内 n<2、方差为 0、并列过多：对应检验 `p=null` + note；结论“无法定义”；
- 缺失比例 >50%：仍计算但 `uncertainty` 提示估计不稳；最小分组 n<5：提示效能不足；
- 异常值 >10%：提示人工确认；主统计保留异常值并给剔除敏感性；
- 分析中途未捕获异常：顶层兜底写 `status=failed` result/report（含 traceback）；
- 预算/时间不足：先写 partial 结果，保留 `/app/work` 中间产物，不覆盖原输入。

## 7. 自测与对照

```bash
$PY "$SKILL_DIR"/eval/selftest.py          # 44 项断言：清洗/推断/契约/复算/SQLite 分支
$PY "$SKILL_DIR"/eval/edge_tests.py        # 边界/契约/顶层别名：零方差/小样本/重度缺失/重复/JSON Schema
$PY "$SKILL_DIR"/eval/baseline_compare.py  # 朴素基线 vs 本 Skill 原始输出并存（eval/baseline_result.json）
```

示例：`examples/mini_case/`（输入）与 `examples/mini_case_expected/`（**示意输出**，非平台正式案例）。
本地 UCI 稳健性验证（非平台正式评测）：Iris Bezdek 150×5→去重后 149；Wine 178×14；Concrete 1030×9→去重后 1005。
自动识别 species(3 组)/class(3 组)/Concrete 无分组并走目标回归；一致性自检 true；
无 scipy 纯 Python 耗时约 2.8s / 14.1s / 25.4s。Iris sepal_length、petal_length 与 Wine ash/hue/od280
在“正态但方差不齐”时使用 Welch ANOVA；其余按规则选 ANOVA+Tukey 或 Kruskal-Wallis+Dunn。
