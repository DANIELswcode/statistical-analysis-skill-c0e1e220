# 统计方法与口径说明（references/methods.md）

本文件给出 `scripts/stats_core.py` 与 `scripts/analyze.py` 中每个统计量的定义、检验选择规则、
效应量口径与失败处理。所有公式与实现一一对应，便于人工复算。

## 1. 描述统计

| 统计量 | 口径 / 公式 |
|---|---|
| n | 有效（非缺失）观测数；缺失单独计数，不插补 |
| 均值 / SD | 算术平均；样本标准差 `ddof=1` |
| 中位数 / Q1 / Q3 / IQR | 线性插值分位数（R type 7，与 numpy 默认一致） |
| SE | `SD / sqrt(n)` |
| CV | `SD / mean`（均值为 0 时留空） |
| 偏度 | 偏差校正 `G1 = sqrt(n(n-1))/(n-2) · m3/s^3` |
| 峰度 | 偏差校正超额峰度 `G2`（正态为 0） |
| 均值 95%CI | `mean ± t_{0.975, n-1} · SE`（t 分布精确分位数） |
| 异常值 | IQR 围栏：mild = 1.5·IQR 外，extreme = 3.0·IQR 外；另用修正 z = 0.6745·|x−median|/MAD > 3.5 |

异常值**保留在主统计并打标**；`sensitivity_excl_outliers` 给出剔除全部打标行后的同一组统计量。
超出字典/QC 范围（`valid_ranges`）的值判为 `invalid_out_of_range`，不进主统计。

## 2. 假设检验与选法

正态性（每组）：
- scipy 可用且 `3 ≤ n ≤ 5000` → **Shapiro-Wilk**；否则 n≥20 → **D'Agostino-Pearson K²**（偏度+峰度联合检验，与 `scipy.stats.normaltest` 同口径）。
- H0：正态；`p ≥ 0.05` 视为不拒绝正态。n≥30 且 |偏度|<1 时按中心极限定理宽容（报告中注明）。

方差齐性：**Levene（center=median，即 Brown-Forsythe）**，H0：各组方差相等；`p ≥ 0.05` 视为不拒绝。

| 设计 | 条件 | 主检验 | 效应量 | 事后比较 |
|---|---|---|---|---|
| 两组独立 | 正态且方差齐 | Student t（df=n1+n2−2） | Cohen's d、Hedges' g | — |
| 两组独立 | 正态但方差不齐 | Welch t（Welch–Satterthwaite df） | Cohen's d、Hedges' g | — |
| 两组独立 | 非正态或样本不足 | Mann-Whitney U（小样本无并列用精确分布；否则带并列校正与连续性校正的正态近似） | 秩二列 r = Cliff's δ = 2U/(n1·n2)−1 | — |
| k≥3 组 | 正态且方差齐 | One-way ANOVA | eta²、omega²、Cohen's f | Tukey HSD（scipy ≥1.8 用 `confidence_interval()` 数组；无 scipy 时回退：两两 Welch t + Holm） |
| k≥3 组 | 正态但方差不齐 | **Welch ANOVA**（`w_i=n_i/s_i²`；`A=Σw_i(x̄_i−x̄_w)²/(k−1)`；`B=1+2(k−2)/(k²−1)·Σ(1−w_i/W)²/(n_i−1)`；`F=A/B ~ F(k−1,df2)`，`df2=(k²−1)/(3Σ(1−w_i/W)²/(n_i−1))`） | eta²（古典 ANOVA 口径）等 | 两两 Welch t + Holm |
| k≥3 组 | 非正态或样本不足 | Kruskal-Wallis（含并列校正） | epsilon² = H/(N−1) | Dunn 检验 + Holm |

所有检验均为双侧，α = 0.05。每个结局无论主检验选哪种，`alternative_tests` 中同时给出另一种方法的统计量与 p，便于复核。

### 2.1 p 值实现
- t 分布：`p_two = I_{df/(df+t²)}(df/2, 1/2)`（正则化不完全贝塔函数，连分式）；
- F 分布：`P(F>f) = I_{d2/(d2+d1·f)}(d2/2, d1/2)`；
- 卡方：`P(X>x) = Q(k/2, x/2)`（正则化上不完全伽马）；
- 正态：`0.5·erfc(z/√2)`；分位数用 Acklam 有理逼近（正态）与二分手动求解（t）。

