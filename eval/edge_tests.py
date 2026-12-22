#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""边界/鲁棒性测试：零方差、极小分组、重度缺失、无 ID 重复、列表型 output_contract。

运行: python3 eval/edge_tests.py
全部通过时退出码 0。本文件属于 Skill 的可复用测试资源，不是正式案例结果。
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "analyze.py")
FAILS = []


def check(cond, msg):
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def run_case(base, name, csv_text, case, timeout=300, task_md=None):
    d = os.path.join(base, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "data.csv"), "w", encoding="utf-8") as f:
        f.write(csv_text)
    with open(os.path.join(d, "case.json"), "w", encoding="utf-8") as f:
        json.dump(case, f, ensure_ascii=False, indent=1)
    if task_md is not None:
        with open(os.path.join(d, "task.md"), "w", encoding="utf-8") as f:
            f.write(task_md)
    out = os.path.join(base, name + "_out")
    work = os.path.join(base, name + "_work")
    r = subprocess.run([sys.executable, SCRIPT, "--input", d, "--work", work, "--output", out],
                       capture_output=True, text=True, timeout=timeout)
    res = None
    if os.path.exists(os.path.join(out, "result.json")):
        res = json.load(open(os.path.join(out, "result.json"), encoding="utf-8"))
    return r, res, out


