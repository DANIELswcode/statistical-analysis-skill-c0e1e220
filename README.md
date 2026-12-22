# 统计分析与结果解读 Skill（challenge-c0e1e220）v3.0.0

**GitHub 公开仓库**：https://github.com/DANIELswcode/statistical-analysis-skill-c0e1e220
（`GITHUB_URL.txt` 已填；匿名可读）

一个可被 Agent 调用、可复算的科研统计分析 Skill：把带缺失码、哨兵值、重复记录、单位/类型混写的
表格或 SQLite 数据库清洗到可统计状态；先做正态性与方差齐性检查再按分布与设计自动选检验方法；
交付描述统计、效应量、95% 置信区间、多重比较校正、相关/OLS 回归与中文结果解释；
保留原始哈希、清洗记录、规则、代码、版本、随机种子与一致性自检，并把 output_contract 原样回填。

v3.0.0 在 v2 的基础上（v2 又基于公开 MIT 的 v1 基线修改，详见 `CHANGELOG.md` / `NOTICE.md`）新增：
**顶层兼容标量 + primary_result**、**output_contract 文档/Schema 解析与契约核验**、
**默认去重 + 含重复敏感性**、**Welch ANOVA**、**CLI 兼容参数与 resources.yaml 路径发现**。

## 目录结构

```
SKILL.md                          Skill 入口（frontmatter + 工作流 + 硬性规则 + v3 改进）
scripts/analyze.py                主入口：发现→解析契约→清洗→描述→假设→选法→效应量/CI→解释→图→自检→别名/契约
scripts/contract_parse.py         output_contract 归一化/从 task.md、文档、Schema、Markdown 表提取字段
scripts/stats_core.py             纯 Python 统计内核：t/F/χ²/正态分布、检验、效应量、bootstrap、OLS+VIF/BP/DW、
                                  Welch ANOVA、Tukey、相关
scripts/cleaning.py               清洗：缺失码/哨兵/单位/日期/范围/异常值/重复（默认去重）
scripts/loader.py                 输入发现与读取：CSV/TSV/SQLite/JSON 表、字典、resources.yaml 路径
references/methods.md             公式、选法规则（含 Welch ANOVA）、去重口径、输出契约块
references/contract_parsing.md    契约形态、解析/映射顺序、contract 核验
references/rubric_map.md          16 个评分点 → 交付物/字段/验证的索引
examples/mini_case/               最小输入示例（sample.csv + case.json）
examples/mini_case_expected/      示意输出（由 analyze.py 实际生成，非平台正式案例结果）
eval/selftest.py                  44 项断言：清洗/推断/契约/复算/SQLite 分支
eval/edge_tests.py                边界/契约/顶层别名：零方差/小样本/重度缺失/重复/列表契约/JSON Schema/无契约
eval/baseline_compare.py          朴素基线 vs 本 Skill 的原始输出对照
eval/baseline_result.json         对照结果
eval/uci_validation_report.md     UCI 本地模拟的来源/哈希/关键数字/前后版本对照
eval/export_dsh_trace.py          本次真实 DSH 会话日志 → normalized ARM steps 的导出脚本
TRACE_NOTES.md                    trace 来源、脱敏、统计与诚实声明
CHANGELOG.md                      版本与修正记录
NOTICE.md                         基线来源、MIT 署名与修改声明
LICENSE                           MIT 许可证（保留原版权声明）
```

## 快速使用

```bash
PY=$(command -v python3 || command -v python)
$PY scripts/analyze.py --input examples/mini_case --work /tmp/work --output /tmp/out
$PY eval/selftest.py
$PY eval/edge_tests.py
$PY eval/baseline_compare.py
```

在评测/平台上的用法（Skill 在 `/skills/weekly-skill`，输入 `/input`，输出 `/app/output`）：

```bash
PY=$(command -v python3 || command -v python)
$PY "$SKILL_DIR"/scripts/analyze.py --input /input --work /app/work --output /app/output
# 任务点名了分组/结局变量时（顶层别名与 primary_result 指向该目标，更稳）：
$PY "$SKILL_DIR"/scripts/analyze.py --input /input --out /app/output \
   --group <group_col> --target <target_col>
```

