#!/usr/bin/env python3
"""Convert the *real* DSH session v4 event log (JSONL) into normalized ARM steps.

This does not invent events: each step is built from one observed assistant content
block / user message / tool result. Pending (in-flight) tool calls without a result
in the snapshot are skipped so tool_call/tool_result pairing stays consistent.
All strings are redacted for API tokens / bearer tokens before writing.
"""
import argparse
import datetime
import hashlib
import json
import re


def utc_iso(ms):
    dt = datetime.datetime.fromtimestamp(ms / 1000.0, tz=datetime.timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


TOKEN_RE = re.compile(r"asp_[A-Za-z0-9]{10,}")
BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{16,}", re.I)
SK_RE = re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b")
HEX_RE = re.compile(r"\b[0-9a-fA-F]{32,}\b")


def redact_text(s):
    redactions = {"token": 0, "bearer": 0, "sk": 0, "hex": 0}
    if not isinstance(s, str):
        return s, redactions
    n = len(TOKEN_RE.findall(s))
    if n:
        s = TOKEN_RE.sub("[REDACTED_API_TOKEN]", s)
        redactions["token"] += n
    n = len(BEARER_RE.findall(s))
    if n:
        s = BEARER_RE.sub(r"\1[REDACTED]", s)
        redactions["bearer"] += n
    n = len(SK_RE.findall(s))
    if n:
        s = SK_RE.sub("[REDACTED_SK]", s)
        redactions["sk"] += n
    # bare hex key fragments (e.g. an asp_* token copied without its prefix) must not survive
    n = len(HEX_RE.findall(s))
    if n:
        s = HEX_RE.sub("[REDACTED_HEX]", s)
        redactions["hex"] += n
    return s, redactions


def redact_obj(o, counter):
    if isinstance(o, str):
        r, c = redact_text(o)
        for k in counter:
            counter[k] += c[k]
        return r
    if isinstance(o, list):
        return [redact_obj(x, counter) for x in o]
    if isinstance(o, dict):
        return {k: redact_obj(v, counter) for k, v in o.items()}
    return o


def trunc(s, n=8000):
    if s is None:
        return ""
    s = str(s)
    if len(s) <= n:
        return s
    return s[:n] + "\n... [truncated; original length %d chars]" % len(s)


def blocks_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for b in content:
            if isinstance(b, dict):
                if b.get("type") == "text":
                    parts.append(b.get("text") or "")
                elif "text" in b:
                    parts.append(str(b.get("text") or ""))
            elif isinstance(b, str):
                parts.append(b)
        return "\n".join(p for p in parts if p)
    if content is None:
        return ""
    return str(content)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    events = [json.loads(l) for l in open(args.session, encoding="utf-8") if l.strip()]
    red = {"token": 0, "bearer": 0, "sk": 0, "hex": 0}
    steps = []
    step_ids = set()

    def add(step_type, seq, block_index, **fields):
        sid = "ds-%s-b%d-%s" % (seq, block_index, step_type)
        if sid in step_ids:
            sid += "-" + hashlib.sha1(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()[:6]
        step_ids.add(sid)
        s = {"step_type": step_type, "type": step_type, "step_id": sid,
             "step_order": len(steps) + 1, "timestamp": fields.pop("timestamp"),
             "source": "dsh-session-v4-602db97a", "ds_seq": seq}
        s.update(fields)
        steps.append(s)

    # which tool calls actually have results in this snapshot?
    result_ids = set()
    for e in events:
        if e.get("type") == "tool/result":
            result_ids.add(e.get("data", {}).get("message", {}).get("toolCallId"))

    pending = []
    for e in events:
        typ = e.get("type")
        seq = e.get("seq")
        ts = utc_iso(e.get("time") or 0)

        if typ == "user/message":
            d = e.get("data", {})
            src = d.get("source") or d.get("message", {}).get("source") or {}
            kind = src.get("kind") if isinstance(src, dict) else None
            if kind not in ("user", "user-approval"):
                continue  # skip runtime-context / skill catalog / time context snapshots
            content = d.get("content") or d.get("message", {}).get("content")
            text = blocks_text(content)
            if not text.strip():
                continue
            text = redact_obj(text, red)
            add("observation", seq, 0, title="user message (%s)" % kind,
                body=trunc(text), timestamp=ts)

        elif typ == "assistant/message":
            d = e.get("data", {})
            msg = d.get("message", {})
            content = msg.get("content") or []
            usage = d.get("usage") or {}
            model = (msg.get("source") or {}).get("model") or "unknown"
            ti = usage.get("inputTokens") or 0
            to = usage.get("outputTokens") or 0
            # CLI's own fallback price used by estimateCostUsd: $0.50/M in, $1.50/M out
            est_cost = round((ti * 0.50 + to * 1.50) / 1_000_000.0, 6)
            first_step = None
            for bi, b in enumerate(content):
                bt = b.get("type")
                if bt == "reasoning":
                    raw = b.get("text") or ""
                    if not raw.strip():
                        continue
                    txt = redact_obj(raw, red)
                    add("thought", seq, bi, title="assistant reasoning", body=trunc(txt),
                        timestamp=ts, model_id=model)
                    first_step = first_step or steps[-1]
                elif bt == "text":
                    raw = b.get("text") or ""
                    if not raw.strip():
                        continue
                    txt = redact_obj(raw, red)
                    add("observation", seq, bi, title="assistant message to user", body=trunc(txt),
                        timestamp=ts, model_id=model)
                    first_step = first_step or steps[-1]
                elif bt == "tool-call":
                    cid = b.get("id")
                    if cid not in result_ids:
                        pending.append(cid)
                        continue
                    name = b.get("name") or "tool"
                    raw_args = b.get("arguments")
                    args_obj = raw_args
                    if isinstance(raw_args, str):
                        try:
                            args_obj = json.loads(raw_args)
                        except Exception:
                            args_obj = raw_args
                    args_obj = redact_obj(args_obj, red)
                    if isinstance(args_obj, (dict, list)):
                        aj = json.dumps(args_obj, ensure_ascii=False)
                        if len(aj) > 12000:
                            args_obj = {"_truncated_json": aj[:12000]}
                    elif isinstance(args_obj, str) and len(args_obj) > 12000:
                        args_obj = args_obj[:12000] + "... [truncated args]"
                    add("tool_call", seq, bi, title="tool call", tool_call_id=cid,
                        tool_name=name, tool_args=args_obj, timestamp=ts, model_id=model)
                    first_step = first_step or steps[-1]
            if first_step is not None:
                first_step["tokens_in"] = int(ti)
                first_step["tokens_out"] = int(to)
                first_step["cost_usd"] = float(est_cost)
                first_step["cost_basis"] = "estimated from observed usage tokens with CLI fallback price ($0.50/M in, $1.50/M out)"

        elif typ == "tool/result":
            d = e.get("data", {})
            msg = d.get("message", {})
            cid = msg.get("toolCallId") or d.get("toolCallId")
            if cid not in result_ids:
                continue
            content = msg.get("content")
            text = blocks_text(content)
            text = redact_obj(text, red)
            add("tool_result", seq, 0, title="tool result", tool_call_id=cid,
                tool_output=trunc(text), is_error=bool(msg.get("isError")), timestamp=ts)

    # stable ordering is already event order; recompute step_order
    for i, s in enumerate(steps):
        s["step_order"] = i + 1

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for s in steps:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    calls = [s for s in steps if s["step_type"] == "tool_call"]
    results = [s for s in steps if s["step_type"] == "tool_result"]
    callids = set(s.get("tool_call_id") for s in calls)
    resid = set(s.get("tool_call_id") for s in results)
    total_tokens_in = sum(s.get("tokens_in", 0) for s in steps)
    total_tokens_out = sum(s.get("tokens_out", 0) for s in steps)
    total_cost = sum(s.get("cost_usd", 0) for s in steps)
    from collections import Counter
    bytype = Counter(s["step_type"] for s in steps)
    summary = {"out": args.out, "steps": len(steps), "by_type": dict(bytype),
               "tool_calls": len(calls), "tool_results": len(results),
               "unpaired_calls": len(callids - resid), "results_without_call": len(resid - callids),
               "pending_calls_skipped": len(pending),
               "tokens_in": total_tokens_in, "tokens_out": total_tokens_out,
               "estimated_cost_usd": round(total_cost, 6),
               "redactions": red,
               "first_timestamp": steps[0]["timestamp"] if steps else None,
               "last_timestamp": steps[-1]["timestamp"] if steps else None}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    # leftover token check
    raw_out = open(args.out, encoding="utf-8").read()
    print("leftover_asp_matches", len(TOKEN_RE.findall(raw_out)))


if __name__ == "__main__":
    main()
