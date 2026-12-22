# 统计分析与结果解读报告

**case_id**: `mini-case-stats-001` ｜ **状态**: success ｜ **生成时间**: 2026-12-18 20:14:49

## 1. 摘要
共清洗 62 行原始记录，主分析使用 60 行、5 列。含缺失的列 2 个（均标记不填补）；检测到唯一记录 ID，按 ID 去重删除 2 行。按 group 分组比较了 2 个数值指标：原始 p<0.05 的 1 个，Holm 校正后仍显著 1 个。以 response 为因变量的 OLS 回归 R²=0.005（adj R²=-0.014，n=55）。

## 2. 数据来源与清洗
- 原始行数 **62** → 主分析 **60**（重复标记 2 条：精确 2，近重复 0；实际删除 2 条；口径=id_based_drop；含重复 n=62）
- 重复记录判定：检测到近乎唯一的记录 ID，按 ID/重复行去重并逐条记录 row -> kept row
- 处理规则：
  - 编码/分隔符自动探测（utf-8-sig/utf-8/gb18030/cp1252，逗号/制表符/分号/竖线）
  - 缺失码统一标记：NA/N/A/空/未检测/未测 等 → missing_token；<LOD → below_detection；不填补
  - 数值哨兵检测：-999/-9999/9999 等极端且重复的值 → missing:sentinel
  - 重复行：精确重复 + 归一化近重复（大小写/空白）删除并记录 行号 → 保留行号
  - 单位：列名括号单位提取；内嵌单位拆分；可逆换算写入 unit_conversions
  - 异常值：IQR 1.5/3.0 倍围栏 + 修正 z(MAD)>3.5，保留并打标；另做剔除后的敏感性检验
  - 范围规则：字典/QC 给出的 min/max 之外 → invalid_out_of_range，不进主统计
  - 类型：数值/日期/分类/标识符自动识别；日期统一 ISO 格式

| 字段 | 类型 | 单位 | n | 缺失 | 缺失率 | 缺失原因 | 异常值 |
|---|---|---|---:|---:|---:|---|---:|
| sample_id | categorical | - | 62 | 0 | 0.0% | {} | 0 |
| group | categorical | - | 62 | 0 | 0.0% | {} | 0 |
| conc | numeric | mg/L | 62 | 1 | 1.0% | {'unit_mismatch': 1} | 1 |
| response | numeric | - | 60 | 6 | 4.0% | {'missing_token': 1, 'sentinel': 1, 'below_detection': 1, 'unit_unknown': 1} | 2 |
| collection_date | date | - | 62 | 0 | 0.0% | {} | 0 |

## 3. 描述统计（口径：有效 n，缺失不计入；SD 为样本标准差 ddof=1）

| 变量 | 单位 | n | 均值 | SD | 中位数 | Q1 | Q3 | IQR | 最小值 | 最大值 | 偏度 | 峰度 | 均值95%CI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| conc | mg/L | 59 | 4.9819 | 0.7542 | 5.0210 | 4.5020 | 5.4790 | 0.9770 | 2.9850 | 6.3740 | -0.439 | -0.253 | [4.7854, 5.1784] |
| response | - | 56 | 10.9723 | 18.7059 | 11.2150 | 9.4400 | 13.5250 | 4.0850 | -98.0000 | 95.0000 | -1.963 | 27.323 | [5.9629, 15.9818] |

### 分类变量频数
- **group**（n=60）：control=20, low_dose=20, high_dose=20

## 4. 统计假设与检验选择
- 规则：normality: 每组 Shapiro-Wilk（或 D'Agostino-Pearson）p>=0.05 视为不拒绝正态；n>=30 且 |偏度|<1 时按中心极限定理宽容；variance: Levene(center=median/Brown-Forsythe) p>=0.05 视为方差齐；two_group: 正态且方差齐→Student t；正态但方差不齐→Welch t；否则 Mann-Whitney U；multi_group: 正态且方差齐→One-way ANOVA + Tukey HSD；正态但方差不齐→Welch ANOVA + 两两 Welch t(Holm)；非正态/样本不足→Kruskal-Wallis + Dunn(Holm)