CLI：`--input` 可为目录或数据文件（也可 `--case-json`/`--task-md`）；`--group/--group-col`、
`--target/--outcome`、`--alpha`、`--out`（=`--output`）。只需一条命令，随后读取
`/app/output/result.json` 与 `report.md` 汇报。若某契约键未映射（`contract.unmapped_fields`），
按 `output_contract_mapping` 从 `test_summary` / `effect_sizes` / `confidence_intervals` / `answers`
补写真实值，不编造。

## 依赖与版本

- Python ≥ 3.8；**仅标准库即可运行**全部检验/效应量/CI/SVG；`numpy` 可选（OLS 需要 numpy）。
- `scipy` 可选：存在时优先 `shapiro`、`levene`、`tukey_hsd`（v2 修复 SciPy ≥1.8
  `confidence_interval()` 数组签名兼容）；缺失时自动回退 D'Agostino-Pearson、Brown-Forsythe、
  两两 Welch t + Holm，并在输出如实标注方法名。
- 图表纯 SVG，不依赖 matplotlib；SQLite 用标准库 `sqlite3`（只读）。
- 随机种子固定 `20240601`；bootstrap：eta²/epsilon² 1000 次，Spearman 600 次，秩二列 r/中位数差 2000 次。
- v3 本地验证环境：Python 3.12.14，numpy 2.3.5，无 scipy、无 matplotlib。

## 输入约定

`/input/case.json` 至少 `case_id`；推荐 `task`、`questions`、`output_contract`、`group_column`、`target`、
`dictionary/fields/units/sentinels/valid_ranges`。`output_contract` 支持 dict（键→说明）、list、list-of-dict、
JSON Schema（`properties`+`required`）；`task.md` / 其它文档的 JSON 代码块、Markdown 字段表、
"必须字段/required fields" 句子也会被解析。数据与字典可在 `/input` 或其子目录；也可由 case.json 引用的
路径或 `environment/resources.yaml` 的 `path:` 给出（会检查 /input、父目录、cwd、/environment、
/app/environment 等）。`--input` 也可直接给数据文件。

## 主要输出（`/app/output`）

- `result.json`：`case_id`、`status`/`analysis_status`/`delivery_status`/`status_reason`、`summary`、
  `data_sources`/`sources`、`cleaning`、`descriptive_stats`、`assumptions`、`inference`、`test_summary`、
  `multiple_comparison`、`effect_sizes`、`confidence_intervals`、`correlations`、`regression`、
  `categorical_association`、`answers`、`interpretation`、`figures`、`anomalies`、`uncertainty`、
  `limitations`、`human_review`、`duplicate_sensitivity`、`sample_summary`、`qa`、`quality_checks`、
  `environment`、`artifacts`、`reproducibility`、`data_dictionary`、`change_record`、`change_summary`、
  `primary_result`、顶层兼容标量、`contract`/`contract_status`、`output_contract_fields`/`mapping`。
  - 顶层兼容标量：`n, mean, sd, median, p_value, p_holm, p_bh, effect_size, effect_size_name,
    effect_size_magnitude, ci_lower, ci_upper, effect_size_ci95, test, method, statistic, df, df1, df2,
    mean_difference, mean_difference_ci95, conclusion, significant, alpha, sample_size, effect_type,
    ci, test_statistic, pvalue, p_adj, r_squared...`。
  - `primary_result`：kind=group_comparison / regression / correlation；与顶层标量来自同一主检验/模型。
- `cleaned_<表名>.csv`、`report.md`、`data_dictionary.json`、`stats_tables.json`、`run_log.json`、`figures/*.svg`。
- 契约映射：**精确同名 → 关键词 → 嵌套同名字段 → 通用块**；`ci` 仅整键匹配；`contract` 记录
  required/present/missing/unmapped/coverage/source/status。

## 重复记录口径（v3）

