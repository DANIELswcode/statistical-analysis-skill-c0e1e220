#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contract_parse.py — output_contract 归一化与从 task.md / 文档中提取字段。

支持：
- case.json 的 output_contract：plain dict、list[str]、list[dict{key/name/field/id}]、
  JSON Schema（properties/required）、{"fields": ...} / {"required": [...]}。
- task.md / *.md / *.txt / *.yaml：```json 代码块（含 JSON Schema）、Markdown 表、
  “必须字段 / 必填字段 / required fields / 必须包含 / output_contract” 句子与列表。
- 独立 output_contract*.json 文件（可能直接是 schema 而非包在 output_contract 键里）。

提取结果统一为 {字段名: 说明或 None}。不会编造字段：只接受文档中实际出现的名字。
"""
from __future__ import annotations

import json
import re

META_KEYS = {"type", "title", "description", "$schema", "$id", "$comment", "additionalProperties",
             "definitions", "$defs", "schema", "version", "name", "required", "properties",
             "examples", "enum", "default", "format", "minimum", "maximum", "minItems",
             "maxItems", "items", "const"}
CONTRACT_KEY_CANDIDATES = ("output_contract", "outputContract", "result_contract", "resultContract",
                           "contract", "output_fields", "result_fields", "required_fields")
CONTRACT_NAME_HINTS = ("contract", "output_contract", "output-contract", "schema", "required",
                       "契约", "字段要求")
CONTRACT_TEXT_HINTS = ("output_contract", "output contract", "输出契约", "输出字段", "结果契约",
                       "结果字段", "必须字段", "必填字段", "required fields", "required field",
                       "must include", "must contain", "必须包含", "必须包括", "必须输出",
                       "must output", "result.json")


def _desc_of(v):
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return v.get("description") or v.get("desc") or v.get("doc") or v.get("meaning") or ""
    return ""


def _add_list(target, obj):
    """list[str] / list[dict] -> field names."""
    if isinstance(obj, str):
        # a comma-separated sentence: only take identifier-looking tokens
        names = [x.strip().strip("`") for x in re.split(r"[,，、;；|\s]+", obj) if x.strip()]
        for n in names:
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_\-]{1,48}", n) or re.fullmatch(r"[\u4e00-\u9fff]{2,10}", n):
                target.setdefault(n, None)
        return
    if not isinstance(obj, list):
        return
    for item in obj:
        if isinstance(item, str):
            for n in [x.strip().strip("`") for x in re.split(r"[,，、;；]", item) if x.strip()]:
                if n:
                    target.setdefault(n, None)
        elif isinstance(item, dict):
            k = item.get("key") or item.get("name") or item.get("field") or item.get("id") or item.get("output")
            if k:
                target.setdefault(str(k), _desc_of(item) or item.get("requirement"))


def normalize_contract(obj, depth=0):
    """Return a flat {field: description} mapping or None. Never invents names."""
    if depth > 8 or obj is None or isinstance(obj, str):
        return None
    if isinstance(obj, list):
        out = {}
        _add_list(out, obj)
        return out or None
    if not isinstance(obj, dict):
        return None

    # common wrappers
    for key in CONTRACT_KEY_CANDIDATES:
        if key in obj and isinstance(obj[key], (dict, list)):
            got = normalize_contract(obj[key], depth + 1)
            if got:
                return got

    # JSON Schema: properties + required
    props = obj.get("properties")
    if isinstance(props, dict):
        out = {}
        req = obj.get("required") if isinstance(obj.get("required"), list) else []
        for k, v in props.items():
            out[str(k)] = _desc_of(v) or ("required" if k in req else "optional")
        for k in req:
            out.setdefault(str(k), "required")
        return out or None

    # {"fields": [...], "required": [...]} / {"required": [...]} only
    if isinstance(obj.get("fields"), (dict, list)):
        got = normalize_contract(obj["fields"], depth + 1)
        if got:
            return got
    if isinstance(obj.get("required"), list) and all(isinstance(x, str) for x in obj["required"]):
        out = {str(k): None for k in obj["required"]}
        # properties may be absent; optional fields from "optional"/"fields" if present plain
        for key in ("optional", "optional_fields", "fields"):
            if isinstance(obj.get(key), list):
                _add_list(out, obj[key])
        return out or None

    # plain mapping field -> description
    out = {}
    for k, v in obj.items():
        if k in META_KEYS:
            continue
        if isinstance(v, str):
            out[str(k)] = v
        elif isinstance(v, dict):
            out[str(k)] = _desc_of(v) or json.dumps(v, ensure_ascii=False)[:200]
        elif isinstance(v, list):
            out[str(k)] = json.dumps(v, ensure_ascii=False)[:200]
        else:
            out[str(k)] = None
    return out or None