| 结局变量 | 正态性（各组 p） | Levene p | 选用方法 | 统计量 | df | p | p_Holm | 效应量（95%CI） | 结论 |
|---|---|---|---|---|---:|---:|---:|---|---|
| conc | control:NA, high_dose:0.6474, low_dose:0.5432 | 0.4684 | Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm) | 2.211 | 2 | 0.3310 | 0.3310 | epsilon_squared（[0.0032, 0.2387]） | 在 α=0.05 下不足以拒绝 H0：未发现 conc 在 3 组间有统计学显著差异（Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)，p=0.3310；epsilon_squared=0.0381）。不显著不等于证明无差异。 Holm 校正后 p=0.3310（族大小 m=2）。 |
| response | control:NA, high_dose:0.1692, low_dose:0.0878 | 0.1063 | Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm) | 20.467 | 2 | 3.59e-05 | 7.19e-05 | epsilon_squared（[0.1726, 0.5949]） | 在 α=0.05 下拒绝 H0：response 在 3 组间差异有统计学意义（Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)，统计量=20.467，p=3.59e-05；epsilon_squared=0.3721）。 Holm 校正后 p=7.19e-05（族大小 m=2）。 |

### conc × group
- 各组描述：
  - control：n=19，均值 5.0877（SD 0.6705），中位数 5.1990（IQR 4.6865–5.4040）
  - high_dose：n=20，均值 5.1051（SD 0.7240），中位数 5.1840（IQR 4.6620–5.5793）
  - low_dose：n=20，均值 4.7583（SD 0.8405），中位数 4.8465（IQR 4.2565–5.3332）
- 解读：control：n=19，均值 5.0877（SD 0.6705），中位数 5.1990（IQR 4.6865–5.4040）。high_dose：n=20，均值 5.1051（SD 0.7240），中位数 5.1840（IQR 4.6620–5.5793）。low_dose：n=20，均值 4.7583（SD 0.8405），中位数 4.8465（IQR 4.2565–5.3332）。主检验 Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)：统计量=2.211，p=0.3310；效应量 epsilon_squared=0.0381（95%CI [0.0032, 0.2387]，属小(0.01-0.06)）。事后两两比较（Dunn test（Holm 校正），前 3 对）：high_dose vs low_dose: p_holm=0.4852；control vs low_dose: p_holm=0.5186；control vs high_dose: p_holm=0.8001。
- 结论：在 α=0.05 下不足以拒绝 H0：未发现 conc 在 3 组间有统计学显著差异（Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)，p=0.3310；epsilon_squared=0.0381）。不显著不等于证明无差异。 Holm 校正后 p=0.3310（族大小 m=2）。
- 事后比较（Dunn test（Holm 校正））：
  - control vs high_dose：p_raw=0.8001，p_holm=0.8001
  - control vs low_dose：p_raw=0.2593，p_holm=0.5186
  - high_dose vs low_dose：p_raw=0.1617，p_holm=0.4852
- 剔除异常值后的敏感性检验：{"n": [19, 20, 19], "anova_f": 0.75173764, "anova_p": 0.47632904, "kruskal_H": 1.4893385, "kruskal_p": 0.47489136}

### response × group
- 各组描述：
  - control：n=16，均值 8.0344（SD 35.4494），中位数 9.2850（IQR 8.7075–10.5975）
  - high_dose：n=20，均值 13.3005（SD 1.9675），中位数 13.6100（IQR 11.8125–14.8600）
  - low_dose：n=20，均值 10.9945（SD 1.9878），中位数 11.3500（IQR 9.3900–12.3325）