已用已知值验证：`t_ppf(0.975, 8) = 2.306004`；`t` 双侧 p(t=1, df=8) = 0.346594；
`F(13.5; 1, 4)` 上尾 = 0.021312；卡方 `P(χ²₁ > 0.7937) = 0.37298`；Mann-Whitney 精确 p（3 vs 3 完全分离）= 0.100。

## 3. 效应量口径与分级

| 效应量 | 公式 | 分级 |
|---|---|---|
| Cohen's d | `(m1 − m2) / s_pooled`，`s_pooled² = ((n1−1)v1 + (n2−1)v2)/(n1+n2−2)` | <0.2 可忽略，0.2–0.5 小，0.5–0.8 中，≥0.8 大 |
| Hedges' g | `d · (1 − 3/(4N−9))` | 同上 |
| d 的 95%CI | `d ± 1.96·sqrt((n1+n2)/(n1n2) + d²/(2(n1+n2)))` | — |
| 秩二列 r / Cliff's δ | `2U1/(n1n2) − 1`（正值表示第一组更大） | <0.1 / 0.1–0.3 / 0.3–0.5 / ≥0.5 |
| eta² | `SS_between / SS_total` | 0.01 / 0.06 / 0.14 |
| omega² | `(SS_between − df1·MS_within)/(SS_total + MS_within)` | — |
| epsilon² | `H / (N − 1)` | 0.01 / 0.06 / 0.14 |
| Cramér's V | `sqrt(χ² / (n·min(r−1, c−1)))` | 0.1 / 0.3 / 0.5 |
| Pearson r | 线性相关；Fisher z 区间 `tanh(atanh(r) ± z_{0.975}/sqrt(n−3))` | 0.1 / 0.3 / 0.5 |
| Spearman rho | 秩相关；bootstrap 区间 | 同 r |

效应量的 bootstrap 置信区间：固定种子 `20240601`，percentile 法；eta²/epsilon² 1000 次，
Spearman rho 600 次（大批量相关时控制运行时间），两变量秩二列 r/中位数差 2000 次。
均值差 CI 用 t 分布精确分位数（不是正态近似）。相关/回归效应量也汇总进顶层
`effect_sizes` / `confidence_intervals`（不再只有分组检验）。

## 4. 多重比较

- 族（family）= 同一次分析的全部主检验（多个结局 × 分组）；
- 主校正：**Holm-Bonferroni**（控制 FWER，逐级放大并单调化）；附：**Benjamini-Hochberg**（FDR）；
- 每个检验同时输出原始 `p`、`p_holm`、`p_bh`、`significant_after_holm`；
- 事后比较在族内单独做 Holm（Dunn/Tukey 对）；
- 相关分析是单独的检验族：`correlations[*].pearson_p_bh` / `spearman_p_bh` 给出 BH-FDR 校正 p，
  原始 p 保留；`multiple_comparison.correlation_family` 说明族大小 m；
- 说明：若研究只预设一个主要结局，Holm 偏保守；探索性分析应看校正后 p，两者并列报告。

## 5. 相关与回归

- Pearson r 的 H0 为总体线性相关为 0：`t = r·sqrt((n−2)/(1−r²))`，df = n−2；
- OLS：`β = (XᵀX)⁻¹Xᵀy`（数值上用 `lstsq`/`pinv`），`σ² = RSS/(n−p−1)`，
  `SE = sqrt(diag((XᵀX)⁻¹)σ²)`，`t = β/SE`，CI 用 `t_{0.975, n−p−1}`；
  `R² = 1 − RSS/TSS`，`adj R² = 1 − (1−R²)(n−1)/(n−p−1)`，整体 `F = ((TSS−RSS)/p)/σ²`；
- 残差诊断：残差正态性检验（同上规则）+ Breusch-Pagan（残差平方对 X 回归，`LM = n·R²_aux ~ χ²_p`，
  v2 直接做一次辅助回归，不再递归调用 `ols_regression`）；Durbin-Watson = `Σ(e_i−e_{i−1})²/RSS`（横断面仅作提醒）；
