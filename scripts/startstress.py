"""DFlash2 stall check across fresh engine starts (Strata's report: 11 of 50 gfx1201 starts never got past the prompt).
For each start: launch the server with the given serve args, time the first tiny request, then run stalltest.py
(4K/16K prompts + a 4-turn chat, 300 s per request counts as a stall).  Usage: startstress.py N [serve args...]"""
import json, os, shutil, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PY = sys.executable
CLI = os.path.join(ROOT, "qwen4rx.py")
WORK = os.environ.get("QRX_WORK", os.path.join(ROOT, "work"))
LOG = os.path.join(WORK, "iq2s", "engine.log")
OUT = os.path.join(ROOT, "results", "stall")
env = dict(os.environ, QRX_WORK=WORK)
n = int(sys.argv[1])
serve_args = sys.argv[2:] or ["--drafter", "dflash2", "--spec", "6", "--draft-conf", "0.5", "--env", "STRATA_DF2_HEAD=native",
                              "--", "--ple-io", "mmap"]
os.makedirs(OUT, exist_ok=True)


def ready():
    try:
        urllib.request.urlopen("http://127.0.0.1:8090/v1/models", timeout=3).read()
        return True
    except Exception:
        return False


summary = []
for i in range(1, n + 1):
    srv = subprocess.Popen([PY, CLI, "serve", "--name", "iq2s", "--gpu", "1", *serve_args], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    row = {"start": i}
    while not ready():
        if srv.poll() is not None or time.time() - t0 > 600:
            row["error"] = "server did not come up"
            break
        time.sleep(3)
    else:
        row["load_s"] = round(time.time() - t0, 1)
        body = {"model": "qwen4-35b-a3b", "temperature": 0, "max_tokens": 16, "reasoning_effort": "off",
                "messages": [{"role": "user", "content": "Say hello."}]}
        t1 = time.time()
        try:
            req = urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=180).read()
            row["first_s"] = round(time.time() - t1, 2)
            r = subprocess.run([PY, os.path.join(HERE, "stalltest.py"), "--save", os.path.join(OUT, f"start{i}.json")],
                               capture_output=True, text=True, timeout=3600)
            last = [l for l in r.stdout.splitlines() if l.startswith("STALLS")]
            row["stalltest"] = last[-1] if last else "no result: " + r.stdout[-300:] + r.stderr[-300:]
        except Exception as e:
            row["first_s"] = None
            row["error"] = f"first request: {type(e).__name__}: {e}"
    subprocess.call(["taskkill", "/T", "/F", "/PID", str(srv.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(8)
    try:
        shutil.copy(LOG, os.path.join(OUT, f"start{i}.log"))
    except OSError:
        pass
    summary.append(row)
    print(json.dumps(row), flush=True)
    time.sleep(4)
open(rf"{OUT}\summary.json", "w").write(json.dumps(summary, indent=1))
print("STRESS DONE", flush=True)
