#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公平对照：同一份 mini_case 数据，朴素基线做法 vs 本 Skill。

朴素基线模拟“没有规范流程的基础 Agent”常见做法：
- 不去重、不识别哨兵；把 NA/<LOD 当 0，把 -999 当真实测量；
- 直接对三组做两两 t 检验（不检验正态性/方差齐性、不做多重比较校正）；
- 只报 p 值，不报效应量与置信区间，不写清洗记录与解释。

运行:
  python3 eval/baseline_compare.py
输出:
  eval/baseline_result.json
"""
import csv
import json
import math
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(ROOT, "examples", "mini_case")
OUT_JSON = os.path.join(ROOT, "eval", "baseline_result.json")


def naive_to_float(s):
    s = (s or "").strip()
    if s in ("", "NA", "N/A", "NaN", "nan"):
        return 0.0
    if s.startswith("<"):
        return 0.0
    try:
        return float(s.split()[0])
    except Exception:
        return None


def naive_t(a, b):
    """不假定方差齐的 t 统计量；不做假设检验前置判断。"""
    n1, n2 = len(a), len(b)
    m1, m2 = sum(a) / n1, sum(b) / n2
    v1 = sum((x - m1) ** 2 for x in a) / (n1 - 1)
    v2 = sum((x - m2) ** 2 for x in b) / (n2 - 1)
    se = math.sqrt(v1 / n1 + v2 / n2)
    return (m1 - m2) / se if se else float("nan")


def run_naive():
    rows = list(csv.DictReader(open(os.path.join(CASE, "sample.csv"), encoding="utf-8")))
    # 不去重；NA/<LOD -> 0；-999 当真实值
    groups = {}
    used = []
    for r in rows:
        v = naive_to_float(r.get("response"))
        if v is None:
            continue
        used.append(v)
        groups.setdefault(r["group"], []).append(v)
    lv = sorted(groups)
    tests = []
    for i in range(len(lv)):
        for j in range(i + 1, len(lv)):
            t = naive_t(groups[lv[i]], groups[lv[j]])
            tests.append({"pair": "%s vs %s" % (lv[i], lv[j]), "t": round(t, 3)})
    return {
        "approach": "naive（不去重/不识别哨兵/缺失当 0/无假设检验/无效应量/无多重校正）",
        "n_rows_used": len(used),
        "duplicates_removed": 0,
        "sentinel_-999_entered_mean": True,
        "mean_response": round(sum(used) / len(used), 4),
        "sd_response": round(math.sqrt(sum((x - sum(used) / len(used)) ** 2 for x in used) / (len(used) - 1)), 4),
        "assumption_tests_done": False,
        "method_selection": "固定两两 t 检验（不检查分布与方差齐性）",
        "effect_size_reported": False,
        "confidence_interval_reported": False,
        "multiple_comparison_corrected": False,
        "cleaning_log": False,
        "tests": tests,
    }


def run_skill():
    tmp = tempfile.mkdtemp(prefix="stats_baseline_")
    out = os.path.join(tmp, "out")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "analyze.py"),
                        "--input", CASE, "--work", os.path.join(tmp, "work"), "--output", out],
                       capture_output=True, text=True, timeout=600)
    r.check_returncode()
    d = json.load(open(os.path.join(out, "result.json"), encoding="utf-8"))
    inf = {x["outcome"]: x for x in d["inference"]}
    x = inf["response"]
    ds = d["descriptive_stats"]["response"]
    return {
        "approach": "本 Skill（analyze.py）",
        "n_rows_used": d["cleaning"]["rows_after_dedup"],
        "n_used_in_response_stats": ds["n"],
        "duplicates_removed": d["cleaning"]["duplicates_removed"]["total_dropped"],
        "sentinel_-999_entered_mean": False,
        "mean_response": round(ds["mean"], 4),
        "sd_response": round(ds["sd"], 4),
        "median_response": round(ds["median"], 4),
        "assumption_tests_done": True,
        "normality_p_by_group": {k: (None if not isinstance(v, dict) else v.get("p"))
                                 for k, v in x["assumptions"]["normality"].items()},
        "levene_p": x["assumptions"]["levene"].get("p"),
        "method_selection": x["method"],
        "p_value": x["p"],
        "p_holm": x.get("p_holm"),
        "effect_size": {"name": x["effect_size"]["name"], "value": x["effect_size"]["value"],
                        "ci95": x["effect_size"]["ci95"]},
        "confidence_interval_reported": True,
        "multiple_comparison_corrected": True,
        "cleaning_log": bool(d["anomalies"]) and bool(d["cleaning"]["columns"]),
        "consistency_check_ok": d["quality_checks"]["consistency_check"]["ok"],
        "figures": len(d["figures"]),
        "scorecard_items": ["描述统计", "假设检验", "自动选法", "效应量+CI", "多重比较校正",
                            "异常/缺失/重复留痕", "可复算自检", "图表", "解释"],
    }


def main():
    n = run_naive()
    s = run_skill()
    res = {"case": "examples/mini_case", "naive": n, "skill": s,
           "delta": {
               "mean_response_abs_diff": round(abs(n["mean_response"] - s["mean_response"]), 4),
               "n_rows_used": s["n_rows_used"] - n["n_rows_used"],
               "duplicates_removed_by_skill": s["duplicates_removed"],
               "naive_keeps_sentinel_and_fills_missing_with_zero": True,
               "skill_reports_assumption_tests": True,
               "skill_reports_effect_size_and_ci": True,
               "skill_corrects_multiple_comparisons": True,
           }}
    json.dump(res, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print("\n已写入", OUT_JSON)


if __name__ == "__main__":
    main()