- 共线性：`VIF_j = 1/(1−R²_j)`（第 j 个预测变量对其余预测变量回归）；相关矩阵条件数
  `condition_number_corr`；`max_vif`；VIF>10 或条件数>30 时应在解释中提醒；
- 标准化系数：`β_j · SD(x_j)/SD(y)`（v2 修复了 v1 的列索引错位；逐项 `coefficients[*].std_beta` 可核对）；
- 回归效应量：R²、adj R²、Cohen's f² = R²/(1−R²)（0.02 小 / 0.15 中 / 0.35 大），已写入 `effect_sizes`；
- 解读：系数是控制其它自变量后的线性关联，不代表因果；共线性与外推需谨慎。

## 6. 清洗规则细节（cleaning.py）

| 情形 | 处理 | 记录位置 |
|---|---|---|
| 空串/NA/N/A/nan/null/-/?/未检测/未测 等 | 标 `missing_token:<原值>` | `_missing`、`cleaning.columns[*].missing_reasons` |
| `<LOD`/`<LOQ`/`<数值` | 标 `below_detection:<原值>`（不当 0） | 同上 |
| `>数值` | `above_range`，数值记入 | 同上 |
| `-999/-9999/9999/-1` 等极端且重复的值 | 列级哨兵检测 → `sentinel:<原值>` | 同上 |
| 单元格内嵌单位与列单位一致 | 取数值 | — |
| 单元格内嵌单位可换算（如 mg/L→μg/L） | 乘系数，记 `unit_conversions`（可逆） | `cleaning.unit_conversions` |
| 内嵌单位不可换算/未知 | 该单元格标 `unit_mismatch` / `unit_unknown` 缺失 | `_missing`、`anomalies` |
| 列名无单位、全部单元格同一内嵌单位 | 采用该单位并留痕 | `cleaning.columns[*].unit`、`issues` |
| 精确重复 / 归一化近重复（存在近乎唯一的记录 ID 列） | 按 ID 去重，保留首次出现，逐条 `row -> duplicate_of` | `cleaning.duplicates_removed`（policy=id_based_drop） |
| 精确重复 / 归一化近重复（**无**唯一 ID，如 UCI Iris / Concrete 完整快照） | **v3 默认主分析去重**（按题面重复记录规则）：保留首次出现，逐条 `row -> duplicate_of`；原始完整数据仍在 `records_full`，`duplicate_sensitivity` 给含重复数据的描述/检验/回归对照 | `cleaning.duplicates_removed`（policy=dedupe_no_id；`total_flagged/total_dropped`） |
| 字典/QC 范围外 | 标 `invalid_out_of_range`，不进主统计 | `_missing`、`anomalies` |
| 统计异常值 | 保留 + 打标 mild/extreme + 敏感性统计 | `_flags`、`cleaning.outliers` |
| 日期多种写法 | 统一 `YYYY-MM-DD` | 清洗表 |

## 7. 失败与边界情形

| 情形 | 处理 |
|---|---|
| 无可用数据表 | `status=failed`，写 error，仍产出 report.md |
| 某列 100% 缺失/为空 | 类型 `empty`，不进检验，列入 uncertainty |
| 组内 n<2 | 该组不参与检验，报告注明 |
| 组内方差为 0 | 检验 `p=null`，`note` 说明“不可定义” |
| 缺失比例 >50% | 仍计算，但 uncertainty 标“估计不稳” |
| 最小分组 n<5 | uncertainty 提示检验效能不足、p 与 bootstrap 区间不稳定 |
| 异常值打标比例 >10% | uncertainty 提示人工确认测量/录入，主统计保留并给剔除敏感性 |
| SQLite 表与 CSV 列名/行数不一致 | `database_audit` 中记录 `shares_columns_with_primary` / `row_count_matches_primary_csv` |
| 类别过多（>12） | 不当分组变量，保留为文本列 |
| 只有少量整数取值的连续数值列 | 不自动当分组（避免把 x=1..5 误作处理组）；仅显式 `group_column` 或列名/任务文本含分组提示时用 |
| 编码不明 | 按 utf-8-sig→utf-8→gb18030→cp1252→latin-1 顺序尝试并记录所用编码 |
| 分析中途未捕获异常 | 顶层兜底写 `status=failed` 的 `result.json` + `report.md`（含 traceback），不伪造结果 |