def main():
    base = tempfile.mkdtemp(prefix="stats_edges_")
    print("tmp =", base)

    print("[1] 零方差 / 常量列")
    csv_const = "group,value\n" + "".join("A,1\n" for _ in range(4)) + "".join("B,1\n" for _ in range(4)) + "".join("C,1\n" for _ in range(4))
    r, d, out = run_case(base, "const", csv_const, {"case_id": "edge-const", "group_column": "group",
                            "output_contract": ["descriptive_statistics", "group_comparison", "interpretation"]})
    check(r.returncode == 0 and d is not None, "常量列不崩溃，仍写出 result.json")
    check(d and d.get("status") in ("success", "partial", "failed"), "状态可读")
    if d:
        check(d.get("case_id") == "edge-const", "case_id 保留")
        check(len(d.get("descriptive_stats", {})) > 0 and d["descriptive_stats"]["value"]["sd"] == 0, "SD=0 如实报告")

    print("[2] 极小样本（各组 n=2）")
    csv_tiny = "group,value\n" + "".join("A,%d\n" % v for v in (1, 2)) + "".join("B,%d\n" % v for v in (3, 4)) + "".join("C,%d\n" % v for v in (5, 6))
    r, d, out = run_case(base, "tiny", csv_tiny, {"case_id": "edge-tiny", "group_column": "group"})
    check(r.returncode == 0 and d is not None, "极小样本不崩溃")
    if d:
        check(d.get("status") in ("success", "partial"), "极小样本状态为 success/partial")
        check("uncertainty" in d and len(d["uncertainty"]) > 0, "给出不确定性/样本量不足警告")

    print("[3] 重度缺失（>50%）")
    rows = ["id,group,value"] + ["a%d,A,NA" % i if i < 10 else "a%d,A,%d" % (i, i) for i in range(12)]
    rows += ["b%d,B,NA" % i if i % 2 == 0 else "b%d,B,%d" % (i, i) for i in range(12)]
    csv_miss = "\n".join(rows) + "\n"
    r, d, out = run_case(base, "mis", csv_miss, {"case_id": "edge-miss", "group_column": "group"})
    check(r.returncode == 0 and d is not None, "重度缺失不崩溃")
    if d:
        u = " ".join(str(x) for x in d.get("uncertainty") or [])
        check("缺失" in u and ("50" in u or "不稳定" in u), "缺失率>=50% 写入 uncertainty")
        _vcol = next((c for c in d["cleaning"]["columns"] if c["name"] == "value"), {})
        check(_vcol.get("n_missing", 0) > 0, "缺失逐列计数")

    print("[4] 无 ID 的精确重复：v3 主分析去重 + 含重复敏感性")
    csv_dup = "group,value\nA,1\nA,2\nB,3\nB,4\nA,1\nB,3\n"
    r, d, out = run_case(base, "dup", csv_dup, {"case_id": "edge-dup", "group_column": "group"})
    check(r.returncode == 0 and d is not None, "无 ID 重复不崩溃")
    if d:
        c = d["cleaning"]
        check(c["raw_rows"] == 6 and c["rows_used_primary"] == 4, "无 ID 时主分析按重复规则去重为 4 行")
        check(c["duplicates_removed"].get("total_dropped", 0) == 2 and c["duplicates_removed"].get("policy") == "dedupe_no_id",
              "删除 2 条重复且 policy=dedupe_no_id")
        ds = d.get("duplicate_sensitivity") or {}
        check(ds.get("primary_rows") == 4 and ds.get("alternative_rows") == 6
              and ds.get("alternative_includes_duplicates") is True, "含重复敏感性 n=6")

    print("[5] 列表型 output_contract 与新顶层块映射")
    contract = ["cleaned_data", "descriptive_statistics", "group_comparison", "effect_sizes",
                "confidence_intervals", "interpretation", "reproducibility", "data_dictionary",
                "change_record", "sources", "sample_size", "p_value", "anomalies", "limitations"]
    r, d, out = run_case(base, "contract", csv_dup,
                         {"case_id": "edge-contract", "group_column": "group", "output_contract": contract})
    check(r.returncode == 0 and d is not None, "列表型契约不崩溃")
    if d:
        check(all(k in d.get("output_contract_fields", {}) for k in contract), "列表型契约所有字段回填")
        check(all(k in d for k in contract), "契约字段同时出现在顶层")
        mp = d.get("output_contract_mapping", {})
        check(mp.get("group_comparison", {}).get("mapped_to") == "inference", "group_comparison -> inference")
        check(mp.get("reproducibility", {}).get("mapped_to") == "reproducibility", "reproducibility -> reproducibility（不被 ci 误匹配）")
        check(all(k in d for k in ("sources", "change_record", "limitations", "reproducibility", "test_summary", "sample_summary")),
              "顶层 sources/change_record/limitations/reproducibility/test_summary/sample_summary 存在")
        for k in ("n", "mean", "sd", "median", "p_value", "effect_size", "effect_size_name",
                  "ci_lower", "ci_upper", "test", "conclusion", "primary_result", "qa",
                  "human_review", "contract", "contract_status"):
            check(k in d, "顶层兼容/核验字段存在: " + k)
        check(d.get("primary_result") is not None and d.get("p_value") is not None, "primary_result/p_value 有真实值")
        check(d.get("contract", {}).get("status") in ("complete", "partial"), "contract 核验块有状态")

    print("[5b] task.md 中 JSON Schema 契约 + 顶层标量别名")
    schema = {"type": "object",
              "required": ["case_id", "descriptive_statistics", "p_value", "effect_size",
                           "effect_size_name", "ci_lower", "ci_upper", "test", "conclusion"],
              "properties": {"case_id": {"type": "string"}, "descriptive_statistics": {"type": "object"},
                             "p_value": {"type": "number"}, "effect_size": {"type": "number"},
                             "effect_size_name": {"type": "string"}, "ci_lower": {"type": "number"},
                             "ci_upper": {"type": "number"}, "test": {"type": "string"},
                             "conclusion": {"type": "string"}}}
    task_md = "# Task\n\n## Output contract\n\n```json\n" + json.dumps(schema) + "\n```\n"
    r, d, out = run_case(base, "schema_contract", csv_dup,
                         {"case_id": "edge-schema", "group_column": "group"}, task_md=task_md)
    check(r.returncode == 0 and d is not None, "task.md JSON Schema 契约不崩溃")
    if d:
        oc = d.get("output_contract_fields") or {}
        check(all(k in oc for k in ("case_id", "p_value", "effect_size", "ci_lower", "ci_upper", "test", "conclusion")),
              "task.md JSON Schema 字段被提取并回填")
        check(isinstance(d.get("p_value"), (int, float)) and isinstance(d.get("effect_size"), (int, float)),
              "p_value/effect_size 是标量而非列表")
        check(d.get("ci_lower") is not None and d.get("ci_upper") is not None, "ci_lower/ci_upper 有值")
        check(d.get("primary_result", {}).get("kind") in ("group_comparison", "correlation", "regression"),
              "primary_result 有 kind")
        check("task.md" in " ".join(d.get("contract", {}).get("source", [])), "契约来源记录 task.md")

    print("[6] 无输出契约（case.json 只有 case_id）仍可运行")
    d6 = os.path.join(base, "nooc")
    os.makedirs(d6, exist_ok=True)
    open(os.path.join(d6, "data.csv"), "w", encoding="utf-8").write("x,y\n1,2\n2,4\n3,6\n4,8\n5,10\n")
    json.dump({"case_id": "edge-no-contract"}, open(os.path.join(d6, "case.json"), "w", encoding="utf-8"))
    out6 = os.path.join(base, "nooc_out")
    r = subprocess.run([sys.executable, SCRIPT, "--input", d6, "--work", os.path.join(base, "nooc_work"),
                        "--output", out6], capture_output=True, text=True, timeout=300)
    check(r.returncode == 0 and os.path.exists(os.path.join(out6, "result.json")), "无 output_contract 时仍输出 result.json")
    if r.returncode == 0:
        d = json.load(open(os.path.join(out6, "result.json"), encoding="utf-8"))
        check(d["case_id"] == "edge-no-contract" and "correlations" in d, "保留 case_id 并完成相关分析")
        check(os.path.exists(os.path.join(out6, "report.md")) and os.path.exists(os.path.join(out6, "run_log.json")), "报告与日志存在")

    print("[7] CLI 兼容：--input 文件 + --group/--target + --out")
    d7 = os.path.join(base, "cli_case")
    os.makedirs(d7, exist_ok=True)
    open(os.path.join(d7, "data.csv"), "w", encoding="utf-8").write(csv_dup)
    json.dump({"case_id": "edge-cli", "output_contract": ["p_value", "effect_size"]},
              open(os.path.join(d7, "case.json"), "w", encoding="utf-8"))
    out7 = os.path.join(base, "cli_out")
    r = subprocess.run([sys.executable, SCRIPT, "--input", os.path.join(d7, "data.csv"),
                        "--work", os.path.join(base, "cli_work"), "--out", out7,
                        "--group", "group", "--target", "value"], capture_output=True, text=True, timeout=300)
    check(r.returncode == 0 and os.path.exists(os.path.join(out7, "result.json")),
          "--input 文件 / --out 别名 可用")
    if r.returncode == 0:
        d = json.load(open(os.path.join(out7, "result.json"), encoding="utf-8"))
        check(d.get("primary_outcome") == "value" and d.get("primary_group_column") == "group",
              "--group/--target 控制 primary_result/顶层别名")
        check(isinstance(d.get("p_value"), (int, float)) and isinstance(d.get("effect_size"), (int, float)),
              "顶层 p_value/effect_size 为标量")

    if FAILS:
        print("\n失败 %d 项：" % len(FAILS))
        for f in FAILS:
            print("  -", f)
        raise SystemExit(1)
    print("\n边界测试全部通过")


if __name__ == "__main__":
    main()