- 解读：control：n=16，均值 8.0344（SD 35.4494），中位数 9.2850（IQR 8.7075–10.5975）。high_dose：n=20，均值 13.3005（SD 1.9675），中位数 13.6100（IQR 11.8125–14.8600）。low_dose：n=20，均值 10.9945（SD 1.9878），中位数 11.3500（IQR 9.3900–12.3325）。主检验 Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)：统计量=20.467，p=3.59e-05；效应量 epsilon_squared=0.3721（95%CI [0.1726, 0.5949]，属大(>=0.14)）。事后两两比较（Dunn test（Holm 校正），前 3 对）：control vs high_dose: p_holm=2.59e-05；high_dose vs low_dose: p_holm=0.0096；control vs low_dose: p_holm=0.0736。
- 结论：在 α=0.05 下拒绝 H0：response 在 3 组间差异有统计学意义（Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)，统计量=20.467，p=3.59e-05；epsilon_squared=0.3721）。 Holm 校正后 p=7.19e-05（族大小 m=2）。
- 事后比较（Dunn test（Holm 校正））：
  - control vs high_dose：p_raw=8.63e-06，p_holm=2.59e-05
  - control vs low_dose：p_raw=0.0736，p_holm=0.0736
  - high_dose vs low_dose：p_raw=0.0048，p_holm=0.0096
- 剔除异常值后的敏感性检验：{"n": [14, 20, 20], "anova_f": 20.2002, "anova_p": 3.4583025e-07, "kruskal_H": 23.368571, "kruskal_p": 8.42518e-06}

## 5. 多重比较校正
- 族：全部分组主检验，m=2；Holm-Bonferroni（主）+ Benjamini-Hochberg FDR（附）。探索性多重比较的校正；若研究只预设单一主要结局，校正会偏保守，应同时报告原始 p 与校正 p

## 6. 相关分析（Pearson + Spearman）
| 变量对 | n | Pearson r | 95%CI | p | Spearman rho | p | 强度 |
|---|---:|---:|---|---:|---:|---:|---|
| conc × response | 55 | 0.0692 | [-0.1998, 0.3284] | 0.6158 | 0.0601 | 0.6629 | 可忽略(<0.1) |

## 7. 多元线性回归（OLS）
以 response 为因变量的 OLS 回归（n=55，R²=0.0048，adj R²=-0.0140，F=0.255，p=0.6158）。没有单个预测变量在 α=0.05 下显著。残差正态性检验（D'Agostino-Pearson K²）p=4.32e-13；Breusch-Pagan 异方差检验 p=0.5954。回归系数只反映在控制其它自变量后的线性关联，不能解释为因果；共线性、外推与测量误差都会影响解读。

| 项 | 系数 | SE | t | p | 95%CI |
|---|---:|---:|---:|---:|---|
| intercept | 2.5912 | 16.8099 | 0.154 | 0.8781 | [-31.1251, 36.3075] |
| conc | 1.6937 | 3.3555 | 0.505 | 0.6158 | [-5.0365, 8.4239] |

## 9. 结果解释与不确定性
## 分组比较（按效应量大小与不确定性解读）
- control：n=16，均值 8.0344（SD 35.4494），中位数 9.2850（IQR 8.7075–10.5975）。high_dose：n=20，均值 13.3005（SD 1.9675），中位数 13.6100（IQR 11.8125–14.8600）。low_dose：n=20，均值 10.9945（SD 1.9878），中位数 11.3500（IQR 9.3900–12.3325）。主检验 Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)：统计量=20.467，p=3.59e-05；效应量 epsilon_squared=0.3721（95%CI [0.1726, 0.5949]，属大(>=0.14)）。事后两两比较（Dunn test（Holm 校正），前 3 对）：control vs high_dose: p_holm=2.59e-05；high_dose vs low_dose: p_holm=0.0096；control vs low_dose: p_holm=0.0736。 在 α=0.05 下拒绝 H0：response 在 3 组间差异有统计学意义（Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)，统计量=20.467，p=3.59e-05；epsilon_squared=0.3721）。 Holm 校正后 p=7.19e-05（族大小 m=2）。
- control：n=19，均值 5.0877（SD 0.6705），中位数 5.1990（IQR 4.6865–5.4040）。high_dose：n=20，均值 5.1051（SD 0.7240），中位数 5.1840（IQR 4.6620–5.5793）。low_dose：n=20，均值 4.7583（SD 0.8405），中位数 4.8465（IQR 4.2565–5.3332）。主检验 Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)：统计量=2.211，p=0.3310；效应量 epsilon_squared=0.0381（95%CI [0.0032, 0.2387]，属小(0.01-0.06)）。事后两两比较（Dunn test（Holm 校正），前 3 对）：high_dose vs low_dose: p_holm=0.4852；control vs low_dose: p_holm=0.5186；control vs high_dose: p_holm=0.8001。 在 α=0.05 下不足以拒绝 H0：未发现 conc 在 3 组间有统计学显著差异（Kruskal-Wallis（非正态/方差不齐）+ Dunn(Holm)，p=0.3310；epsilon_squared=0.0381）。不显著不等于证明无差异。 Holm 校正后 p=0.3310（族大小 m=2）。
## 相关
- conc 与 response：Pearson r=0.069（95%CI [-0.1998, 0.3284]，p=0.6158），Spearman rho=0.060；属可忽略(<0.1)相关。相关不等于因果。
## 回归
以 response 为因变量的 OLS 回归（n=55，R²=0.0048，adj R²=-0.0140，F=0.255，p=0.6158）。没有单个预测变量在 α=0.05 下显著。残差正态性检验（D'Agostino-Pearson K²）p=4.32e-13；Breusch-Pagan 异方差检验 p=0.5954。回归系数只反映在控制其它自变量后的线性关联，不能解释为因果；共线性、外推与测量误差都会影响解读。

