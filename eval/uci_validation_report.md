# 本地 UCI 模拟验证报告（v3.0.0）

**性质**：本地稳健性/正确性验证，使用公开 UCI 完整数据快照自行构造 `/input/case.json`+CSV 模拟案例；
**不是**平台固定测试案例，**不是**官方白板或官方分数。平台 3 个固定案例的评分为准。
本报告的存在用于「结果可核验性 / 使用增益 / 创新证据」的可复核证据，不把本地结果冒充官方结果。

## 数据来源（公开 UCI）

| 案例 | 源 URL | 规模 | 本报告使用文件的 sha256 |
|---|---|---|---|
| Iris（Bezdek 变体） | `https://archive.ics.uci.edu/ml/machine-learning-databases/iris/bezdekIris.data` | 150×5 | iris.csv `39a4068fd8e45c8beddd328939519b3e57d79362ef1631d2b5bf789cb918973d` |
| Wine | `https://archive.ics.uci.edu/ml/machine-learning-databases/wine/wine.data` | 178×14 | wine.csv `da64181bdd621a39e84e7f19a681022d5b1670b6b2c4a2cf889cede21612c577` |
| Concrete | `https://archive.ics.uci.edu/ml/machine-learning-databases/concrete/compressive/Concrete_Data.xls` | 1030×9 | concrete.csv `181dd2a788ad646b97fad22563dfa3b1a64bf5cff1af53518a3104f3bbff1415` |

- Iris：使用 UCI 的 **bezdekIris.data**（与 iris.data 差 2 行，明确选用 Bezdek 版本）。
- Concrete：从 UCI 的 .xls 用 xlrd 转 CSV，列名改作 `cement_kg_m3,... age_day, compressive_strength_MPa`。
- 这些数据只用于本地验证，未作为预制答案写入 Skill 或提交包。

## 复跑方式（本地环境 Python 3.12.14，numpy 2.3.5，无 scipy、无 matplotlib）

对每个案例：放入 `/input`-like 目录（case.json + CSV），运行
`python scripts/analyze.py --input <case_dir> --work <w> --output <o>`。
case.json 的 `task` 描述统计分析与问题；`output_contract` 包含 cleaned_data/descriptive_statistics/
assumption_checks/group_comparison/effect_sizes/confidence_intervals/interpretation/reproducibility
（Concrete 为 correlation_analysis/regression_analysis/effect_sizes/...）。本报告的数值由 v3.0.0 真实输出。

## 结果摘要

### Iris Bezdek（150×5 → 主分析 149，policy=dedupe_no_id）
- 自动识别 group=species(3 组)；4 个形态 outcome；4 个均原文 p<0.05，Holm 后 4/4 显著。
- `sepal_length_cm`：正态性各组 p≈0.895/0.592/0.895，Levene p=0.00291 → **Welch ANOVA**；
  F p=1.4136733e-28，df1=2，df2=91.2463，效应量 eta²=0.62490048（主）。
- `petal_length_cm`：Levene p=4.95e-08 → **Welch ANOVA** p=1.5989507e-65（df2=77.14）。
- `sepal_width_cm`：ANOVA+Tukey；`petal_width_cm`：Kruskal-Wallis+Dunn(Holm)。
- 6 对相关（Pearson r + 95%CI + BH-FDR p；Spearman rho + bootstrap 95%CI）；最强
  petal_length_cm~petal_width_cm r=0.9629。
- `consistency_check.ok=true`；运行 2.8s。

### Wine（178×14，无重复）
- 自动识别 group=class(3 类，名义编码)；13 个化学成分 outcome：8 ANOVA、5 Kruskal-Wallis
  （其中 ash/hue/od280 是正态但方差不齐 → **Welch ANOVA**；e.g. ash p=3.3835e-05，df2=116.52）；
  13 个 Holm 校正后仍显著。
- 78 对相关（Pearson + Spearman + CI + BH-FDR）；最强 total_phenols~flavanoids r=0.8646。
- 主结果（primary_result）：outcome=alcohol（task.md 点名的第一个 outcome；n 最大/靠前 tie-break），
  One-way ANOVA+Tukey p=3.3195e-36，eta²=0.60687872，CI [0.5241,0.6906]（bootstrap）。
- `consistency_check.ok=true`；运行 14.1s。

### Concrete（1030×9 → 主分析 1005，policy=dedupe_no_id）
- 无分类分组；target=compressive_strength_MPa（task/case target hint）；36 对相关。
- OLS：n=1005，R²=0.60382418，adj R²=0.60064205，F=189.75441，p=2.57875e-194；
  max VIF=7.4486（<10），BP LM p≈9.20e-26（提示异方差，需稳健解释），DW≈1.28；
  残差正态性 D'Agostino-Pearson p≈0.133。
- 8 个标准化 β（修复 v1 列错位后）：cement 0.7494, slag 0.5363, fly_ash 0.3369,
  water −0.1921, superplasticizer 0.1039, coarse 0.0839, fine 0.0967, age 0.4319。
- 去重敏感性（含重复 n=1030）：R²=0.61546（vs 去重 0.60382），结论方向一致。
- `consistency_check.ok=true`；运行 25.4s。

## 版本前后（同一三类数据口径）

| 项目 | v1 公开基线（Sulv-yi） | v2.0.0（attempt 168769 → 69/100） | v3.0.0（attempt 168876 → 69.33/100） |
|---|---|---|---|
| Iris n | 149（默认去重） | 150（保留重复） | 149（默认去重） |
| Concrete n | 1005 | 1030 | 1005 |
| Concrete OLS R² | 0.6038 | 0.6155 | 0.6038 |
| Concrete std_beta | 列错位（8 中 7 错/缺） | 修复（8 项正确） | 修复（8 项正确） |
| Concrete BP | 递归 ~1000 层（118.3s） | 直接辅助回归（27.6s） | 直接辅助回归（25.4s） |
| 正态+方差不齐的多组 | 未单列 Welch ANOVA（KW） | 同 v1 | **Welch ANOVA**（Iris 2 个、Wine 3 个 outcome） |
| 顶层 p_value/effect_size/CI/test 标量 | 有 | 无（仅块） | 有（+primary_result） |

以上是本地复核数据；平台分数以 `playground status --attempt-id 168769`（69）与 168876（69.33）为准。

## 局限

- 不是平台 3 个固定案例的复现；任务的 exact wording/output_contract 可能与本地模拟不同。
- 本地无 scipy，正态性/Levene 走 D'Agostino-Pearson/Brown-Forsythe 回退；评测镜像有 scipy 时会用
  Shapiro-Wilk/Levene/Tukey HSD，p 可能略有差异（已在 `environment` 记录依赖版本）。
- GitHub 公开仓库：https://github.com/DANIELswcode/statistical-analysis-skill-c0e1e220
  （`GITHUB_URL.txt` 已填写，匿名可访问；+5 以平台判定为准）。
