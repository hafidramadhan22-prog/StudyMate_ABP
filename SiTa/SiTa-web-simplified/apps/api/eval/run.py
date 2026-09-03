import json, re, time, requests

MODELS = ["qwen3:4b"]         # qwen3:4b SUDAH selesai (77%, exact 30/61, p50 45.6s, 3.9GB) — jangan diulang
                              # kalau mau ulang dua-duanya: ["qwen3:4b", "hermes3"]

PROMPT = open("prompt.txt", encoding="utf-8").read()

SCHEMA = {
  "type": "object",
  "properties": {
    "intent": {"type": "string", "enum": [
      "INFO_KETERSEDIAAN", "MEET_SPESIFIK", "SIDANG_TA", "AMBIGU", "NON_JADWAL"]},
    "slots": {"type": "array", "items": {
      "type": "object",
      "properties": {
        "hari":    {"type": ["string", "null"]},
        "mulai":   {"type": ["string", "null"]},
        "selesai": {"type": ["string", "null"]},
        "status":  {"type": ["string", "null"]}},
      "required": ["hari", "mulai", "selesai"]}}
  },
  "required": ["intent", "slots"]
}

rows = [json.loads(l) for l in open("evalset.jsonl", encoding="utf-8") if l.strip()]


def norm_time(v):
    """10 / 10.00 / 10:00 -> 10:00 ; 'pagi' tetap 'pagi' ; None -> None"""
    if v is None:
        return None
    v = str(v).strip().replace(".", ":")
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?$", v)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
    return v.lower()


def norm_slot(s):
    """None -> '' supaya tuple bisa di-sort (fix TypeError)."""
    return (str(s.get("hari") or "").lower().strip(),
            norm_time(s.get("mulai")) or "",
            norm_time(s.get("selesai")) or "",
            s.get("status") or "bisa")


def field_score(exp, got):
    hit = tot = 0
    tot += 1
    hit += (exp.get("intent") == got.get("intent"))
    es = sorted(map(norm_slot, exp.get("slots", [])))
    gs = sorted(map(norm_slot, got.get("slots", [])))
    for i in range(max(len(es), len(gs))):
        e = es[i] if i < len(es) else ("", "", "", "")
        g = gs[i] if i < len(gs) else ("", "", "", "")
        for j in range(4):
            tot += 1
            hit += (e[j] == g[j])
    return hit, tot


def is_exact(exp, got):
    return (exp.get("intent") == got.get("intent") and
            sorted(map(norm_slot, exp.get("slots", []))) ==
            sorted(map(norm_slot, got.get("slots", []))))


def call(model, text, timeout):
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": text}],
        "format": SCHEMA,
        "options": {"temperature": 0, "num_ctx": 8192},
        "stream": False}
    if model.startswith("qwen3"):
        payload["think"] = True          # matikan thinking mode
    r = requests.post("http://localhost:11434/api/chat", json=payload, timeout=timeout)
    return json.loads(r.json()["message"]["content"])


def ram_of(model):
    try:
        ps = requests.get("http://localhost:11434/api/ps", timeout=10).json()
        m = next((x for x in ps.get("models", [])
                  if model.split(':')[0] in x["name"]), None)
        return f'{m["size"]/1e9:.1f} GB' if m else "?"
    except Exception:
        return "?"


for model in MODELS:
    print(f"\n=== {model} ===")
    dump_path = f"dump_{model.replace(':','_')}_nothink.jsonl"
    open(dump_path, "w", encoding="utf-8").close()   # kosongkan dump lama

    print("  warming up (memuat model, bisa 1-3 menit)...")
    try:
        call(model, "test", timeout=600)
    except Exception as e:
        print("  warm-up gagal:", e)
        continue

    H = T = exact = intent_ok = 0
    times = []
    for i, row in enumerate(rows, 1):
        t0 = time.time()
        try:
            got = call(model, row["input"], timeout=300)
        except Exception as e:
            got = {}
            print(f"\n  [{i}] request error: {e}")
        times.append(time.time() - t0)

        with open(dump_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"in": row["input"],
                                 "exp": row["expected"],
                                 "got": got}, ensure_ascii=False) + "\n")

        try:
            h, t = field_score(row["expected"], got)
            intent_ok += (row["expected"].get("intent") == got.get("intent"))
            exact += is_exact(row["expected"], got)
        except Exception as e:
            h, t = 0, 1
            print(f"\n  [{i}] skor gagal: {e}")
        H += h; T += t
        print(f"  [{i}/{len(rows)}] {times[-1]:.1f}s      ", end="\r")

    n = len(rows)
    p50 = sorted(times)[len(times)//2]
    p95 = sorted(times)[int(len(times)*0.95)]
    print(f"\n  field_acc={H/T:.0%}  intent={intent_ok}/{n}  exact={exact}/{n}"
          f"  p50={p50:.1f}s  p95={p95:.1f}s  RAM={ram_of(model)}")
    print(f"  dump -> {dump_path}")