## 8. v3 统一输出契约块与顶层兼容标量（结果可核验）

除 `output_contract` 逐键原样回填并置顶外，v3 固定提供：

| 块 | 内容 |
|---|---|
| `sources` / `data_sources` | 输入文件、行数、列数、SHA-256、SQLite 表/查询/schema |
| `change_record` | ingest → clean → duplicate_check → analysis → self_check → versions 的记录表 |
| `limitations` | 与 `uncertainty` 一致的限制/人工确认项 |
| `reproducibility` | 自检、环境版本、随机种子、产物清单、输入哈希、重跑命令 |
| `data_dictionary` | 逐列类型/单位/缺失原因/异常打标/单位换算 |
| `test_summary` | 每个分组检验的扁平摘要：method/statistic/df/p/p_holm/效应量+CI/结论 |
| `sample_summary` | 原始/主分析/去重敏感性 n、逐列 n 与缺失、每组 n |
| `duplicate_sensitivity` | 主分析去重后，把重复行纳入的敏感性对照：描述、检验 p、回归、top 相关 |
| `qa` / `human_review` | QA 检查表（一致性自检等）；缺失/单位不明/异常值/重复需人工确认项 |
| `contract` / `contract_status` | required/present/missing/unmapped/coverage/source/status |
| `primary_result` | 唯一主检验/主模型（kind=group_comparison/regression/correlation）：outcome/test/statistic/df/p_value/effect_size/CI/conclusion |

**顶层兼容标量**（从同一个 `primary_result` 派生，不另造数字）：
`n, mean, sd, median, p_value, p_holm, p_bh, effect_size, effect_size_name, effect_size_magnitude,
ci_lower, ci_upper, effect_size_ci95, test, method, statistic, df, df1, df2, mean_difference,
mean_difference_ci95, conclusion, significant, alpha, sample_size, n_used, n_analyzed, effect,
effect_type, effect_type, ci, confidence_interval, test_statistic, pvalue, p, p_adj, p_adjusted,
effect_size_ci95, r_squared, adj_r_squared`。
选择顺序：显式 `target`（case.json/--target）→ task.md 点名的 outcome → 有效主检验中 n 最大/靠前；
没有组间检验时若有显式 target 的 OLS 成功则回归为主（effect_size=R²，p_value=整体 F 的 p），
否则最强 Pearson 相关为主；都没有则 primary_result=null。

### 8.1 output_contract 解析与核验（v3）

- **来源**：case.json 的 `output_contract`（plain dict / list / list-of-dict / JSON Schema
  `properties`+`required`）；task.md 的 ```json 代码块、Markdown 字段表、“必须字段/required fields”
  句子；独立 `output_contract*` 文档/JSON；`environment/resources.yaml` 同路径读取。
- **归一化**：JSON Schema 的 `required`+`properties` → 字段清单（properties 可选项也列出）；
  list-of-dict 取 key/name/field/id + description；不做同义词臆造。
- **回填**：`output_contract_fields` 是每个契约键的真实值（标量/块）；顶层同名键存在则优先；
  `output_contract_mapping` 记录 mapped_to/rule/contract_desc；`contract` 给
  required_fields/present/missing/unmapped_fields/coverage/source/status（complete/partial/unknown）。
- **映射顺序**：精确同名 → 关键词语义 → 嵌套同名字段 → 带指针的通用块；`ci` 仅作为完整键名匹配
  （v1 的 `reproducibility` 被 `ci` 子串误配已修复）。
- **材料发现**：除 `/input` 递归外，解析 case.json 的字符串路径与 `environment/resources.yaml` 的
  `path:`；候选根包括 /input、其父目录、cwd、/environment、/app/environment、/app 等；只读取存在的文件。

`output_contract_mapping` 记录每个契约键→块；**先精确同名、再关键词**；`ci` 只整键匹配
（修复 v1 把 reproducibility 误判为 confidence interval 的子串错误）。支持 dict、list、
list-of-dict（key/name/field/id + description）三种契约形态；未匹配时做嵌套同名字段查找，
最后才给带指针的通用块。