### 不确定性与人工确认项
- 所有结论基于观测数据的统计推断，不能单独确立因果关系；需结合研究设计与专业知识判断

## 10. 异常与处理记录
- [cleaning_issue] {"detail": "列 conc 的单元格内嵌单位 ['cm'] 与列单位 mg/L 不一致或不可自动换算；这些单元格按 unit_mismatch 标为缺失，不参与主统计"}
- [cleaning_issue] {"detail": "列 response 的单元格内嵌单位 ['tox'] 与列单位 None 不一致或不可自动换算；这些单元格按 unit_mismatch 标为缺失，不参与主统计"}
- [missing_values] {"column": "conc", "count": 1, "rate": 0.0167, "reasons": {"unit_mismatch": 1}, "handling": "标记为缺失并保留原值，不插补；该列统计量按有效 n 计算"}
- [missing_values] {"column": "response", "count": 4, "rate": 0.0667, "reasons": {"missing_token": 1, "sentinel": 1, "below_detection": 1, "unit_unknown": 1}, "handling": "标记为缺失并保留原值，不插补；该列统计量按有效 n 计算"}
- [duplicate_rows] {"count": 2, "exact": 2, "near": 0, "policy": "id_based_drop", "id_column": "sample_id", "handling": "检测到近乎唯一的记录 ID，按 ID/重复行去重并逐条记录 dropped row -> kept row；原始行保留在 records_full"}
- [statistical_outliers] {"column": "conc", "count": 1, "method": "IQR(1.5/3.0) + 修正z(MAD)>3.5", "handling": "保留在主统计并打标(mild/extreme)，另给出剔除异常值后的敏感性检验"}
- [statistical_outliers] {"column": "response", "count": 2, "method": "IQR(1.5/3.0) + 修正z(MAD)>3.5", "handling": "保留在主统计并打标(mild/extreme)，另给出剔除异常值后的敏感性检验"}

## 11. 可核验性
- 一致性自检：通过（写出的 cleaned CSV 重新读取后复算 n/均值/SD，与 result.json 逐列比对（容差 1e-4）；另检查 raw_n - dropped == clean_n）；明细：[]
- 环境：{"python": "3.12.14", "platform": "Windows-11-10.0.26300-SP0", "numpy": "2.3.5", "scipy": null, "matplotlib": null, "sqlite3": "ok", "seed": 20240601, "alpha": 0.05, "skill_version": "3.0.0"}
- 产物：{"cleaned_table": "cleaned_sample.csv", "cleaned_table_path": "examples\\mini_case_expected\\cleaned_sample.csv", "report": "report.md", "figures": ["figures/box_conc_by_group.svg", "figures/box_response_by_group.svg", "figures/hist_conc.svg", "figures/hist_response.svg", "figures/scatter_conc_vs_response.svg"], "run_log": "run_log.json", "data_dictionary": "data_dictionary.json", "stats_tables": "stats_tables.json"}

{"note": "本报告由 analyze.py 自动生成；所有数字可由 cleaned 表与 stats_core.py 复算"}