def _looks_like_schema(obj):
    return isinstance(obj, dict) and ("properties" in obj or "required" in obj or "output_contract" in obj
                                     or "fields" in obj)


def _parse_markdown_tables(text, lookback=10):
    """Extract field names from tables near contract-related headings."""
    out = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|\-]+\|", lines[i + 1]):
            # header 的紧邻上面两行（标题）必须明确是契约/字段要求
            prev = [l.strip() for l in lines[max(0, i - 2):i] if l.strip()]
            ctx = " ".join(prev).lower()
            header_cells = [c.strip().strip("`* ") for c in line.strip().strip("|").split("|")]
            fi = None
            for idx, h in enumerate(header_cells):
                hl = h.lower()
                if any(w in hl for w in ("字段", "field", "key", "name", "字段名", "参数", "输出项", "property")):
                    fi = idx
                    break
            table_ctx = ("输出契约", "输出字段", "结果字段", "字段要求", "必须字段", "必填字段",
                         "output contract", "output_contract", "required fields", "required field",
                         "result fields", "result_fields")
            if fi is not None and any(w in ctx for w in table_ctx):
                j = i + 2
                while j < len(lines) and lines[j].strip().startswith("|"):
                    cells = [c.strip().strip("`* ") for c in lines[j].strip().strip("|").split("|")]
                    if len(cells) > fi:
                        cand = cells[fi].strip().strip("`")
                        # take first identifier of a cell like "`p_value`（...）"
                        m = re.match(r"^[`\"']?([A-Za-z_][A-Za-z0-9_\-\.]{1,60}|[\u4e00-\u9fff]{2,12})", cand)
                        if m:
                            name = m.group(1).split(".")[0] if m.group(1).count(".") > 1 else m.group(1)
                            if name.lower() not in ("字段", "field", "key", "name", "字段名", "参数", "输出项"):
                                out.setdefault(name, " | ".join(cells))
                    j += 1
                i = j
                continue
        i += 1
    return out