- 题面明示“重复记录没有去重，样本量凭空变大”：**主分析默认对完全重复 + 归一化近重复去重**，
  保留首次出现并逐条记录 `row -> duplicate_of`（`duplicates_removed.policy = id_based_drop | dedupe_no_id`）。
- 原始完整快照仍保留 `cleaning.raw_rows` / `records_full`；`rows_if_duplicates_included` 与
  `duplicate_sensitivity` 给出“把重复行纳入”的描述/检验/回归/相关敏感性对照（结论是否翻转可核对）。
- 缺失一律不插补；异常值保留并打标（IQR 1.5/3.0 + 修正 z(MAD)>3.5），另做剔除敏感性；
  超字典范围才剔出主统计并留痕。

## 本地验证（非平台正式评测）

- `eval/selftest.py`：44 项断言全部通过（无 scipy 的纯标准库路径）。
- `eval/edge_tests.py`：零方差、各组 n=2、缺失>50%、无 ID 重复去重+含重复敏感性、列表契约、
  task.md JSON Schema 契约、无契约 —— 全部通过（含顶层标量/primary_result/contract 断言）。
- `eval/baseline_compare.py`：同一 mini_case 上，朴素基线把 `-999` 当真实值、`NA/<LOD` 当 0、不去重、
  无假设检验/效应量/CI/多重校正；本 Skill 标缺失、按 sample_id 去重 2 行、n=60（response 有效 n=56）、
  自动选 Kruskal-Wallis + Dunn(Holm)、epsilon²=0.372（95%CI 0.173–0.595）、一致性自检 true。
- 真实 UCI 数据形态（本地模拟 case.json，不是平台正式案例）：
  - Iris Bezdek 150×5 → 去重后 149：`species`(3 组) 4 个形态变量；sepal_length、petal_length 正态但方差不齐
    用 **Welch ANOVA**（sepal_length p=1.41e-28, df2=91.25；petal_length p=1.60e-65），其余 ANOVA/KW；
    最强相关 petal_length~petal_width r=0.963。
  - Wine 178×14：`class`(3 类) 13 个化学成分；ash/hue/od280 用 Welch ANOVA，其余 ANOVA 或 KW；
    13 个 Holm 后显著；78 对相关带 BH-FDR。
  - Concrete 1030×9 → 去重后 1005：无分组；36 对相关 + OLS 抗压强度目标：R²=0.604、adj R²=0.601、
    F=189.75（p≈2.58e-194）、max VIF=7.45、BP p≈9.2e-26（提示异方差）、DW≈1.28；全部 8 个 std_beta 正确。
  - 耗时（无 scipy 纯 Python）约 2.8s / 14.1s / 25.4s；自检一致性 true。
- 详细版本差异见 `CHANGELOG.md`；方法与契约见 `references/methods.md`、`references/contract_parsing.md`。
- 本地 UCI 验证的可复核细节（源 URL/输入 sha256/关键数字/前后版本对照）见 `eval/uci_validation_report.md`；
  评分点索引见 `references/rubric_map.md`。

## 适用边界

- 适用：横断面/分组比较、多组比较、相关、OLS 回归、分类变量关联；单表或少表；有效 n 足够。
- 不适用：实验设计/样本量估算、因果推断（IV/DiD/倾向评分）、生存分析、混合效应/重复测量模型、
  缺失机制建模（MNAR）与多重插补。这些会在 `uncertainty`/`limitations` 说明。
- 所有结论只写统计差异或关联，不写因果；不显著不等于证明无差异；95%CI 不是个体取值范围。

## 来源与许可

v2 基于 Sulv-yi 的公开 MIT 作品 `bohr-product-weekly-skills/p2/stats-analysis-c0e1e220`（v1）修改；
v3 在此基础上又做了上述独立改进。原版权与许可保留在 `LICENSE`，修改记录见 `NOTICE.md`/`CHANGELOG.md`。
本提交没有使用第三方受限数据作为评测答案；示例输出由本 Skill 在本地真实运行生成。
