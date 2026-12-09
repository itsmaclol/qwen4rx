"""Time one chat request end to end (wall clock) against the engine's own timings, to see time spent outside generation."""
import json, sys, time, urllib.request
port = sys.argv[1] if len(sys.argv) > 1 else "8090"
body = {"model": "qwen4-35b-a3b", "temperature": 0, "max_tokens": 300, "reasoning_effort": "off",
        "messages": [{"role": "user", "content": "Write a Python function that merges two sorted lists."}]}
for i in range(3):
    t0 = time.perf_counter()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        out = json.loads(r.read())
    wall = time.perf_counter() - t0
    t = out.get("timings") or {}
    gen = (t.get("predicted_ms") or 0) / 1000 + (t.get("prompt_ms") or 0) / 1000
    print(f"run {i}: wall {wall:.2f} s, engine {gen:.2f} s, outside {wall - gen:.2f} s, {t.get('predicted_n')} tok", flush=True)
