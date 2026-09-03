"""Re-score committed model dumps offline (no Ollama). Reports overall AND the *common*-subset gate.

common/hard tags come from evalset.jsonl (joined by input). SPEC §6 OQ#2: the ≥90% gate is
measured on the common subset (intent ≥90% AND slot-field ≥90%).
"""
import json, re


def norm_time(v):
    if v is None: return None
    v = str(v).strip().replace(".", ":")
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?$", v)   # "10" / "10:00" / "9"
    if m: return f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
    return v.lower()   # "pagi", "sore", dst dibiarkan


def norm_slot(s):
    return (str(s.get("hari") or "").lower().strip(),
            norm_time(s.get("mulai")) or "",
            norm_time(s.get("selesai")) or "",
            s.get("status") or "bisa")


def score(exp, got):
    hit = tot = 0
    tot += 1; hit += (exp.get("intent") == got.get("intent"))
    es = sorted(map(norm_slot, exp.get("slots", [])))
    gs = sorted(map(norm_slot, got.get("slots", [])))
    for i in range(max(len(es), len(gs))):
        e = es[i] if i < len(es) else ("", "", "", "")
        g = gs[i] if i < len(gs) else ("", "", "", "")
        for j in range(4):
            tot += 1; hit += (e[j] == g[j])
    return hit, tot


def is_exact(exp, got):
    return (exp.get("intent") == got.get("intent") and
            sorted(map(norm_slot, exp.get("slots", []))) ==
            sorted(map(norm_slot, got.get("slots", []))))


def summarize(rows):
    H = T = exact = intent_ok = 0
    for r in rows:
        h, t = score(r["exp"], r["got"]); H += h; T += t
        intent_ok += (r["exp"]["intent"] == r["got"]["intent"])
        exact += is_exact(r["exp"], r["got"])
    return (H / (T or 1)), intent_ok, exact, len(rows)


# tags: input -> common|hard (from evalset.jsonl)
tags = {}
try:
    for line in open("evalset.jsonl", encoding="utf-8"):
        if line.strip():
            row = json.loads(line); tags[row["input"]] = row.get("tag", "untagged")
except FileNotFoundError:
    print("(evalset.jsonl not found — common-subset gate unavailable)")

for f in ["dump_qwen3_4b.jsonl", "dump_hermes3.jsonl", "dump_qwen3_4b_nothink.jsonl"]:
    try:
        rows = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        print(f"(lewati {f} — tidak ada)"); continue
    common = [r for r in rows if tags.get(r["in"]) == "common"]
    field, intent_ok, exact, n = summarize(rows)
    print(f"{f}")
    print(f"  all    (n={n}): field={field:.0%}  intent={intent_ok}/{n}  exact={exact}/{n}")
    if common:
        cfield, cintent, cexact, cn = summarize(common)
        gate = "PASS" if (cintent / cn >= 0.9 and cfield >= 0.9) else "FAIL"
        print(f"  common (n={cn}): field={cfield:.0%}  intent={cintent}/{cn}  exact={cexact}/{cn}   "
              f"gate (intent>=90% AND field>=90%): {gate}")
