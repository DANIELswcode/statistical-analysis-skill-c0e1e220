# 提交说明：统计分析与结果解读（challenge-c0e1e220）

作品：`scientific-statistics-reporting` **v3.0.0** —— 可被 Agent 一条命令调用、可复跑的统计分析 Skill。
上一版 v2.0.0 的平台实测：attempt **168769**，最终 **69/100**（outcome=partial，trace_factor=1.0，
Harbor 评语 “Solid — refine for a more complete and rigorous solution.”）。v3 针对第一轮暴露的
顶层字段/契约解析/重复口径等问题做了实质改进（详见下文与 `CHANGELOG.md`）。

## 一、好任务：解决什么真实问题

科研数据很少是干净的表。常见失败不是“算不出数字”，而是数字不可信：`-999`、`NA`、`<LOD` 被当 0
或真实值；重复记录不去重，n 凭空变大；三组数据套两样本 t；不检验正态性/方差齐性就套参数方法；
只报 p 值没有效应量/置信区间；`p=0.04` 写成“证明有效”；多重比较不校正；数据库字段单位/类型不交代；
代码与结果不可复算；回归不查共线性/异方差/标准化系数。

本题要求在 3 个固定科研案例上把“清洗 → 描述 → 假设检验 → 效应量/CI → 结果解释”做成真正能跑的
Agent Skill。它值得做，因为这是每个实证研究必经、也最容易被基础 Agent 和通用脚本走错的流程；
价值在于让每个数字**有口径、有不确定性、有证据链、可复核**。

## 二、好作品：方案与 Skill 怎么用

### 一条命令跑完全流程

```bash
export SKILL_DIR=/skills/weekly-skill
PY=$(command -v python3 || command -v python)
$PY "$SKILL_DIR"/scripts/analyze.py --input /input --work /app/work --output /app/output
# 任务点名分组/结局时（更稳；顶层别名/primary_result 会指向该目标）：
$PY "$SKILL_DIR"/scripts/analyze.py --input /input --out /app/output \
   --group <group_col> --target <target_col>
```

- **输入**：`/input/case.json`（至少 `case_id`；可选 `task`/`questions`/`output_contract`/字典规则/
  `group_column`/`target`）、`/input/task.md`、同目录或子目录的 CSV/TSV/TXT、SQLite、JSON 表、数据字典。
  数据路径也可由 case.json 的路径字符串或 `environment/resources.yaml` 的 `path:` 给出。
  `--input` 可为目录或单个数据文件；支持 `--case-json/--task-md/--group/--target/--alpha/--out`。
- **输出**：`/app/output/result.json`（主交付物；含 case_id、全部 output_contract 键、
  sources/uncertainty/limitations/human_review/change_record/reproducibility/artifacts/qa/contract 等），
  以及 `cleaned_<表名>.csv`、`report.md`、`data_dictionary.json`、`stats_tables.json`、`run_log.json`、
  `figures/*.svg`。不提交预制答案或正式测试结果；所有数字由脚本对实际输入实时计算。

### v3.0.0 相对 v2.0.0 的改进（本轮重点）

1. **顶层兼容标量**（上轮最大疑点）：v3 在 result.json 顶层输出 `n, mean, sd, median, p_value, p_holm,
   p_bh, effect_size, effect_size_name, effect_size_magnitude, ci_lower, ci_upper, effect_size_ci95,
   test, method, statistic, df, df1, df2, mean_difference, mean_difference_ci95, conclusion, significant,
   alpha, sample_size, effect, effect_type, ci, test_statistic, pvalue, p_adj, r_squared...`，
   并加 `primary_result`（kind=group_comparison/regression/correlation）作为唯一主检验/主模型事实源。
   这些字段都由同一个主检验/模型派生（不另造数）；选取顺序：显式 target → task.md 点名 outcome →
   有效主检验中 n 最大/靠前；无组间检验时 target 的 OLS 成功则回归为主，否则最强 Pearson 相关为主。
   此前若契约键名为 `p_value`/`effect_size`/`ci_lower` 等，只能映射到列表/块；现在可精确同名命中标量。