def parse_contract_from_text(text):
    """Best-effort extraction of contract field names from a document."""
    if not text:
        return None
    out = {}
    GENERIC = {"output_contract", "contract", "fields", "field", "required", "required_fields",
               "result", "result_json", "json", "schema", "note", "notes", "format",
               "description", "type", "example", "examples", "report", "task", "task_md"}
    ALLOWED_WORDS = {"case_id", "status", "sources", "uncertainty", "limitations", "change_record",
                     "change_records", "change_log", "artifacts", "human_review", "human_confirmation",
                     "descriptive_statistics", "effect_sizes", "confidence_intervals", "group_comparison",
                     "cleaned_data", "interpretation", "interpretations", "reproducibility", "p_value",
                     "effect_size", "test", "conclusion", "n", "mean", "sd", "median", "ci_lower",
                     "ci_upper"}

    # 1) JSON fenced code blocks — only those near a contract keyword or schema-looking
    for m in re.finditer(r"```(?:json|JSON)?\s*\n(.*?)```", text, re.S):
        block = m.group(1).strip()
        try:
            obj = json.loads(block)
        except Exception:
            continue
        ctx = text[max(0, m.start() - 600):m.start()].lower()
        if _looks_like_schema(obj) or any(w in ctx for w in CONTRACT_TEXT_HINTS):
            got = normalize_contract(obj)
            if got:
                for k, v in got.items():
                    out.setdefault(k, v)

    # 2) Markdown tables near contract headings
    try:
        for k, v in _parse_markdown_tables(text).items():
            out.setdefault(k, v)
    except Exception:
        pass

    # 3) Sentence / list patterns: take backticked identifiers or comma-separated snake_case names
    line_hints = ("output_contract", "output contract", "输出契约", "输出字段", "结果契约", "结果字段",
                  "必须字段", "必填字段", "required fields", "required field", "must include",
                  "must contain", "必须包含", "必须包括", "必须输出", "must output", "至少包含",
                  "至少包括", "result.json")
    req_words = ("必须", "必填", "required", "至少", "must", "include", "包含", "包括", "输出")
    for line in text.splitlines():
        low = line.lower()
        if not any(k in low for k in line_hints):
            continue
        if line.lstrip().startswith("#"):
            continue
        if not any(w in low for w in req_words) and "`" not in line:
            continue
        ticks = re.findall(r"`([^`\n]{1,60})`", line)
        names = []
        for t in ticks:
            nm = t.strip().rstrip("（）()")
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_\-]{1,60}", nm) or re.fullmatch(r"[\u4e00-\u9fff]{2,10}", nm):
                names.append(nm)
        if not names:
            # 没反引号时只取 snake_case 或白名单 runtime 字段，避免抓普通英文词
            for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9_]{2,50})\b", line):
                w = m.group(1)
                if "_" in w or w.lower() in ALLOWED_WORDS:
                    names.append(w)
            # “change records” 两词写法
            if re.search(r"change\s+records?", low):
                names.append("change_record")
            if re.search(r"human\s+review", low):
                names.append("human_review")
        for nm in names:
            if nm.lower() in GENERIC or nm.lower() in ("output_contract", "required_fields"):
                continue
            out.setdefault(nm, "from sentence")

    # 4) YAML-like "field_name: description" under an output_contract heading
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"^\s*(?:输出契约|output_contract|required_fields|必须字段|必填字段)\s*[:：]?\s*$", line, re.I):
            j = i + 1
            while j < len(lines) and lines[j].strip():
                mm = re.match(r"^\s*[-*]?\s*`?([A-Za-z_][A-Za-z0-9_\-]{1,50})`?\s*[:：\-]", lines[j])
                if mm:
                    if mm.group(1).lower() not in GENERIC:
                        out.setdefault(mm.group(1), "from yaml list")
                j += 1
            break

    return out or None


def parse_contract_documents(case, meta_docs, task_text):
    """Collect contracts from case.json, meta docs (dict or str) and task text.

    Returns: (fields dict, sources list of str, required_hint list)
    Earlier sources win for duplicate field descriptions. Case JSON has top priority.
    """
    fields = {}
    sources = []
    required_hint = []

    def add(got, src):
        if not got:
            return
        added = 0
        for k, v in got.items():
            if k not in fields:
                fields[k] = v
                added += 1
        if added or src not in sources:
            sources.append(src)

    if isinstance(case, dict):
        for key in CONTRACT_KEY_CANDIDATES:
            if key in case and case[key] is not None:
                got = normalize_contract(case[key])
                if got:
                    add(got, "case.json:%s" % key)
                if key in ("required_fields",):
                    required_hint.extend(got or {})

    for fn, doc in (meta_docs or {}).items():
        low = str(fn).lower()
        if isinstance(doc, dict):
            if any(w in low for w in CONTRACT_NAME_HINTS):
                got = normalize_contract(doc)
                if got:
                    add(got, str(fn))
            for key in CONTRACT_KEY_CANDIDATES:
                if key in doc and doc[key] is not None:
                    got = normalize_contract(doc[key])
                    if got:
                        add(got, "%s:%s" % (fn, key))
        elif isinstance(doc, str):
            if any(w in low for w in CONTRACT_NAME_HINTS) or "task" in low:
                got = parse_contract_from_text(doc)
                if got:
                    add(got, str(fn))

    if task_text:
        got = parse_contract_from_text(task_text)
        if got:
            add(got, "task.md/task text")

    return fields or None, sources, required_hint
