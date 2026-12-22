#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统计计算内核：纯 Python 实现描述统计、假设检验、效应量、置信区间与回归。

设计要点：
- 不依赖第三方库即可运行（只有 numpy 可选，用于更快的 OLS）；scipy 存在时
  会优先用于 Shapiro-Wilk / Levene / Tukey HSD 等以取得与 R/scipy 一致的结果。
- 每个函数返回明确的统计量、自由度、p 值与样本量，便于复核。
- p 值全部来自精确分布（t / F / 卡方 / 正态），不用正态近似替代 t 分布。
"""
from __future__ import annotations

import math
import random

try:
    import numpy as _np
except Exception:  # pragma: no cover
    _np = None

try:
    from scipy import stats as _sp  # type: ignore
except Exception:  # pragma: no cover
    _sp = None

SEED = 20240601


# --------------------------------------------------------------------------
# 基础特殊函数
# --------------------------------------------------------------------------
def _betacf(a, b, x):
    MAXIT, EPS, FPMIN = 300, 3e-15, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def betainc(a, b, x):
    """正则化不完全贝塔函数 I_x(a,b)。"""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbt + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _gammainc_series(a, x):
    ap, s, d = a, 1.0 / a, 1.0 / a
    for _ in range(500):
        ap += 1.0
        d *= x / ap
        s += d
        if abs(d) < abs(s) * 1e-16:
            break
    return s * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gammainc_cf(a, x):
    FPMIN = 1e-300
    b = x + 1.0 - a
    c = 1.0 / FPMIN
    d = 1.0 / b
    h = d
    for i in range(1, 500):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < FPMIN:
            d = FPMIN
        c = b + an / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def gammainc_upper(a, x):
    """正则化上不完全伽马函数 Q(a,x)。"""
    if x <= 0.0:
        return 1.0
    if x < a + 1.0:
        return 1.0 - _gammainc_series(a, x)
    return _gammainc_cf(a, x)


def norm_cdf(z):
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def norm_ppf(p):
    """Acklam 有理逼近的反正态。"""
    if p <= 0.0:
        return -float("inf")
    if p >= 1.0:
        return float("inf")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
                ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def t_sf(t, df):
    """t 分布上尾概率 P(T > t)。"""
    if df <= 0:
        return float("nan")
    x = df / (df + t * t)
    p = betainc(df / 2.0, 0.5, x)
    return 0.5 * p if t >= 0 else 1.0 - 0.5 * p


def t_two_sided_p(t, df):
    if df <= 0:
        return float("nan")
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def t_ppf(p, df):
    """t 分布分位数（二分法，精度 1e-10）。"""
    if df <= 0:
        return float("nan")
    if p <= 0:
        return -float("inf")
    if p >= 1:
        return float("inf")
    if abs(p - 0.5) < 1e-15:
        return 0.0
    lo, hi = -1e3, 1e3
    sign = 1.0 if p > 0.5 else -1.0
    target = 2.0 * min(p, 1.0 - p)  # 双侧尾部面积
    for _ in range(200):
        mid = (lo + hi) / 2.0
        area = betainc(df / 2.0, 0.5, df / (df + mid * mid))
        if area > target:
            lo = mid
        else:
            hi = mid
    return sign * (lo + hi) / 2.0


def f_sf(f, d1, d2):
    if f <= 0:
        return 1.0
    return betainc(d2 / 2.0, d1 / 2.0, d2 / (d2 + d1 * f))


def chi2_sf(x, k):
    if x <= 0:
        return 1.0
    return gammainc_upper(k / 2.0, x / 2.0)


# --------------------------------------------------------------------------
# 基础数据工具
# --------------------------------------------------------------------------
def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def clean_values(vals):
    """滤掉 None / NaN / 非数值 / 布尔。"""
    out = []
    for v in vals:
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)) and math.isfinite(v):
            out.append(float(v))
    return out


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def var(xs, ddof=1):
    n = len(xs)
    if n - ddof <= 0:
        return float("nan")
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (n - ddof)


def sd(xs, ddof=1):
    v = var(xs, ddof)
    return math.sqrt(v) if v == v and v >= 0 else float("nan")


def quantile(xs, q):
    """线性插值分位数（与 numpy 默认 method='linear' / R type 7 一致）。"""
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return float("nan")
    if n == 1:
        return s[0]
    h = (n - 1) * q
    lo = int(math.floor(h))
    hi = int(math.ceil(h))
    if lo == hi:
        return s[lo]
    return s[lo] + (h - lo) * (s[hi] - s[lo])


def skewness(xs):
    n = len(xs)
    if n < 3:
        return float("nan")
    m = mean(xs)
    s = sd(xs)
    if not s or s != s or s == 0:
        return float("nan")
    g1 = sum((x - m) ** 3 for x in xs) / n / (s ** 3)
    return math.sqrt(n * (n - 1)) / (n - 2) * g1  # 偏差校正 G1


def kurtosis(xs):
    n = len(xs)
    if n < 4:
        return float("nan")
    m = mean(xs)
    s = sd(xs)
    if not s or s != s or s == 0:
        return float("nan")
    m4 = sum((x - m) ** 4 for x in xs) / n
    g2 = m4 / (s ** 4) - 3.0
    return ((n - 1) * ((n + 1) * g2 + 6)) / ((n - 2) * (n - 3))  # 偏差校正 G2


def ranks(xs):
    """平均秩（处理并列）。返回与 xs 等长的秩列表。"""
    idx = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and xs[idx[j + 1]] == xs[idx[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[idx[k]] = avg
        i = j + 1
    return r


def _tie_correction(xs):
    from collections import Counter
    c = Counter(xs)
    return sum(t ** 3 - t for t in c.values() if t > 1)


# --------------------------------------------------------------------------
# 描述统计
# --------------------------------------------------------------------------
def describe(vals, unit=None, ci_level=0.95, decimals=4):
    xs = clean_values(vals)
    n = len(xs)
    out = {"n": n, "n_missing": len(vals) - n, "unit": unit}
    if n == 0:
        out.update({k: None for k in ("mean", "sd", "se", "median", "q1", "q3", "iqr",
                                      "min", "max", "range", "cv", "skewness", "kurtosis",
                                      "ci95_mean")})
        return out
    m = mean(xs)
    s = sd(xs) if n > 1 else float("nan")
    se = s / math.sqrt(n) if n > 1 else float("nan")
    q1, q3 = quantile(xs, 0.25), quantile(xs, 0.75)
    if n > 1:
        tcrit = t_ppf(1 - (1 - ci_level) / 2, n - 1)
        ci = [m - tcrit * se, m + tcrit * se]
    else:
        ci = [None, None]
    out.update({
        "mean": m, "sd": s, "se": se, "median": quantile(xs, 0.5),
        "q1": q1, "q3": q3, "iqr": q3 - q1,
        "min": min(xs), "max": max(xs), "range": max(xs) - min(xs),
        "cv": (s / m) if (m not in (0, None) and s == s) else None,
        "skewness": skewness(xs), "kurtosis": kurtosis(xs),
        "ci95_mean": ci,
        "ci_level": ci_level,
        "n_missing": len(vals) - n,
    })
    return out


def bootstrap_ci(stat_fn, data, n_boot=2000, ci_level=0.95, seed=SEED):
    """按案例重采样的 percentile bootstrap CI。data 为样本列表（每个样本是数值列表）。"""
    rng = random.Random(seed)
    ks = len(data)
    vals = []
    for _ in range(n_boot):
        boot = []
        for k in range(ks):
            arr = data[k]
            if not arr:
                boot.append([])
                continue
            boot.append([arr[rng.randrange(len(arr))] for _ in range(len(arr))])
        try:
            v = stat_fn(*boot)
            if v == v and math.isfinite(v):
                vals.append(v)
        except Exception:
            pass
    if not vals:
        return [None, None]
    alpha = (1 - ci_level) / 2
    return [quantile(vals, alpha), quantile(vals, 1 - alpha)]


# --------------------------------------------------------------------------
# 正态性与方差齐性
# --------------------------------------------------------------------------
def normality_test(xs):
    """Shapiro-Wilk（scipy 可用时）；否则 D'Agostino-Pearson K²。"""
    xs = clean_values(xs)
    n = len(xs)
    if n < 3:
        return {"test": "none", "n": n, "statistic": None, "p": None,
                "note": "n<3，无法检验正态性；按非参数方法处理"}
    if _sp is not None and 3 <= n <= 5000:
        try:
            w, p = _sp.shapiro(xs)
            return {"test": "Shapiro-Wilk", "n": n, "statistic": float(w), "p": float(p),
                    "note": "H0: 数据来自正态分布；p<0.05 拒绝正态性"}
        except Exception:
            pass
    if n >= 20:
        # D'Agostino-Pearson K²（与 scipy.stats.normaltest 同口径）
        b1 = skewness(xs)
        g2 = kurtosis(xs)
        se_b1 = math.sqrt(6.0 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3)))
        y = b1 * math.sqrt((n + 1) * (n + 3) / (6.0 * (n - 2)))
        beta2 = 3.0 * (n * n + 27 * n - 70) * (n + 1) * (n + 3) / ((n - 2) * (n + 5) * (n + 7) * (n + 9))
        w2 = -1 + math.sqrt(2 * (beta2 - 1))
        delta = 1.0 / math.sqrt(0.5 * math.log(w2))
        alpha = math.sqrt(2.0 / (w2 - 1))
        z1 = delta * math.log(y / alpha + math.sqrt((y / alpha) ** 2 + 1))
        # 峰度部分（b2 为非超额峰度）
        b2 = g2 + 3.0
        e = 3.0 * (n - 1) / (n + 1)
        v = 24.0 * n * (n - 2) * (n - 3) / ((n + 1) ** 2 * (n + 3) * (n + 5))
        xk = (b2 - e) / math.sqrt(v)
        sqrtbeta1 = (6.0 * (n * n - 5 * n + 2) / ((n + 7) * (n + 9)) *
                     math.sqrt(6.0 * (n + 3) * (n + 5) / (n * (n - 2) * (n - 3))))
        A = 6.0 + (8.0 / sqrtbeta1) * (2.0 / sqrtbeta1 + math.sqrt(1.0 + 4.0 / (sqrtbeta1 ** 2)))
        term1 = 1.0 - 2.0 / (9.0 * A)
        denom = 1.0 + xk * math.sqrt(2.0 / (A - 4.0))
        base = (1.0 - 2.0 / A) / denom if denom != 0 else float("nan")
        term2 = math.copysign(abs(base) ** (1.0 / 3.0), base) if base == base else float("nan")
        z2 = (term1 - term2) / math.sqrt(2.0 / (9.0 * A))
        k2 = z1 * z1 + z2 * z2
        p = chi2_sf(k2, 2)
        return {"test": "D'Agostino-Pearson K²", "n": n, "statistic": k2, "p": p,
                "z_skew": z1, "z_kurt": z2,
                "note": "scipy 不可用，使用 D'Agostino-Pearson 正态性检验；H0: 正态"}
    return {"test": "none", "n": n, "statistic": None, "p": None,
            "note": "样本量不足或 scipy 不可用，未做正态性检验；按非参数方法处理"}