2. **output_contract 真解析与核验**（`scripts/contract_parse.py`）：除 case.json 的 plain dict/list/
   list-of-dict 外，支持 **JSON Schema（properties+required）**，并从 **task.md、`output_contract*` 文档、
   Markdown 字段表、```json 代码块、“必须字段/required fields”句子**提取字段。`contract` 记录
   required_fields/present/missing/unmapped_fields/coverage/source/status；`contract_status` =
   complete/partial/unknown。真实 challenge task.md 只提取到明确运行时字段（case_id/sources/uncertainty/
   change_record/artifacts），不会乱抓普通英文词。映射顺序：精确同名→关键词→嵌套同名→通用块；
   `ci` 仅整键匹配（v2 的 reproducibility 被 ci 子串误配已修复）。
3. **重复记录回到题面口径**：题面明示“重复记录没有去重，样本量凭空变大”。v3 主分析**默认对精确 +
   归一化近重复去重**（保留首次出现，逐条 `row -> duplicate_of`）；原始完整快照仍保留
   `records_full`/`raw_rows`，`rows_if_duplicates_included` 与 `duplicate_sensitivity` 给“含重复数据”的
   描述/检验/回归/相关敏感性对照，可看结论是否翻转。实测：Iris 150→149、Concrete 1030→1005。
4. **Welch ANOVA**：两组正态方差不齐→Welch t；k≥3 正态且方差齐→ANOVA+Tukey；**k≥3 正态但方差不齐
   → Welch ANOVA（Welch 1951 公式，F(k−1,df2) 非整数 df2）+ 两两 Welch t(Holm)**；非正态/样本不足→
   Kruskal-Wallis + Dunn(Holm)。全部主检验 Holm 校正 + BH FDR；相关检验族也给 BH-FDR p。
   （本地 Iris sepal_length/petal_length 与 Wine ash/hue/od280 实际触发 Welch ANOVA。）
5. **材料发现 + CLI 兼容**：除 /input 递归外解析 case.json 引用路径、`environment/resources.yaml` 的
   path:（检查 /input、父目录、cwd、/environment、/app/environment 等）；支持 `--group/--target/--alpha/
   --out/--case-json/--task-md`，`--input` 可为文件。显式 target 决定 primary_result/顶层别名。
6. 保留并继续使用 v2 的数值修复/证据：OLS 标准化系数错位修复（Concrete 8 个 std_beta 全部正确）、
   Breusch-Pagan 去递归（118.3s→25.4s）、scipy Tukey CI 兼容、VIF/条件数/Durbin-Watson/Cohen's f²、
   效应量/CI 覆盖相关+回归+分类、descriptive 均值 CI/异常敏感性、确定性种子、失败兜底 failed result、
   缺失>50%/最小分组 n<5/异常>10% uncertainty、qa/human_review、`sources`/`change_record`/
   `limitations`/`reproducibility`/`data_dictionary`/`test_summary`/`sample_summary`。

### 关键流程（scripts/analyze.py + contract_parse.py + stats_core.py + cleaning.py + loader.py）

1. **发现输入**：递归扫描 /input（编码/分隔符/SQLite 文件头/JSON 表自动识别）；解析 case.json 路径与
   resources.yaml；SQLite 只读，记录表、SQL、schema、行数并与 CSV 核对。
2. **解析契约**：`output_contract` 多来源归一化（见上）；写 `contract` 核验块。
3. **清洗（不插补、全留痕）**：缺失码/哨兵 `-999` 等/<LOD/内嵌单位；可逆单位换算；重复默认去重+含重复敏感性；
   字典范围外剔除主统计；异常值 IQR(1.5/3.0)+修正 z(MAD)>3.5 保留打标并给剔除敏感性；日期统一 ISO；
   列角色 numeric/date/categorical/identifier。
4. **假设检查与选法**：每组 Shapiro-Wilk（scipy；否则 D'Agostino-Pearson）、Levene(center=median)；
   按上述设计/分布规则；每个结局给出 alternative_tests 与 assumptions 轨迹。
5. **效应量/CI**：两组 Cohen's d/Hedges' g/秩二列 r；多组 eta²/omega²/Cohen's f/epsilon²；均值差 t CI、
   中位数差 bootstrap CI；效应量 bootstrap CI（固定种子）；CI 解释为参数精度而非个体范围。
6. **相关/OLS**：Pearson r（Fisher z CI）+ Spearman rho（bootstrap CI）；相关族 BH-FDR p；
   OLS（系数/SE/t/p/CI、标准化 beta、R²、adj R²、F、残差正态性、BP、VIF、条件数、DW、Cohen's f²）。
7. **解释/图表**：自动中文 conclusion/interpretation（显著≠证明、不显著≠无差异、观察≠因果）；
   纯 SVG 箱线图/直方图/散点+OLS 线，每张注明 choice_reason。
8. **自检与输出**：写 cleaned CSV 后重读复算 n/均值/SD（容差 1e-4）并核对行数恒等式；契约回填/别名；
   `result.json` + `report.md` + `data_dictionary.json` + `stats_tables.json` + `run_log.json` + figures；
   未捕获异常顶层写 status=failed result/report（含 traceback），不伪造成功。
9. **适用边界**：适用于分组比较/多组比较/相关/OLS/分类关联的单表或少表分析；不负责实验设计、
   样本量估算、因果推断、生存分析、混合效应/重复测量、MNAR/多重插补（在 uncertainty/limitations 说明）。

### 可复用性

`stats_core.py` 不依赖 scipy 也有 t/F/χ² p 值、检验、效应量、CI、Welch ANOVA、VIF/BP/DW；
`cleaning.py` 的缺失/哨兵/单位/重复规则可直接用于其它科研表格；`contract_parse.py` 可独立解析契约；
`references/methods.md`/`contract_parsing.md` 给公式/口径/映射；`eval/selftest.py`（44 断言）与
`eval/edge_tests.py`（含 top 别名/JSON Schema 契约等）可独立复跑；`examples/mini_case` 是最小调用示例
（示意输出明确标注为示例）。
评分点索引见 `references/rubric_map.md`；本地 UCI 验证的源 URL/输入哈希/关键数字见
`eval/uci_validation_report.md`（明确标注不是平台正式结果）。

## 三、好效果：对照与证据（本地可复现；平台正式分数以评测为准）

### 1) 平台已返回的实测（v2.0.0）
- 提交 attempt 168769，**69/100**，outcome=partial，harbor_errors=0，trace_factor=1.0；
  评语 “Received and graded in full. Solid — refine for a more complete and rigorous solution.”
  详细分项评分日志对提交者不可读；上述顶层字段/契约/重复/ Welch 等即为针对 69 分复盘后的 v3 改进。

### 2) 朴素基线 vs 本 Skill（同一份 examples/mini_case，62 行实验室记录）
原始输出并存于 `eval/baseline_result.json`（由 `eval/baseline_compare.py` 生成）：

| 指标 | 朴素基线 | 本 Skill v3.0.0 |
|---|---|---|
| 使用行数 | 62（含重复） | 60（按 sample_id 去重 2 条）；response 有效 n=56 |
| `-999` 是否进入均值 | 是（当真实值） | 否（sentinel 缺失） |
| `NA` / `<LOD` | 当 0 | missing_token / below_detection，不插补 |
| response 均值 / SD | −5.6987 / 129.4569（污染） | 10.9723 / 18.7059（主统计保留异常并另给敏感性） |
| 正态性 / 方差齐性 | 未做 | 每组正态性 p + Levene p=0.1063 |
| 检验方法 | 固定两两 t | Kruskal-Wallis + Dunn(Holm)（三组、非正态/方差不齐） |
| p / 校正 p | 无校正 | p=3.5946e-05 → Holm p=7.1893e-05（m=2） |
| 效应量 + 95%CI | 无 | epsilon²=0.3721（95%CI 0.1726–0.5949，大效应） |
| 清洗留痕 / 图表 / 可复算 | 无 | anomalies 逐条、5 张 SVG、一致性自检 true |

### 3) 真实 UCI 数据形态的本地模拟（**不是**平台正式评测结果）
用公开 UCI 完整快照做成 /input/case.json+CSV 模拟案例，以 v3.0.0 实际运行：

| 案例（真实快照） | v3 自动识别与主结果 | 自检 | 耗时(无 scipy) |
|---|---|---|---|
| Iris Bezdek 150×5 → 去重 149 | group=species(3 组)：sepal_length/petal_length 正态方差不齐→Welch ANOVA（p=1.41e-28, df2=91.25；p=1.60e-65）；sepal_width ANOVA，petal_width KW；Holm 后 4/4 显著；最强相关 r=0.963 | true | 2.8s |
| Wine 178×14 | group=class(3 类)：13 个成分（ash/hue/od280 用 Welch ANOVA；其余 ANOVA/KW），13 个 Holm 后显著；78 对相关带 BH-FDR；最强 total_phenols~flavanoids r=0.865 | true | 14.1s |
| Concrete 1030×9 → 去重 1005 | 无分组：36 对相关 + OLS 抗压强度目标：n=1005，R²=0.604，adj R²=0.601，F=189.75（p≈2.58e-194），max VIF=7.45（<10），BP p≈9.2e-26（提示异方差需稳健解释），DW≈1.28；8 个标准化 β 全部正确（cement=0.749, age=0.432…） | true | 25.4s |

重复口径敏感性：Iris/Concrete 原始完整快照仍保留在 result（raw_rows 150/1030）；
`duplicate_sensitivity` 给含重复数据的对照（Concrete 含重复 R²=0.615 vs 去重 R²=0.604，方向一致）。

### 4) 自测与边界（可独立复跑）
- `python eval/selftest.py` → 44 项断言全部通过（含仅 SQLite 输入分支）；
- `python eval/edge_tests.py` → 全部通过：零方差、各组 n=2、缺失>50%、无 ID 重复默认去重+含重复敏感性、
  列表型契约、task.md JSON Schema 契约（顶层标量 p_value/effect_size/ci_lower/ci_upper 等）、无契约；
- `eval/baseline_result.json` 与 selftest/baseline 可重复生成相同数字（固定种子）。

### 诚实声明
以上“好效果”本地对照均可复核，**不是平台/裁判给出的正式分数**；v3 的平台分数以提交后返回为准。
GitHub 公开仓库：https://github.com/DANIELswcode/statistical-analysis-skill-c0e1e220
（`GITHUB_URL.txt` 第一行即该链接，第二行 `SKILL.md`；匿名可访问）。
未提交任何账号凭证或 API Key。真实 UCI 数据仅用于本地稳健性模拟，未作为预制答案写入 Skill。
