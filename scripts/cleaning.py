#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""表格清洗与类型审计：缺失码、哨兵值、单位、重复、异常值、日期规范化。

原则：
- 不插补、不静默删改；删除重复行与标记异常都逐条留痕。
- 哨兵值（-999 等）不是真实测量，标为 missing 并注明原因。
- 异常值分两级：mild / extreme，保留在主统计里并另做敏感性统计。
- 物理范围规则（字典/QC 规则给的 min/max）之外的值为 invalid，不进主统计。
"""
from __future__ import annotations

import datetime as _dt
import math
import re
import unicodedata

NA_TOKENS = {
    "", "na", "n/a", "n.a.", "nan", "null", "none", "nil", "-", "--", "---", "—", "–",
    "?", "??", "missing", ".", "..", "#n/a", "#na", "not available", "not applicable",
    "未检测", "未测", "缺失", "无", "未检出", "未测量", "空", "bdl", "nd", "n.d.",
    "not measured", "not detected", "below detection", "<lod", "<loq",
}
LOD_PREFIX = ("<lod", "<loq", "<l od", "< l od", "<", "≤lod", "<=lod", "<dl")
SENTINEL_CANDIDATES = [-999.0, -9999.0, -99.0, 9999.0, 99999.0, -1.0, 999.0, -777.0,
                       -888.0, -99999.0, 1e9, -1e9]

UNIT_FACTORS = {
    # (from, to): factor so that value_in_to = value_in_from * factor
    ("mg/l", "ug/l"): 1000.0, ("μg/l", "mg/l"): 0.001, ("mg/l", "μg/l"): 1000.0,
    ("g/l", "mg/l"): 1000.0, ("mg/l", "g/l"): 0.001,
    ("kg", "g"): 1000.0, ("g", "kg"): 0.001, ("g", "mg"): 1000.0, ("mg", "g"): 0.001,
    ("m", "cm"): 100.0, ("cm", "m"): 0.01, ("cm", "mm"): 10.0, ("mm", "cm"): 0.1,
    ("m", "mm"): 1000.0, ("mm", "m"): 0.001,
    ("l", "ml"): 1000.0, ("ml", "l"): 0.001,
    ("%", "ppm"): 10000.0, ("ppm", "%"): 0.0001,
    ("ppm", "mg/l"): 1.0, ("mg/l", "ppm"): 1.0,
    ("kpa", "mpa"): 0.001, ("mpa", "kpa"): 1000.0, ("pa", "kpa"): 0.001, ("kpa", "pa"): 1000.0,
    ("g/cm3", "kg/m3"): 1000.0, ("kg/m3", "g/cm3"): 0.001,
}

DATE_PATTERNS = [
    re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T].*)?$"),
    re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$"),
    re.compile(r"^(\d{4})(\d{2})(\d{2})$"),
]


def _nfkc(s):
    return unicodedata.normalize("NFKC", s)


def extract_unit(name):
    """从列名里抽单位，如 'Concrete compressive strength(MPa)' -> ('...', 'MPa')。"""
    m = re.search(r"[\(\[（【]\s*([^)\]）】]{1,24})\s*[\)\]）】]\s*$", name)
    if m:
        unit = m.group(1).strip()
        # 排除纯中文注释、非单位
        if re.search(r"[A-Za-z%°℃μµ]", unit) and len(unit) <= 20:
            return name[:m.start()].rstrip(), unit
    return name.strip(), None


def to_float(raw):
    """把单元格转成 float；失败返回 None。处理全角、千分位、内嵌单位、百分号。"""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if math.isfinite(raw) else None
    s = _nfkc(str(raw)).strip()
    if not s:
        return None
    s = s.replace("\u2212", "-").replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace("\u00a0", " ")
    # 内嵌单位：取开头的数值部分
    m = re.match(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", s.replace(",", ""))
    if not m:
        return None
    num = m.group(0)
    rest = s[len(m.group(0)):].strip()
    if re.match(r"^[,;]\d", rest):  # 后面的逗号不是单位
        rest = ""
    if rest and not re.match(r"^[A-Za-zµμ%°℃/·\-0-9\.\s]+$", rest):
        return None
    # 拒绝形如 12-34 的文本（除非负号开头）
    if re.match(r"^-\d", rest):
        return None
    try:
        v = float(num)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def split_value_unit(raw):
    """返回 (数值, 单位或 None)。"""
    if raw is None:
        return None, None
    s = _nfkc(str(raw)).strip()
    m = re.match(r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(.*)$", s.replace(",", ""))
    if not m:
        return None, None
    unit = m.group(2).strip() or None
    try:
        return float(m.group(1)), unit
    except Exception:
        return None, None


def parse_date(raw):
    s = str(raw).strip()
    for pat in DATE_PATTERNS:
        m = pat.match(s)
        if m:
            try:
                g = m.groups()
                if len(g[0]) == 4:
                    y, mo, d = int(g[0]), int(g[1]), int(g[2])
                else:
                    mo, d, y = int(g[0]), int(g[1]), int(g[2])
                return _dt.date(y, mo, d).isoformat()
            except Exception:
                return None
    return None


def classify_missing(raw, extra_tokens=()):
    """返回 (None, value) 或 (missing_reason, None)。"""
    if raw is None:
        return "blank", None
    s = str(raw).strip()
    low = s.lower()
    if s == "":
        return "blank", None
    if low.startswith("<") or low.startswith("＜") or low.startswith("≤"):
        return "below_detection:%s" % s, None
    if low in NA_TOKENS or low in {t.lower() for t in extra_tokens}:
        return "missing_token:%s" % s, None
    if low.startswith((">", "＞")) and to_float(low[1:].strip()) is not None:
        return "above_range:%s" % s, to_float(low[1:].strip())
    return None, None


def normalize_key(s):
    return re.sub(r"\s+", " ", _nfkc(str(s)).strip()).lower()


def clean_table(table, hints=None, table_index=0):
    """清洗一张表。table 来自 loader。返回结构化清洗结果。"""
    hints = hints or {}
    header = list(table.get("header") or [])
    rows = table.get("rows") or []
    raw_n = len(rows)
    issues = []
    extra_tokens = set(hints.get("missing_tokens") or [])
    renames = hints.get("renames") or {}
    field_hints = hints.get("fields") or {}
    valid_ranges = hints.get("valid_ranges") or {}

    if not header:
        return {"name": table.get("name"), "source": table.get("path"), "kind": table.get("kind"),
                "raw_n": 0, "clean_n": 0, "header": [], "columns": [], "records": [],
                "duplicates": {"exact": 0, "near": 0, "dropped_indices": []},
                "issues": ["空表或无法解析表头"], "invalid": True}

    # 列名重命名 + 去单位
    clean_header, units = [], []
    for h in header:
        name = renames.get(h, h)
        base, unit = extract_unit(name)
        clean_header.append(base)
        units.append(unit)
    # 去重列名
    seen = {}
    for i, n in enumerate(clean_header):
        if n in seen:
            seen[n] += 1
            clean_header[i] = "%s_%d" % (n, seen[n])
        else:
            seen[n] = 0

    # 逐列解析
    col_info = []
    parsed_cols = {}
    parsed_units = {}
    for ci, cname in enumerate(clean_header):
        unit = units[ci] or (hints.get("units") or {}).get(cname) or (hints.get("units") or {}).get(header[ci])
        fh = field_hints.get(cname) or field_hints.get(header[ci]) or {}
        unit = fh.get("unit") or unit
        raw_vals = [(r[ci] if ci < len(r) else "") for r in rows]
        miss_reasons = {}
        cand_numeric, numeric_count, date_count, nonempty = [], 0, 0, 0
        units_seen = {}
        cell_units = [""] * len(raw_vals)
        for ri, v in enumerate(raw_vals):
            reason, special = classify_missing(v, extra_tokens)
            if reason:
                miss_reasons[ri] = reason
                cand_numeric.append(None)
                continue
            if special is not None:
                cand_numeric.append(special)
                continue
            nonempty += 1
            num, u = split_value_unit(v)
            if num is not None:
                numeric_count += 1
                if u:
                    units_seen[u] = units_seen.get(u, 0) + 1
                    cell_units[ri] = u
            if parse_date(v):
                date_count += 1
            cand_numeric.append(num)
        ratio = numeric_count / nonempty if nonempty else 0.0
        date_ratio = date_count / nonempty if nonempty else 0.0
        if date_ratio >= 0.8 and nonempty > 0:
            ctype = "date"
        elif ratio >= 0.8 and nonempty > 0:
            ctype = "numeric"
        elif nonempty == 0:
            ctype = "empty"
        else:
            ctype = "categorical"
        adopted = None
        if (ctype == "numeric" and not unit and len(units_seen) == 1
                and sum(units_seen.values()) == numeric_count and numeric_count > 0):
            # 列名无单位且所有数值单元格都内嵌同一单位：采用该单位并留痕
            adopted = next(iter(units_seen))
            unit = adopted
            issues.append("列 %s 列名未标单位，全部数值单元格内嵌单位 %s，已采用该单位" % (cname, adopted))
        col_info.append({"name": cname, "unit": unit, "type": ctype,
                         "n_nonempty": nonempty, "numeric_ratio": round(ratio, 4),
                         "date_ratio": round(date_ratio, 4),
                         "units_seen": units_seen if ctype == "numeric" else {},
                         "unit_adopted_from_cells": adopted})
        parsed_cols[cname] = cand_numeric if ctype in ("numeric",) else raw_vals
        parsed_units[cname] = cell_units if ctype == "numeric" else [""] * len(raw_vals)

    # 混用/不可换算内嵌单位提示（只针对数值列）
    for cinfo in col_info:
        if cinfo["type"] != "numeric":
            continue
        us = cinfo.get("units_seen") or {}
        if us:
            target = normalize_key(cinfo.get("unit") or "")
            unknown = []
            for u in us:
                uk = normalize_key(u)
                if target and (uk == target or (uk, target) in UNIT_FACTORS):
                    continue
                unknown.append(u)
            if unknown:
                issues.append("列 %s 的单元格内嵌单位 %s 与列单位 %s 不一致或不可自动换算；这些单元格按 unit_mismatch 标为缺失，不参与主统计"
                              % (cinfo["name"], unknown, cinfo.get("unit")))

    # 缺失码与哨兵、范围检查
    records = []
    for ri in range(raw_n):
        rec = {"_row": ri + 1, "_missing": {}, "_flags": {}, "_source_row": rows[ri]}
        records.append(rec)

    unit_conversions = []
    for ci, cinfo in enumerate(col_info):
        cname = cinfo["name"]
        ctype = cinfo["type"]
        fh = field_hints.get(cname) or field_hints.get(header[ci]) or {}
        vrange = valid_ranges.get(cname) or valid_ranges.get(header[ci]) or {}
        if cinfo["unit"] is None and isinstance(fh.get("min"), (int, float)) and isinstance(fh.get("max"), (int, float)):
            vrange = {"min": fh.get("min"), "max": fh.get("max"), **vrange}
        for ri in range(raw_n):
            raw = (rows[ri][ci] if ci < len(rows[ri]) else "")
            rec = records[ri]
            if ctype == "numeric":
                val = parsed_cols[cname][ri]
                reason = None
                if val is None:
                    reason = None
                    # 区分是缺失码还是无法解析
                    r0, _ = classify_missing(raw, extra_tokens)
                    if r0:
                        reason = r0
                    else:
                        num, u = split_value_unit(raw)
                        reason = "unparseable_numeric:%s" % str(raw)[:40]
                    rec[cname] = None
                    rec["_missing"][cname] = reason
                    continue
                # 单元格内嵌单位：与列单位一致则通过；可换算则换算；否则标缺失
                cell_u = (parsed_units.get(cname) or [""] * raw_n)[ri]
                colunit = cinfo.get("unit")
                if cell_u and not colunit:
                    rec[cname] = None
                    rec["_missing"][cname] = "unit_unknown:%s" % str(raw)[:40]
                    continue
                if cell_u and colunit and normalize_key(cell_u) != normalize_key(colunit):
                    key = (normalize_key(cell_u), normalize_key(colunit))
                    if key in UNIT_FACTORS:
                        fac = UNIT_FACTORS[key]
                        val = val * fac
                        unit_conversions.append({"column": cname, "from": cell_u, "to": colunit,
                                                 "factor": fac, "n": 1, "row": ri + 1,
                                                 "rule": "单元格内嵌单位按 UNIT_FACTORS 可逆换算"})
                    else:
                        rec[cname] = None
                        rec["_missing"][cname] = "unit_mismatch:%s" % str(raw)[:40]
                        continue
                # 字典显式哨兵
                if val in {float(x) for x in (hints.get("sentinels") or []) if str(x).replace(".", "", 1).lstrip("-").isdigit()}:
                    rec[cname] = None
                    rec["_missing"][cname] = "sentinel:%s" % raw
                    continue
                rec[cname] = val
                rec["_flags"].setdefault("candidate_units", {})
            elif ctype == "date":
                d = parse_date(raw)
                if d is None:
                    r0, _ = classify_missing(raw, extra_tokens)
                    rec[cname] = None
                    rec["_missing"][cname] = r0 or "unparseable_date:%s" % str(raw)[:30]
                else:
                    rec[cname] = d
            else:
                r0, _ = classify_missing(raw, extra_tokens)
                if r0:
                    rec[cname] = None
                    rec["_missing"][cname] = r0
                else:
                    rec[cname] = _nfkc(str(raw)).strip()

    # 数值列：哨兵检测、单位换算、范围、异常值
    outliers = {}
    for ci, cinfo in enumerate(col_info):
        cname = cinfo["name"]
        if cinfo["type"] != "numeric":
            continue
        vals = [rec[cname] for rec in records if isinstance(rec[cname], (int, float)) and rec[cname] is not None]
        if not vals:
            continue
        # 哨兵值检测（列级）
        sorted_v = sorted(vals)
        q1 = sorted_v[int(0.25 * (len(sorted_v) - 1))]
        q3 = sorted_v[int(0.75 * (len(sorted_v) - 1))]
        iqr = q3 - q1
        sentinel_hits = {}
        for s in SENTINEL_CANDIDATES:
            cnt = sum(1 for v in vals if v == s)
            if cnt == 0:
                continue
            extreme = (iqr > 0 and (s < q1 - 6 * iqr or s > q3 + 6 * iqr)) or cnt >= 3
            if s == -1.0 and q1 < 0:
                extreme = False
            if extreme:
                sentinel_hits[s] = cnt
        if sentinel_hits:
            for rec in records:
                v = rec.get(cname)
                if isinstance(v, (int, float)) and v in sentinel_hits:
                    rec[cname] = None
                    rec["_missing"][cname] = "sentinel:%s" % _fmt(v)
        # 列级单位换算：字典指定目标单位与列名单位不同、且单元格内无内嵌单位时整列换算
        hint_unit = (hints.get("units") or {}).get(cname)
        header_unit = cinfo.get("unit")
        if hint_unit and header_unit and not cinfo.get("units_seen") \
                and normalize_key(hint_unit) != normalize_key(header_unit):
            key = (normalize_key(header_unit), normalize_key(hint_unit))
            if key in UNIT_FACTORS:
                fac = UNIT_FACTORS[key]
                n_conv = 0
                for rec in records:
                    v = rec.get(cname)
                    if isinstance(v, (int, float)):
                        rec[cname] = v * fac
                        n_conv += 1
                unit_conversions.append({"column": cname, "from": header_unit,
                                        "to": hint_unit, "factor": fac, "n": n_conv,
                                        "rule": "字典目标单位 vs 列名单位，UNIT_FACTORS 可逆换算"})
                cinfo["unit"] = hint_unit
                cinfo["unit_converted_from"] = header_unit
            else:
                issues.append("列 %s 的列名单位 %s 与字典目标单位 %s 不可自动换算，保留原值并标记"
                              % (cname, header_unit, hint_unit))
        # 范围规则（QC/字典）
        if vrange:
            lo, hi = vrange.get("min"), vrange.get("max")
            lo = lo if isinstance(lo, (int, float)) else None
            hi = hi if isinstance(hi, (int, float)) else None
            if lo is not None or hi is not None:
                bad = 0
                for rec in records:
                    v = rec.get(cname)
                    if isinstance(v, (int, float)):
                        if (lo is not None and v < lo) or (hi is not None and v > hi):
                            rec["_flags"].setdefault("out_of_range", {})[cname] = v
                            rec[cname] = None
                            rec["_missing"][cname] = "invalid_out_of_range(%s,%s):%s" % (lo, hi, _fmt(v))
                            bad += 1
                cinfo["out_of_range"] = bad
        # 异常值（仅对剩余值）
        vals = [rec[cname] for rec in records if isinstance(rec.get(cname), (int, float))]
        n = len(vals)
        if n >= 8:
            s = sorted(vals)
            def _q(p):
                h = (n - 1) * p
                lo_i, hi_i = int(math.floor(h)), int(math.ceil(h))
                return s[lo_i] if lo_i == hi_i else s[lo_i] + (h - lo_i) * (s[hi_i] - s[lo_i])
            q1, q3 = _q(0.25), _q(0.75)
            iqr = q3 - q1
            med = _q(0.5)
            mad = _q(0.5) if False else None
            abs_dev = sorted(abs(v - med) for v in vals)
            mad = abs_dev[int(0.5 * (n - 1))] if n % 2 else (
                abs_dev[n // 2 - 1] + abs_dev[n // 2]) / 2.0
            mild = 0
            for rec in records:
                v = rec.get(cname)
                if not isinstance(v, (int, float)):
                    continue
                tag = None
                if iqr > 0:
                    if v < q1 - 3.0 * iqr or v > q3 + 3.0 * iqr:
                        tag = "extreme"
                    elif v < q1 - 1.5 * iqr or v > q3 + 1.5 * iqr:
                        tag = "mild"
                if tag is None and mad > 0:
                    mz = 0.6745 * abs(v - med) / mad
                    if mz > 3.5:
                        tag = tag or "mild"
                if tag:
                    rec["_flags"].setdefault("outliers", {})[cname] = tag
                    mild += 1
            outliers[cname] = {"n_flagged": mild, "q1": q1, "q3": q3, "iqr": iqr,
                               "fence_mild": [q1 - 1.5 * iqr, q3 + 1.5 * iqr],
                               "fence_extreme": [q1 - 3.0 * iqr, q3 + 3.0 * iqr],
                               "mad": mad, "method": "IQR(1.5/3.0) + 修正z(MAD)>3.5"}

    # 重复行：精确重复 + 近重复（大小写/空白归一后）。
    # v3 口径（回到题面要求）：主分析默认去重（精确+归一化近重复），逐条记录 row -> kept row；
    # 原始完整快照仍保留在 records_full，并在 analyze.py 的 duplicate_sensitivity 中
    # 给出“把重复行纳入”的敏感性对照。存在唯一记录 ID 时则在 policy 中单独标明。
    ID_NAME_RE = re.compile(
        r"(?:^|[_\-\s])(id|identifier|sample[_\-\s]?id|record[_\-\s]?id|subject[_\-\s]?id|"
        r"patient[_\-\s]?id|participant[_\-\s]?id|编号|序号|样本编号|样本号)(?:$|[_\-\s])",
        re.IGNORECASE)
    id_col = None
    for _h in clean_header:
        if ID_NAME_RE.search(str(_h)):
            _vals = [r.get(_h) for r in records if r.get(_h) is not None]
            if _vals and len(set(map(str, _vals))) / float(len(_vals)) >= 0.5:
                id_col = _h
                break

    def row_key(rec, normalize=False):
        parts = []
        for h in clean_header:
            v = rec.get(h)
            if v is None:
                parts.append("<NA>")
            elif isinstance(v, float):
                parts.append(repr(round(v, 10)))
            elif normalize and isinstance(v, str):
                parts.append(normalize_key(v))
            else:
                parts.append(str(v))
        return tuple(parts)

    seen_exact, seen_norm = {}, {}
    flagged = set()
    dup_log = []
    for ri, rec in enumerate(records):
        k1 = row_key(rec, normalize=False)
        k2 = row_key(rec, normalize=True)
        if k1 in seen_exact:
            flagged.add(ri)
            dup_log.append({"row": ri + 1, "duplicate_of": seen_exact[k1] + 1, "type": "exact"})
        elif k2 in seen_norm:
            flagged.add(ri)
            dup_log.append({"row": ri + 1, "duplicate_of": seen_norm[k2] + 1, "type": "near"})
        else:
            seen_exact[k1] = ri
            seen_norm.setdefault(k2, ri)
    auto_drop = True
    dropped = flagged
    cleaned = [rec for ri, rec in enumerate(records) if ri not in dropped]
    cleaned_dedup = [rec for ri, rec in enumerate(records) if ri not in flagged]
    for _d in dup_log:
        _d["action"] = "dropped_id_based" if id_col is not None else "dropped_exact_or_near"

    # 列级汇总
    for ci, cinfo in enumerate(col_info):
        cname = cinfo["name"]
        miss_counter = {}
        n_miss = 0
        for rec in cleaned:
            if rec.get(cname) is None:
                n_miss += 1
                r = rec["_missing"].get(cname, "unknown")
                rk = r.split(":")[0]
                miss_counter[rk] = miss_counter.get(rk, 0) + 1
        cinfo["n_missing"] = n_miss
        cinfo["missing_rate"] = round(n_miss / len(cleaned), 4) if cleaned else 0.0
        cinfo["missing_reasons"] = miss_counter
        cinfo["n_outliers"] = outliers.get(cname, {}).get("n_flagged", 0)

    if unit_conversions:
        agg = {}
        for uc in unit_conversions:
            k = (uc["column"], uc["from"], uc["to"], uc["factor"])
            if k not in agg:
                agg[k] = {"column": uc["column"], "from": uc["from"], "to": uc["to"],
                          "factor": uc["factor"], "n": 0, "rule": uc["rule"]}
            agg[k]["n"] += uc["n"]
        unit_conversions = list(agg.values())

    return {"name": table.get("name"), "source": table.get("path"), "kind": table.get("kind"),
            "raw_n": raw_n, "clean_n": len(cleaned), "header": clean_header,
            "columns": col_info, "records": cleaned,
            "duplicates": {"exact": sum(1 for x in dup_log if x["type"] == "exact"),
                           "near": sum(1 for x in dup_log if x["type"] == "near"),
                           "log": dup_log[:50], "total_dropped": len(dropped),
                           "total_flagged": len(flagged), "id_column": id_col,
                           "policy": ("id_based_drop" if id_col is not None else "dedupe_no_id"),
                           "note": ("检测到近乎唯一的记录 ID，按 ID/重复行去重并逐条记录 row -> kept row"
                                    if id_col is not None else
                                    "未发现唯一记录 ID：按题面重复记录规则对完全/归一化近重复行去重（保留首次出现，逐条 row -> kept row）；原始完整数据仍在 records_full，另有 duplicate_sensitivity 含重复敏感性对照")},
            "outliers": outliers, "unit_conversions": unit_conversions,
            "issues": issues, "invalid": False,
            "records_full": records, "records_dedup": cleaned_dedup}


def _fmt(v):
    return ("%g" % v) if isinstance(v, float) else str(v)