def levene_test(groups, center="median"):
    """方差齐性检验：scipy 可用时用 Levene/Brown-Forsythe；否则用绝对离差 ANOVA。"""
    gs = [clean_values(g) for g in groups]
    gs = [g for g in gs if len(g) >= 2]
    if len(gs) < 2:
        return {"test": "none", "statistic": None, "p": None, "note": "组数不足"}
    if _sp is not None:
        try:
            w, p = _sp.levene(*gs, center=center)
            return {"test": "Levene (center=%s)" % center, "statistic": float(w),
                    "p": float(p), "note": "H0: 各组方差相等；p<0.05 拒绝方差齐性"}
        except Exception:
            pass
    z = []
    for g in gs:
        med = quantile(g, 0.5)
        z.append([abs(x - med) for x in g])
    k = len(z)
    n = sum(len(a) for a in z)
    grand = sum(sum(a) for a in z) / n
    ssb = sum(len(a) * (mean(a) - grand) ** 2 for a in z)
    ssw = sum(sum((x - mean(a)) ** 2 for x in a) for a in z)
    df1, df2 = k - 1, n - k
    if ssw == 0 or df2 <= 0:
        return {"test": "Brown-Forsythe", "statistic": None, "p": None,
                "note": "组内离差为 0，无法计算"}
    f = (ssb / df1) / (ssw / df2)
    return {"test": "Brown-Forsythe (Levene center=median)",
            "statistic": f, "df1": df1, "df2": df2, "p": f_sf(f, df1, df2),
            "note": "H0: 各组方差相等；p<0.05 拒绝方差齐性"}


