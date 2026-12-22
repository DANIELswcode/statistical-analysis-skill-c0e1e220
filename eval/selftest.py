#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自测：在示例 mini_case 上跑完整流程并断言关键行为。

运行:
  python3 eval/selftest.py
退出码 0 表示全部断言通过。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(ROOT, "examples", "mini_case")
SCRIPT = os.path.join(ROOT, "scripts", "analyze.py")

FAILS = []


def check(cond, msg):
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def main():
    tmp = tempfile.mkdtemp(prefix="stats_selftest_")
    out = os.path.join(tmp, "out")
    work = os.path.join(tmp, "work")
    r = subprocess.run([sys.executable, SCRIPT, "--input", CASE, "--work", work, "--output", out],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        raise SystemExit("analyze.py 运行失败")
    d = json.load(open(os.path.join(out, "result.json"), encoding="utf-8"))
    c = d["cleaning"]
    cols = {x["name"]: x for x in c["columns"]}

    print("[1] 清洗与缺失/异常/重复")
    check(d["status"] == "success", "status == success")
    check(d["case_id"] == "mini-case-stats-001", "保留 case_id")
    check(c["raw_rows"] == 62 and c["rows_after_dedup"] == 60, "62 行原始 -> 60 行（删除 2 行重复）")
    check(c["duplicates_removed"]["total_dropped"] == 2, "重复行 = 2")
    check(c["no_imputation"] is True, "声明不插补")
    check(cols["conc"]["n_missing"] == 1 and "unit_mismatch" in cols["conc"]["missing_reasons"],
          "conc 的单位错配单元格标为 unit_mismatch 缺失")
    rr = cols["response"]["missing_reasons"]
    check(rr.get("missing_token") == 1, "response: NA -> missing_token")
    check(rr.get("sentinel") == 1, "response: -999 -> sentinel 缺失（不是真实值）")
    check(rr.get("below_detection") == 1, "response: <LOD -> below_detection")
    check(rr.get("unit_unknown") == 1, "response: '12.1 tox' -> unit_unknown 缺失")
    check(cols["conc"]["unit"] == "mg/L", "从列名括号提取单位 mg/L")
    check(cols["group"]["type"] == "categorical", "group 识别为分类变量")
    check(cols["collection_date"]["type"] == "date", "日期列识别为 date 类型")

    print("[2] 描述统计")
    ds = d["descriptive_stats"]
    check(ds["response"]["n"] == 56, "response 有效 n = 56（62-2重复-4缺失）")
    check("sensitivity_excl_outliers" in ds["response"], "对含异常值的列给出剔除后的敏感性统计")
    check(any(a["type"] == "statistical_outliers" for a in d["anomalies"]), "异常值写入 anomalies")

    print("[3] 假设检验与自动选法")
    inf = {x["outcome"]: x for x in d["inference"]}
    check(len(inf) == 2, "两个数值结局均做了分组比较")
    x = inf["response"]
    check("normality" in x["assumptions"] and "levene" in x["assumptions"],
          "先做正态性（各组）与 Levene 方差齐性检验")
    check("Kruskal-Wallis" in x["method"] and "Dunn" in x["method"],
          "非正态/方差不齐时自动改用 Kruskal-Wallis + Dunn(Holm)")
    check(x["p"] is not None and x["p"] < 0.05, "response 组间差异显著（p<0.05）")
    check(x["p_holm"] is not None and x["p_holm"] < 0.05, "Holm 校正后仍显著")
    check(x["effect_size"]["name"] in ("epsilon_squared", "eta_squared"), "给出与设计匹配的效应量")
    check(x["effect_size"]["ci95"] and x["effect_size"]["ci95"][0] is not None, "效应量带 95% 置信区间")
    check(x.get("posthoc") and len(x["posthoc"]["pairs"]) >= 3, "三组比较给出事后两两比较")
    check(x.get("sensitivity_excluding_outliers") is not None, "给出剔除异常值后的敏感性检验")
    check("不显著不等于" in inf["conc"]["conclusion"] or "拒绝 H0" in inf["conc"]["conclusion"],
          "结论措辞区分显著/不显著，不夸大")

    print("[4] 多重比较、输出契约与可核验")
    mc = d["multiple_comparison"]
    check(mc["m"] == 2 and "Holm" in mc["correction"], "对主检验族做 Holm 校正并记录")
    oc = d.get("output_contract_fields") or {}
    check(all(k in oc for k in ("cleaned_data", "descriptive_statistics", "group_comparison",
                               "effect_sizes", "confidence_intervals", "interpretation",
                               "reproducibility")), "output_contract 所有字段回填")
    check(all(k in d for k in oc.keys()), "契约字段同时出现在 result.json 顶层")
    check(d["quality_checks"]["consistency_check"]["ok"] is True, "一致性自检通过（从 CSV 复算）")
    for f in ("cleaned_sample.csv", "report.md", "run_log.json", "data_dictionary.json", "stats_tables.json"):
        check(os.path.exists(os.path.join(out, f)), "产物存在: " + f)
    check(len(d["figures"]) >= 3, "生成箱线图/直方图等图表")
    check(all(os.path.exists(os.path.join(out, f["file"])) for f in d["figures"]), "图表文件真实存在")
    rep = open(os.path.join(out, "report.md"), encoding="utf-8").read()
    check("统计假设与检验选择" in rep and "一致性自检" in rep, "report.md 含方法与自检章节")

    print("[5] 数据库分支（SQLite 独立输入）")
    # 同样的数据现场写入 SQLite（包内不携带二进制文件），验证 sqlite 读取路径
    import csv
    import sqlite3
    case_db = os.path.join(tmp, "case_db")
    os.makedirs(case_db)
    shutil.copy(os.path.join(CASE, "case.json"), case_db)
    rows = list(csv.reader(open(os.path.join(CASE, "sample.csv"), encoding="utf-8")))
    dbp = os.path.join(case_db, "sample.db")
    con = sqlite3.connect(dbp)
    con.execute("CREATE TABLE measurements(%s)" % ", ".join(
        '"%s" TEXT' % h for h in rows[0]))
    con.executemany("INSERT INTO measurements VALUES (%s)" % ",".join("?" * len(rows[0])), rows[1:])
    con.commit()
    con.close()
    out2 = os.path.join(tmp, "out2")
    r2 = subprocess.run([sys.executable, SCRIPT, "--input", case_db, "--work", os.path.join(tmp, "w2"),
                         "--output", out2], capture_output=True, text=True, timeout=600)
    check(r2.returncode == 0, "仅 SQLite 输入时脚本正常退出")
    if r2.returncode == 0:
        d2 = json.load(open(os.path.join(out2, "result.json"), encoding="utf-8"))
        check(d2["status"] == "success", "SQLite 输入 status=success")
        check(d2.get("database_audit") is not None, "输出 database_audit（表、行数、执行过的 SQL）")
        check(d2["cleaning"]["rows_after_dedup"] > 0, "SQLite 表读出行数 > 0")

    shutil.rmtree(tmp, ignore_errors=True)
    print()
    if FAILS:
        print("自测未通过：%d 项失败" % len(FAILS))
        for f in FAILS:
            print("  -", f)
        raise SystemExit(1)
    print("自测全部通过")


if __name__ == "__main__":
    main()
