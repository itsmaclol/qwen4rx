"""DFlash2 prompt-stall check (Strata turns DFlash2 off by default on gfx1201 for an intermittent prompt stall).
Sends long unique prompts (~4K and ~16K tokens) and a 4-turn conversation; for each request compares the client's wall
time with the engine's own prompt + decode time.  A request whose wall time is more than 3 s over the engine's, or
whose prompt read is under 200 tok/s, is reported as a stall.  Usage: stalltest.py [port] [--save FILE]"""
import json, random, sys, time, urllib.request
port = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else "8090"
save = sys.argv[sys.argv.index("--save") + 1] if "--save" in sys.argv else None
TIMEOUT = float(sys.argv[sys.argv.index("--timeout") + 1]) if "--timeout" in sys.argv else 300.0   # a request this slow is a stall
URL = f"http://127.0.0.1:{port}/v1/chat/completions"
random.seed(time.time_ns())
WORDS = ("river stone market lantern copper winter garden signal harbor engine paper silver orchard bridge canyon "
         "meadow thunder archive compass violet beacon granite timber falcon ember quarry saddle glacier").split()


def filler(n_tokens):
    nonce = "%012x" % random.getrandbits(48)
    words = [random.choice(WORDS) for _ in range(int(n_tokens * 0.75))]
    return f"[{nonce}] " + " ".join(words)


def ask(messages, max_tokens=200):
    body = {"model": "qwen4-35b-a3b", "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "off", "messages": messages}
    t0 = time.perf_counter()
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        out = json.loads(r.read())
    wall = time.perf_counter() - t0
    t = out.get("timings") or {}
    eng = ((t.get("prompt_ms") or 0) + (t.get("predicted_ms") or 0)) / 1000
    return out, wall, eng, t


rows, stalls = [], 0


def finish():
    print(f"STALLS {stalls} of {len(rows)}", flush=True)
    if save:
        open(save, "w").write(json.dumps(rows, indent=1))
    sys.exit(0)


def ask_or_stall(case, messages, max_tokens=200):
    global stalls
    try:
        return ask(messages, max_tokens)
    except Exception as e:   # timeout or a dropped connection: the engine never answered
        stalls += 1
        rows.append({"case": case, "stall": True, "error": f"{type(e).__name__}: {e}"})
        print(json.dumps(rows[-1]), flush=True)
        finish()


cases = [("4K", 4000), ("16K", 16000), ("4K", 4000), ("16K", 16000)]
for name, n in cases:
    msgs = [{"role": "user", "content": filler(n) + "\n\nIgnore the words above. In two sentences, explain what a lighthouse does."}]
    out, wall, eng, t = ask_or_stall(name, msgs)
    ptps = t.get("prompt_per_second") or 0
    text = (out["choices"][0]["message"].get("content") or "")
    sane = "light" in text.lower()
    bad = wall - eng > 3 or (ptps and ptps < 200)
    stalls += bad
    rows.append({"case": name, "prompt_n": t.get("prompt_n"), "prompt_tps": round(ptps, 1), "decode_tps": round(t.get("predicted_per_second") or 0, 1),
                 "wall_s": round(wall, 2), "engine_s": round(eng, 2), "stall": bool(bad), "sane": sane, "answer": text[:120]})
    print(json.dumps(rows[-1]), flush=True)
msgs = [{"role": "user", "content": "Let's plan a small vegetable garden. What should I plant first?"}]
for turn in range(4):
    out, wall, eng, t = ask_or_stall(f"turn{turn + 1}", msgs, 300)
    msgs += [out["choices"][0]["message"] | {"role": "assistant"},
             {"role": "user", "content": ["Why that one?", "How much water does it need?", "What about pests?", "Summarize the plan."][turn]}]
    bad = wall - eng > 3
    stalls += bad
    rows.append({"case": f"turn{turn + 1}", "prompt_n": t.get("prompt_n"), "decode_tps": round(t.get("predicted_per_second") or 0, 1),
                 "wall_s": round(wall, 2), "engine_s": round(eng, 2), "stall": bool(bad)})
    print(json.dumps(rows[-1]), flush=True)
finish()