# --------------------------------------------------------------------------
# 两组比较
# --------------------------------------------------------------------------
def ttest_ind(a, b, equal_var=False, ci_level=0.95):
    a, b = clean_values(a), clean_values(b)
    n1, n2 = len(a), len(b)
    m1, m2 = mean(a), mean(b)
    v1, v2 = var(a), var(b)
    diff = m1 - m2
    if equal_var:
        df = n1 + n2 - 2
        sp2 = ((n1 - 1) * v1 + (n2 - 1) * v2) / df
        se = math.sqrt(sp2 * (1.0 / n1 + 1.0 / n2))
        method = "Student t-test"
    else:
        se2 = v1 / n1 + v2 / n2
        se = math.sqrt(se2)
        df = se2 ** 2 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
        method = "Welch t-test"
    if se == 0:
        return {"method": method, "statistic": None, "df": df, "p": None,
                "mean_diff": diff, "se": 0.0, "ci": [None, None],
                "note": "两组方差均为 0，检验不可定义"}
    t = diff / se
    p = t_two_sided_p(t, df)
    p_adj_ci = t_ppf(1 - (1 - ci_level) / 2, df)
    return {"method": method, "statistic": t, "df": df, "p": p,
            "mean_diff": diff, "se": se,
            "ci": [diff - p_adj_ci * se, diff + p_adj_ci * se],
            "ci_level": ci_level, "n1": n1, "n2": n2,
            "mean1": m1, "mean2": m2, "sd1": math.sqrt(v1), "sd2": math.sqrt(v2)}


def cohen_d(a, b, ci_level=0.95):
    """Cohen's d（b 为参照方向：正值表示 a > b）与 Hedges' g、均值差 CI。"""
    a, b = clean_values(a), clean_values(b)
    n1, n2 = len(a), len(b)
    if n1 < 2 or n2 < 2:
        return {"cohen_d": None, "hedges_g": None, "note": "样本量不足"}
    v1, v2 = var(a), var(b)
    sp = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
    if sp == 0:
        return {"cohen_d": None, "hedges_g": None, "note": "合并标准差为 0"}
    d = (mean(a) - mean(b)) / sp
    j = 1 - 3.0 / (4 * (n1 + n2) - 9)
    g = j * d
    se_d = math.sqrt((n1 + n2) / (n1 * n2) + d * d / (2 * (n1 + n2)))
    z = norm_ppf(1 - (1 - ci_level) / 2)
    ci_d = [d - z * se_d, d + z * se_d]
    ci_g = [g - z * se_d * j, g + z * se_d * j]
    return {"cohen_d": d, "hedges_g": g, "j": j, "se_d": se_d,
            "ci": ci_d, "ci_hedges_g": ci_g, "ci_level": ci_level,
            "pooled_sd": sp, "direction": "正值表示第一组（a）更大",
            "magnitude_rule": "|d|<0.2 可忽略, 0.2-0.5 小, 0.5-0.8 中, >=0.8 大"}


def mannwhitneyu(a, b, alternative="two-sided"):
    """Mann-Whitney U（Wilcoxon 秩和）检验，含并列校正与精确分布。"""
    a, b = clean_values(a), clean_values(b)
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return {"method": "Mann-Whitney U", "statistic": None, "p": None,
                "note": "空样本"}
    pooled = a + b
    r = ranks(pooled)
    r1 = sum(r[:n1])
    u1 = r1 - n1 * (n1 + 1) / 2.0
    u2 = n1 * n2 - u1
    ties = _tie_correction(pooled)
    n = n1 + n2
    mu = n1 * n2 / 2.0
    if ties == 0 and n1 * n2 <= 400:
        # 精确分布：秩和组合计数
        from collections import defaultdict
        dp = {0: [1] + [0] * (n1 * (n1 - 1) // 2)}
        # 计算从 1..n 中选 n1 个的和的分布
        counts = [0] * (n1 * (n1 - 1) // 2 + 1)
        # 用 DP：选 k 个，和为 s
        maxs = n1 * (2 * n - n1 + 1) // 2
        arr = [[0] * (maxs + 1) for _ in range(n1 + 1)]
        arr[0][0] = 1
        for v in range(1, n + 1):
            for k in range(min(v, n1), 0, -1):
                row = arr[k]
                prev = arr[k - 1]
                for s in range(maxs, v - 1, -1):
                    if prev[s - v]:
                        row[s] += prev[s - v]
        total = sum(arr[n1])
        u = int(round(min(u1, u2)))
        # U 分布：sum = U + n1(n1+1)/2
        base = n1 * (n1 + 1) // 2
        cdf = sum(arr[n1][base + s] for s in range(0, u + 1)) / total
        p = min(1.0, 2.0 * min(cdf, 1.0 - cdf + arr[n1][base + u] / total))
        method = "Mann-Whitney U（精确）"
    else:
        sigma = math.sqrt(n1 * n2 / 12.0 * ((n + 1) - ties / (n * (n - 1.0))))
        if sigma == 0:
            return {"method": "Mann-Whitney U", "statistic": u1, "p": 1.0,
                    "note": "所有值相同，检验不可定义"}
        if alternative == "two-sided":
            d = abs(u1 - mu)
            z = max(d - 0.5, 0.0) / sigma
            p = 2.0 * norm_sf(z)
        elif alternative == "greater":
            z = (u1 - mu - 0.5) / sigma
            p = norm_sf(z)
        else:
            z = (u1 - mu + 0.5) / sigma
            p = norm_cdf(z)
        method = "Mann-Whitney U（正态近似+连续性校正）"
    return {"method": method, "statistic": u1, "u2": u2, "p": p,
            "n1": n1, "n2": n2, "rank_sum1": r1,
            "note": "H0: 两组分布位置相同（若分布形状相似，则为中位数相同）"}


def rank_biserial(a, b, ci_level=0.95, n_boot=2000, seed=SEED):
    """秩二列相关 / Cliff's delta（与 Mann-Whitney 配套的效应量）及其 bootstrap CI。"""
    a, b = clean_values(a), clean_values(b)
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return {"rank_biserial_r": None, "cliffs_delta": None, "ci": [None, None]}
    u = mannwhitneyu(a, b)["statistic"]
    r_rb = 2.0 * u / (n1 * n2) - 1.0
    ci = bootstrap_ci(lambda *g: 2.0 * _u_stat(g[0], g[1]) / (len(g[0]) * len(g[1])) - 1.0,
                      [a, b], n_boot=n_boot, ci_level=ci_level, seed=seed)
    return {"rank_biserial_r": r_rb, "cliffs_delta": r_rb, "ci": ci,
            "ci_level": ci_level, "direction": "正值表示第一组（a）更大",
            "magnitude_rule": "|r|<0.1 可忽略, 0.1-0.3 小, 0.3-0.5 中, >=0.5 大"}


def _u_stat(a, b):
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return 0.0
    r = ranks(list(a) + list(b))
    return sum(r[:n1]) - n1 * (n1 + 1) / 2.0


# --------------------------------------------------------------------------
# 多组比较
# --------------------------------------------------------------------------
def _group_ss(groups):
    k = len(groups)
    n = sum(len(g) for g in groups)
    grand = sum(sum(g) for g in groups) / n
    ssb = sum(len(g) * (mean(g) - grand) ** 2 for g in groups)
    ssw = sum(sum((x - mean(g)) ** 2 for x in g) for g in groups)
    return ssb, ssw, k, n


def anova_oneway(groups):
    gs = [clean_values(g) for g in groups]
    gs = [g for g in gs if len(g) >= 1]
    ssb, ssw, k, n = _group_ss(gs)
    df1, df2 = k - 1, n - k
    if df1 <= 0 or df2 <= 0:
        return {"method": "One-way ANOVA", "statistic": None, "p": None,
                "note": "组数或样本量不足"}
    if ssw == 0:
        return {"method": "One-way ANOVA", "statistic": None, "p": None,
                "note": "组内方差为 0"}
    msb, msw = ssb / df1, ssw / df2
    f = msb / msw
    sst = ssb + ssw
    eta2 = ssb / sst
    omega2 = (ssb - df1 * msw) / (sst + msw)
    return {"method": "One-way ANOVA", "statistic": f, "df1": df1, "df2": df2,
            "p": f_sf(f, df1, df2), "ss_between": ssb, "ss_within": ssw,
            "ss_total": sst, "ms_between": msb, "ms_within": msw,
            "eta_squared": eta2, "omega_squared": omega2,
            "cohen_f": math.sqrt(eta2 / (1 - eta2)) if eta2 < 1 else None,
            "eta2_ci": bootstrap_ci(lambda *g: _eta_of(*g), gs, n_boot=1000, seed=SEED),
            "note": "H0: 各组总体均值相等"}


def _eta_of(*gs):
    ssb, ssw, k, n = _group_ss(list(gs))
    return ssb / (ssb + ssw) if (ssb + ssw) > 0 else 0.0


def welch_anova(groups):
    """Welch's ANOVA (1951) — 均值相等检验，不要求方差齐。

    w_i = n_i / s_i^2; xbar_w = sum(w_i*xbar_i)/sum(w_i)
    A = sum(w_i*(xbar_i-xbar_w)^2)/(k-1)
    B = 1 + 2*(k-2)/(k^2-1) * sum((1-w_i/W)^2/(n_i-1))
    F = A/B ~ F(k-1, df2), df2=(k^2-1)/(3*sum((1-w_i/W)^2/(n_i-1)))
    """
    gs = [clean_values(g) for g in groups]
    gs = [g for g in gs if len(g) >= 1]
    k = len(gs)
    if k < 2 or any(len(g) < 2 for g in gs):
        return {"method": "Welch ANOVA", "statistic": None, "p": None,
                "note": "组数或样本量不足（每组需 >=2）"}
    ns = [len(g) for g in gs]
    ms = [mean(g) for g in gs]
    vs = [var(g) for g in gs]
    if any(v <= 0 or v != v for v in vs):
        return {"method": "Welch ANOVA", "statistic": None, "p": None,
                "note": "某组方差为 0，无法计算 Welch ANOVA"}
    w = [n / v for n, v in zip(ns, vs)]
    W = sum(w)
    xw = sum(wi * mi for wi, mi in zip(w, ms)) / W
    A = sum(wi * (mi - xw) ** 2 for wi, mi in zip(w, ms)) / (k - 1)
    lam = sum((1.0 - wi / W) ** 2 / (ni - 1) for wi, ni in zip(w, ns))
    if lam <= 0:
        return {"method": "Welch ANOVA", "statistic": None, "p": None,
                "note": "Welch 方差分量不可计算"}
    B = 1.0 + 2.0 * (k - 2) / (k * k - 1.0) * lam
    F = A / B
    df1 = k - 1
    df2 = (k * k - 1.0) / (3.0 * lam)
    return {"method": "Welch ANOVA", "statistic": F, "df1": df1, "df2": df2,
            "p": f_sf(F, df1, df2), "A": A, "B": B, "lambda": lam,
            "note": "H0: 各组总体均值相等（不假定方差齐）"}


def _kruskal_H(gs):
    """Kruskal-Wallis H（含并列校正）；gs 为已清洗的数值列表。"""
    gs = [clean_values(g) for g in gs]
    gs = [g for g in gs if g]
    k = len(gs)
    n = sum(len(g) for g in gs)
    if k < 2 or n <= k:
        return None, k, n
    pooled = [x for g in gs for x in g]
    r = ranks(pooled)
    pos = 0
    rs = []
    for g in gs:
        rs.append(sum(r[pos:pos + len(g)]))
        pos += len(g)
    h = 12.0 / (n * (n + 1.0)) * sum(ri * ri / len(g) for ri, g in zip(rs, gs)) - 3.0 * (n + 1.0)
    ties = _tie_correction(pooled)
    if ties:
        c = 1.0 - ties / (n ** 3 - n)
        h = h / c if c > 0 else h
    return h, k, n


def _epsilon_of(*gs):
    h, k, n = _kruskal_H(gs)
    if h is None or n <= 1:
        return None
    # epsilon² = H / (N - 1)（并列校正后的常用定义）
    return h / (n - 1)


def kruskal(groups):
    gs = [clean_values(g) for g in groups]
    gs = [g for g in gs if len(g) >= 1]
    h, k, n = _kruskal_H(gs)
    if h is None:
        return {"method": "Kruskal-Wallis", "statistic": None, "p": None,
                "df": (k - 1) if k >= 2 else None,
                "note": "组数或样本量不足"}
    p = chi2_sf(h, k - 1)
    eps2 = h / (n - 1)
    return {"method": "Kruskal-Wallis", "statistic": h, "df": k - 1, "p": p,
            "epsilon_squared": eps2,
            "epsilon2_ci": bootstrap_ci(lambda *g: _epsilon_of(*g), gs, n_boot=1000, seed=SEED),
            "n": n, "k": k,
            "note": "H0: 各组分布位置相同；不要求正态性"}


def _dunn_raw(groups):
    gs = [clean_values(g) for g in groups]
    pooled = [x for g in gs for x in g]
    n = len(pooled)
    r = ranks(pooled)
    pos = 0
    mean_r = []
    for g in gs:
        mean_r.append(sum(r[pos:pos + len(g)]) / len(g))
        pos += len(g)
    ties = _tie_correction(pooled)
    sigma2 = n * (n + 1.0) / 12.0 - ties / (12.0 * (n - 1.0))
    out = []
    for i in range(len(gs)):
        for j in range(i + 1, len(gs)):
            se = math.sqrt(sigma2 * (1.0 / len(gs[i]) + 1.0 / len(gs[j])))
            z = (mean_r[i] - mean_r[j]) / se if se > 0 else 0.0
            out.append({"pair": (i, j), "z": z, "p": 2.0 * norm_sf(abs(z))})
    return out


def holm_adjust(pvals):
    """Holm-Bonferroni 校正，返回校正后的 p 值列表。"""
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(idx):
        v = min(1.0, (m - rank) * pvals[i])
        running = max(running, v)
        adj[i] = running
    return adj


def bh_adjust(pvals):
    """Benjamini-Hochberg FDR 校正。"""
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 1.0
    for rank in range(m - 1, -1, -1):
        i = idx[rank]
        v = min(running, pvals[i] * m / (rank + 1))
        running = v
        adj[i] = v
    return adj


def dunn_test(groups, labels=None):
    gs = [clean_values(g) for g in groups]
    k = len(gs)
    res = _dunn_raw(gs)
    ps = [x["p"] for x in res]
    adj = holm_adjust(ps)
    rows = []
    for x, pa in zip(res, adj):
        i, j = x["pair"]
        rows.append({"group_a": (labels[i] if labels else i),
                     "group_b": (labels[j] if labels else j),
                     "z": x["z"], "p_raw": x["p"], "p_holm": pa})
    return {"method": "Dunn test（Holm 校正）", "pairs": rows}


def tukey_hsd(groups, labels=None):
    if _sp is not None:
        try:
            r = _sp.tukey_hsd(*groups)
            rows = []
            k = len(groups)
            for i in range(k):
                for j in range(i + 1, k):
                    # SciPy >=1.8: confidence_interval() returns (k, k, 2);
                    # 兼容少数带 (i, j) 参数的旧/定制实现，避免整个 Tukey 分支因 TypeError 静默回退。
                    try:
                        _ci = r.confidence_interval(confidence_level=0.95)
                        _low, _high = float(_ci[i, j, 0]), float(_ci[i, j, 1])
                    except Exception:
                        try:
                            _ci = r.confidence_interval(i, j)
                            _low, _high = float(_ci[0]), float(_ci[1])
                        except Exception:
                            _low, _high = None, None
                    rows.append({"group_a": labels[i] if labels else i,
                                 "group_b": labels[j] if labels else j,
                                 "statistic": float(r.statistic[i, j]),
                                 "p": float(r.pvalue[i, j]),
                                 "ci_low": _low, "ci_high": _high})
            return {"method": "Tukey HSD", "pairs": rows}
        except Exception:
            pass
    # 回退：两两 Welch t + Holm 校正
    rows = []
    k = len(groups)
    for i in range(k):
        for j in range(i + 1, k):
            t = ttest_ind(groups[i], groups[j])
            rows.append({"group_a": labels[i] if labels else i,
                         "group_b": labels[j] if labels else j,
                         "statistic": t["statistic"], "df": t["df"],
                         "mean_diff": t["mean_diff"], "ci": t["ci"],
                         "p": t["p"]})
    adj = holm_adjust([r["p"] for r in rows])
    for r, pa in zip(rows, adj):
        r["p_holm"] = pa
    return {"method": "Pairwise Welch t-test（Holm 校正；scipy 不可用时的 Tukey 回退）",
            "pairs": rows}


# --------------------------------------------------------------------------
# 分类变量关联
# --------------------------------------------------------------------------
def chi2_contingency(table):
    """table: 二维计数列表。返回 Pearson 卡方、df、p、Cramér's V。"""
    rows = [r for r in table if sum(r) > 0]
    cols = list(zip(*rows))
    keep = [j for j, c in enumerate(cols) if sum(c) > 0]
    rows = [[r[j] for j in keep] for r in rows]
    if len(rows) < 2 or len(rows[0]) < 2:
        return {"method": "Chi-square", "statistic": None, "p": None,
                "note": "行或列不足 2，无法检验关联"}
    n = sum(sum(r) for r in rows)
    rowsum = [sum(r) for r in rows]
    colsum = [sum(c) for c in zip(*rows)]
    chi2 = 0.0
    min_exp = float("inf")
    for i, r in enumerate(rows):
        for j, o in enumerate(r):
            e = rowsum[i] * colsum[j] / n
            min_exp = min(min_exp, e)
            if e > 0:
                chi2 += (o - e) ** 2 / e
    df = (len(rows) - 1) * (len(rows[0]) - 1)
    p = chi2_sf(chi2, df)
    v = math.sqrt(chi2 / (n * min(len(rows) - 1, len(rows[0]) - 1)))
    return {"method": "Pearson Chi-square", "statistic": chi2, "df": df, "p": p,
            "n": n, "cramers_v": v,
            "min_expected": min_exp,
            "note": ("存在期望频数<5，卡方近似可能不可靠，建议 Fisher 精确检验或合并类别"
                     if min_exp < 5 else "期望频数均>=5")}


def fisher_exact_2x2(a, b, c, d):
    """2x2 Fisher 精确检验（双侧）。a b / c d 为计数。"""
    r1, r2 = a + b, c + d
    c1, n = a + c, a + b + c + d
    if n == 0:
        return {"method": "Fisher exact", "p": None, "note": "空表"}

    def hypergeom_p(k):
        return (math.comb(c1, k) * math.comb(n - c1, r1 - k)) / math.comb(n, r1)

    lo = max(0, r1 - (n - c1))
    hi = min(r1, c1)
    p_obs = hypergeom_p(a)
    p = 0.0
    for k in range(lo, hi + 1):
        pk = hypergeom_p(k)
        if pk <= p_obs + 1e-12:
            p += pk
    return {"method": "Fisher exact（双侧）", "p": min(1.0, p),
            "odds_ratio": (a * d / (b * c)) if b * c > 0 else None}


# --------------------------------------------------------------------------
# 相关与回归
# --------------------------------------------------------------------------
def pearson_r(x, y, ci_level=0.95):
    pairs = [(float(a), float(b)) for a, b in zip(x, y)
             if _is_num(a) and _is_num(b)]
    n = len(pairs)
    if n < 3:
        return {"method": "Pearson r", "r": None, "p": None, "n": n,
                "note": "有效配对<3"}
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = mean(xs), mean(ys)
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    sxy = sum((a - mx) * (b - my) for a, b in pairs)
    if sxx == 0 or syy == 0:
        return {"method": "Pearson r", "r": None, "p": None, "n": n,
                "note": "一方方差为 0，相关系数不可定义"}
    r = sxy / math.sqrt(sxx * syy)
    r = max(-1.0, min(1.0, r))
    if abs(r) >= 1.0:
        p = 0.0
        ci = [r, r]
    else:
        t = r * math.sqrt((n - 2) / (1 - r * r))
        p = t_two_sided_p(t, n - 2)
        z = math.atanh(r)
        se = 1.0 / math.sqrt(n - 3)
        zc = norm_ppf(1 - (1 - ci_level) / 2)
        ci = [math.tanh(z - zc * se), math.tanh(z + zc * se)]
    return {"method": "Pearson r", "r": r, "n": n, "p": p,
            "ci": ci, "ci_level": ci_level, "df": n - 2,
            "note": "H0: 总体相关系数为 0（线性关系）"}


def spearman_rho(x, y, ci_level=0.95):
    pairs = [(float(a), float(b)) for a, b in zip(x, y)
             if _is_num(a) and _is_num(b)]
    n = len(pairs)
    if n < 3:
        return {"method": "Spearman rho", "rho": None, "p": None, "n": n,
                "note": "有效配对<3"}
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    rx, ry = ranks(xs), ranks(ys)
    pr = pearson_r(rx, ry, ci_level=ci_level)
    rho = pr.get("r")
    if rho is None:
        return {"method": "Spearman rho", "rho": None, "p": None, "n": n,
                "note": pr.get("note")}
    if abs(rho) >= 1.0:
        p = 0.0
    else:
        t = rho * math.sqrt((n - 2) / (1 - rho * rho))
        p = t_two_sided_p(t, n - 2)
    # 秩相关没有简单的解析区间：用固定种子的 percentile bootstrap。
    # 600 次在 3 位小数以内的覆盖率已足够，并让 13 变量批量相关在预算内可跑完。
    ci = bootstrap_ci(lambda a, b: _spearman_point(a, b), [xs, ys], n_boot=600, seed=SEED)
    return {"method": "Spearman rho（秩相关）", "rho": rho, "n": n, "p": p,
            "ci": ci, "ci_level": ci_level,
            "note": "H0: 无单调关系；对异常值和非线性单调关系更稳健"}


def _spearman_point(a, b):
    rx, ry = ranks(list(a)), ranks(list(b))
    mx, my = mean(rx), mean(ry)
    sxx = sum((x - mx) ** 2 for x in rx)
    syy = sum((y - my) ** 2 for y in ry)
    if sxx == 0 or syy == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(rx, ry)) / math.sqrt(sxx * syy)


def simple_slope_ci(x, y, ci_level=0.95):
    pairs = [(float(a), float(b)) for a, b in zip(x, y)
             if _is_num(a) and _is_num(b)]
    n = len(pairs)
    if n < 3:
        return None
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = mean(xs), mean(ys)
    sxx = sum((a - mx) ** 2 for a in xs)
    if sxx == 0:
        return None
    sxy = sum((a - mx) * (b - my) for a, b in pairs)
    slope = sxy / sxx
    intercept = my - slope * mx
    resid = [b - (intercept + slope * a) for a, b in pairs]
    s2 = sum(r * r for r in resid) / (n - 2)
    se = math.sqrt(s2 / sxx) if sxx > 0 else float("nan")
    tcrit = t_ppf(1 - (1 - ci_level) / 2, n - 2)
    return {"slope": slope, "intercept": intercept, "se_slope": se,
            "ci_slope": [slope - tcrit * se, slope + tcrit * se],
            "ci_level": ci_level}


def ols_regression(X, y, names, ci_level=0.95):
    """多元线性回归（含截距）。X: list of rows（数值），y: list。"""
    n = len(y)
    p = len(names)
    if n <= p + 1:
        return {"method": "OLS", "ok": False, "note": "样本量不足以估计 %d 个参数" % (p + 1)}
    rows = [[1.0] + [float(v) for v in r] for r in X]
    yy = [float(v) for v in y]
    if _np is None:
        return {"method": "OLS", "ok": False, "note": "numpy 不可用，跳过多元回归"}
    A = _np.array(rows, dtype=float)
    b = _np.array(yy, dtype=float)
    try:
        beta, *_ = _np.linalg.lstsq(A, b, rcond=None)
        resid = b - A @ beta
        rss = float(resid @ resid)
        tss = float(((b - b.mean()) ** 2).sum())
        r2 = 1 - rss / tss if tss > 0 else float("nan")
        df_resid = n - (p + 1)
        adj = 1 - (1 - r2) * (n - 1) / df_resid if df_resid > 0 else float("nan")
        sigma2 = rss / df_resid
        XtX_inv = _np.linalg.pinv(A.T @ A)
        se = _np.sqrt(_np.maximum(_np.diag(XtX_inv) * sigma2, 0))
        tvals = []
        for bi, si in zip(beta, se):
            if si > 0:
                tvals.append(float(bi) / float(si))
            else:
                tvals.append(float("inf") if bi > 0 else (float("-inf") if bi < 0 else 0.0))
        tvals = _np.array(tvals, dtype=float)
        pvals = [t_two_sided_p(float(t), df_resid) if abs(float(t)) != float("inf") else (0.0 if float(t) > 0 else 1.0)
                 for t in tvals]
        tcrit = t_ppf(1 - (1 - ci_level) / 2, df_resid)
        coefs = []
        for i, nm in enumerate(["intercept"] + list(names)):
            coefs.append({"term": nm, "estimate": float(beta[i]), "se": float(se[i]),
                          "t": float(tvals[i]), "p": float(pvals[i]),
                          "ci95": [float(beta[i] - tcrit * se[i]),
                                   float(beta[i] + tcrit * se[i])]})
        if sigma2 > 0 and p > 0:
            f = ((tss - rss) / p) / sigma2
        else:
            f = float("inf") if tss > rss else float("nan")
        fp = f_sf(f, p, df_resid) if f == f else None
        # 标准化系数（仅连续自变量）：beta_j * SD(x_j) / SD(y)。
        # 注意 rows 每行是 [1.0, x1, ..., xp]，因此第 j 个预测变量在 rows 的 j+1 列。
        std_coefs = {}
        sd_y = sd(yy)
        for j, nm in enumerate(names):
            col = [float(r[j + 1]) for r in rows]
            sc = sd(col)
            if sc and sd_y:
                std_coefs[nm] = float(beta[j + 1]) * sc / sd_y
        for cf in coefs:
            if cf["term"] in std_coefs:
                cf["std_beta"] = std_coefs[cf["term"]]
        # 残差诊断
        res_list = [float(v) for v in resid]
        rn = normality_test(res_list)
        # Breusch-Pagan LM：辅助回归 e² ~ X + 截距，LM = n * R²_aux ~ chi2(p)。
        # 直接算一次，不再递归调用 ols_regression（旧版会递归到 RecursionError，慢且脆弱）。
        bp = None
        try:
            e2 = resid ** 2
            if float(e2.mean()) > 0:
                b2, *_ = _np.linalg.lstsq(A, e2, rcond=None)
                r2_aux = 1.0 - float(((e2 - A @ b2) ** 2).sum()) / float(((e2 - e2.mean()) ** 2).sum())
                r2_aux = max(0.0, min(1.0, r2_aux))
                lm = float(n) * r2_aux
                bp = {"lm": lm, "df": p, "p": chi2_sf(lm, p), "r2_aux": r2_aux,
                      "method": "Breusch-Pagan LM (n*R², aux: e² ~ X)",
                      "note": "H0: 同方差；p<0.05 提示异方差"}
        except Exception:
            bp = None
        # 多重共线性：VIF（每个预测变量对其余预测变量的 R²）与相关矩阵条件数。
        vif = {}
        try:
            Xp = A[:, 1:]
            for j, nm in enumerate(names):
                if p == 1:
                    vif[nm] = 1.0
                    continue
                others = _np.delete(Xp, j, axis=1)
                Ao = _np.column_stack([_np.ones(n), others])
                bj, *_ = _np.linalg.lstsq(Ao, Xp[:, j], rcond=None)
                res_j = Xp[:, j] - Ao @ bj
                ss_tot = float(((Xp[:, j] - Xp[:, j].mean()) ** 2).sum())
                r2_j = 1.0 - float((res_j ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0
                vif[nm] = float(1.0 / (1.0 - r2_j)) if r2_j < 1.0 - 1e-12 else float("inf")
        except Exception:
            vif = {}
        cond_num = None
        try:
            if p >= 2:
                corr = _np.corrcoef(A[:, 1:], rowvar=False)
                cond_num = float(_np.linalg.cond(corr))
            elif p == 1:
                cond_num = 1.0
        except Exception:
            cond_num = None
        # Durbin-Watson（残差一阶自相关；横断面数据只作诊断提醒）。
        try:
            dw = float((_np.diff(resid) ** 2).sum() / rss) if rss > 0 else None
        except Exception:
            dw = None
        f2 = float(r2 / (1.0 - r2)) if r2 < 1.0 else None
        vif_vals = [v for v in vif.values() if v == v]
        return {"method": "OLS 多元线性回归（含截距）", "ok": True,
                "n": n, "k_predictors": p, "df_resid": df_resid,
                "r2": r2, "adj_r2": adj, "f": f, "f_p": fp,
                "rmse": math.sqrt(rss / n), "rss": rss,
                "coefficients": coefs, "standardized_coefs": std_coefs,
                "residual_normality": rn,
                "breusch_pagan": bp,
                "vif": vif, "max_vif": max(vif_vals) if vif_vals else None,
                "condition_number_corr": cond_num,
                "durbin_watson": dw,
                "cohen_f2": f2,
                "effect_size": {"cohen_f2": f2,
                                "note": "R² 为解释方差比例；f²=R²/(1−R²)（0.02 小 / 0.15 中 / 0.35 大）"},
                "note": "线性回归假设：线性、独立、残差同方差与近似正态、无强多重共线性"}
    except Exception as e:
        return {"method": "OLS", "ok": False, "note": "回归失败: %s" % e}


# --------------------------------------------------------------------------
# 解释辅助
# --------------------------------------------------------------------------
def magnitude_label(value, kind="d"):
    if value is None or value != value:
        return "无法判断"
    v = abs(value)
    if kind == "d":
        return "可忽略(<0.2)" if v < 0.2 else ("小(0.2-0.5)" if v < 0.5 else
                                               ("中(0.5-0.8)" if v < 0.8 else "大(>=0.8)"))
    if kind == "eta2":
        return "可忽略(<0.01)" if v < 0.01 else ("小(0.01-0.06)" if v < 0.06 else
                                                   ("中(0.06-0.14)" if v < 0.14 else "大(>=0.14)"))
    if kind == "r":
        return "可忽略(<0.1)" if v < 0.1 else ("小(0.1-0.3)" if v < 0.3 else
                                                ("中(0.3-0.5)" if v < 0.5 else "大(>=0.5)"))
    if kind == "v":
        return "可忽略(<0.1)" if v < 0.1 else ("小(0.1-0.3)" if v < 0.3 else
                                                ("中(0.3-0.5)" if v < 0.5 else "大(>=0.5)"))
    return ""


def fmt_p(p):
    if p is None:
        return "NA"
    if p != p:
        return "NA"
    if p < 1e-4:
        return "%.3g" % p
    return "%.4f" % p
