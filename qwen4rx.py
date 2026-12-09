#!/usr/bin/env python3
"""qwen4rx - Qwen4-35B-A3B on one AMD RX 9070 / 9070 XT (gfx1201), on Strata's HIP engine. Windows and Linux.

    python qwen4rx.py prepare  --gguf MODEL-00001-of-00002.gguf --ple PLE-00002-of-00002.gguf --name iq2s
    python qwen4rx.py serve    --name iq2s [--drafter dflash2|mtp] [--spec N] [--ctx 32768] [--port 8090] [--env K=V ...] [-- engine args]
    python qwen4rx.py bench    [--url http://127.0.0.1:8090] [--save run.json] [--compare other.json]

prepare: Strata's own converters (strata/terminal/tools): trunk view, pack, tokenizer, MTP draft layer, neutral profile.
serve:   writes work/<name>/strata.json and runs Strata's OpenAI-compatible server over the engine we built.
bench:   fixed greedy prompts (code + prose), reports decode tok/s per prompt from the engine's own timings and the
         md5 of every answer, so a speed setting that changes the text is caught (--compare).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STRATA = ROOT / "strata"
TOOLS = STRATA / "terminal" / "tools"
# Prepared models are read at random while decoding (the n-gram table): keep them on an SSD, never an HDD.
WORK = Path(os.environ.get("QRX_WORK", ROOT / "work"))
WIN = sys.platform == "win32"


def engine_exe() -> Path:
    name = "strata.exe" if WIN else "strata"
    build = Path(os.environ.get("QRX_BUILD") or ROOT / "build" / ("win-gfx1201" if WIN else "linux-gfx1201"))
    hits = sorted(build.rglob(name)) if build.exists() else []
    if not hits:
        sys.exit(f"no engine in {build}: run scripts/build-{'windows.bat' if WIN else 'linux.sh'} first")
    return hits[0]


def rocm_lib_dirs() -> list[str]:
    venv = Path(os.environ.get("QRX_VENV") or ROOT / "toolchain" / ("rocm" if WIN else "rocm-linux"))
    exe = venv / ("Scripts/rocm-sdk.exe" if WIN else "bin/rocm-sdk")
    root = subprocess.check_output([str(exe), "path", "--root"], text=True).strip()
    return [str(Path(root) / ("bin" if WIN else "lib"))]


def run(*cmd) -> None:
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.check_call([str(c) for c in cmd])


def prepare(a) -> None:
    out = WORK / a.name
    out.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    trunk = out / "trunk40.gguf"
    if not trunk.exists():
        extra = ["--iq1s-as-iq1m"] if a.iq1s_as_iq1m else []
        run(py, TOOLS / "qwen4_split_gguf.py", "--gguf", a.gguf, "--out", trunk, *extra)
    pack = out / "pack"
    if not (pack / "index.txt").exists():
        run(py, TOOLS / "iq_pack.py", "--gguf", trunk, "--out", pack, "--compat-bf16")
    if not (pack / "tokenizer").exists():
        run(py, TOOLS / "strata_tokenizer.py", "--gguf", a.gguf, "--out", pack / "tokenizer", "--check")
    mtp = out / "mtp-rt"
    if not (mtp / "dense.bin").exists():
        run(py, TOOLS / "qwen4_mtp_rt.py", "--gguf", a.gguf, "--out", mtp, "--experts", "native")
        shutil.copy2(STRATA / "terminal" / "data" / "draft_vocab.bin", mtp / "draft_vocab.bin")
    prof = out / "profile.bin"
    if not prof.exists():
        run(py, TOOLS / "qwen4_neutral_profile.py", prof)
    (out / "model.json").write_text(json.dumps({"gguf": str(Path(a.gguf).resolve()), "ple": str(Path(a.ple).resolve())}, indent=1))
    print(f"prepared {out}")


# Speed switches for gfx1201, each from a measurement in strata/docs (see README "Where the numbers come from").
GFX1201_ENV = {
    "STRATA_ATTN_LANECELL": "0",        # 9070 XT community run: prefill x2, decode ~112 -> ~140
    "STRATA_SPEC_COST": "1",            # cost-aware MTP window: +2-4 % on R9700, text identical
    "STRATA_ROUTE_WIN": "1",            # window router for 256 experts: +11 % on 9070 XT (strata-qwen4)
    "STRATA_VERIFY_ASYNC_LAUNCH": "1",  # Windows RX 9000 start hang fix (#7915)
}


def serve(a) -> None:
    out = WORK / a.name
    model = json.loads((out / "model.json").read_text())
    if a.drafter == "dflash2" and not Path(a.dflash2_pack).exists():
        print(f"no DFlash2 pack at {a.dflash2_pack} (scripts/get-dflash2.ps1): using the MTP drafter", flush=True)
        a.drafter = "mtp"
    if a.spec is None:
        a.spec = 6 if a.drafter == "dflash2" else 3
    env = dict(GFX1201_ENV)
    if a.spec > 0 and a.drafter == "dflash2":
        # the drafter's head on the target's resident head: 2.8 -> 1.0 ms a round, +12-14 % decode, same text (RESULTS.md)
        env["STRATA_DF2_HEAD"] = "native"
    for kv in a.env or []:
        k, _, v = kv.partition("=")
        env[k] = v
    args = ["--pack", out / "pack", "--native", out / "trunk40.gguf", "--native-dense-gguf", out / "trunk40.gguf",
            "--ple-gguf", model["ple"], "--expert-profile", out / "profile.bin", "--expert-cache", "auto",
            "--prefill", "4096", "--kv", "int8", "--max-context", str(a.ctx),
            "--vram-reserve-mib", str(a.reserve)]
    if a.spec > 0 and a.drafter == "dflash2":
        # RadixArk's block drafter (scripts/get-dflash2.ps1); --mtp only supplies draft_vocab.bin, the MTP layer is not loaded
        pack = Path(a.dflash2_pack)
        args += ["--mtp", out / "mtp-rt", "--draft", "dflash2", "--draft-model", pack, "--draft-tap", "block-input",
                 "--spec", str(a.spec), "--draft-conf", str(a.draft_conf)]
    elif a.spec > 0:
        args += ["--mtp", out / "mtp-rt", "--spec", str(a.spec), "--spec-min-p", "0.5"]
    else:
        args += ["--spec", "0"]
    if "--ple-io" not in (a.extra or []):
        args += ["--ple-io", "mmap"]   # the n-gram table through a file mapping: fastest on an NVMe SSD
    args += a.extra or []
    cfg = {"exe": str(engine_exe()), "args": [str(x) for x in args], "cwd": str(out),
           "tokenizer": str(out / "pack" / "tokenizer"), "model_name": "qwen4-35b-a3b",
           "log": str(out / "engine.log"), "lib_dirs": rocm_lib_dirs(), "port": a.port, "host": "127.0.0.1",
           "env": env, "gpu": a.gpu, "drafting": ("manual" if a.drafter == "dflash2" else a.drafter) if a.spec > 0 else "off", "open_browser": False}
    conf = out / "strata.json"
    conf.write_text(json.dumps(cfg, indent=1))
    print(f"config {conf}")
    # not os.execv: on Windows it returns to the shell and leaves the server detached
    sys.exit(subprocess.call([sys.executable, "-m", "serve.server", "--engine", "strata", "--config", str(conf),
                              "--port", str(a.port)], cwd=STRATA / "terminal"))


PROMPTS = [
    ("code", "Write a Python function that parses an ISO-8601 duration string like 'P3DT4H5M' into total seconds. "
             "Include type hints, docstring and five unit tests."),
    ("code", "Implement an LRU cache class in C++17 with get/put in O(1), using std::list and std::unordered_map. "
             "Explain each method briefly after the code."),
    ("code", "Write a Rust function that merges k sorted Vec<i64> into one sorted Vec using a BinaryHeap, with tests."),
    ("prose", "Explain to a curious teenager how a refrigerator moves heat from inside to outside. Use an analogy."),
    ("prose", "Write a short story (about 400 words) about a lighthouse keeper who finds a message in a bottle."),
    ("prose", "Summarize the main causes and consequences of the 1929 stock market crash in four paragraphs."),
]


def post(url: str, body: dict, timeout=600) -> dict:
    req = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer local"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def bench(a) -> None:
    rows = []
    extra = {"model": a.model} if a.model else {}
    post(a.url, {"messages": [{"role": "user", "content": "hi"}], "max_tokens": 8, "temperature": 0, **extra})  # warm-up
    for rep in range(a.reps):
        for kind, text in PROMPTS:
            t0 = time.perf_counter()
            r = post(a.url, {"messages": [{"role": "user", "content": text}], "max_tokens": a.max_tokens,
                             "temperature": 0, **({} if a.model else {"reasoning_effort": a.effort}), **extra})
            wall = time.perf_counter() - t0
            tm = r.get("timings") or {}
            n = tm.get("predicted_n") or r["usage"]["completion_tokens"]
            tps = tm.get("predicted_per_second") or (n / (tm["predicted_ms"] / 1000) if tm.get("predicted_ms") else n / wall)
            msg = r["choices"][0]["message"]
            if not (msg.get("content") or "").strip() and not a.model:
                sys.exit(f"empty answer for {text[:40]!r} (finish={r['choices'][0].get('finish_reason')}): "
                         "the timing would be of thinking text only; raise --max-tokens or use --effort off")
            answer = (msg.get("reasoning_content") or "") + "\x00" + (msg.get("content") or "")
            rows.append({"kind": kind, "rep": rep, "tokens": n, "tps": round(tps, 1), "wall_s": round(wall, 2),
                         "draft_n": tm.get("draft_n"), "draft_accepted": tm.get("draft_n_accepted", tm.get("draft_accepted")),
                         "md5": hashlib.md5(answer.encode()).hexdigest(), "prompt": text[:40]})
            print(f"{kind:5} rep{rep} {n:5d} tok  {tps:7.1f} tok/s  md5 {rows[-1]['md5'][:8]}", flush=True)
    for kind in ("code", "prose"):
        v = [r["tps"] for r in rows if r["kind"] == kind]
        print(f"{kind:5} median {statistics.median(v):.1f} tok/s  min {min(v):.1f}  max {max(v):.1f}")
    allv = [r["tps"] for r in rows]
    print(f"ALL   median {statistics.median(allv):.1f} tok/s")
    if a.save:
        Path(a.save).write_text(json.dumps(rows, indent=1))
    if a.compare:
        ref = {(r["prompt"], r["rep"]): r["md5"] for r in json.loads(Path(a.compare).read_text())}
        same = sum(ref.get((r["prompt"], r["rep"])) == r["md5"] for r in rows)
        print(f"identical answers vs {a.compare}: {same}/{len(rows)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--gguf", required=True, help="shard 1 of the model")
    p.add_argument("--ple", required=True, help="shard 2 (the n-gram / PLE table)")
    p.add_argument("--name", required=True)
    p.add_argument("--iq1s-as-iq1m", action="store_true", help="for engines without IQ1_S expert kernels")
    s = sub.add_parser("serve")
    s.add_argument("--name", required=True)
    s.add_argument("--spec", type=int, default=None, help="draft length (default 6 with DFlash2, 3 with MTP)")
    s.add_argument("--drafter", choices=("mtp", "dflash2"), default="dflash2",
                   help="dflash2 (default, falls back to mtp without its pack) or mtp (Strata's own gfx1201 choice)")
    s.add_argument("--dflash2-pack", default=str(WORK.parent / "dflash2" / "qwen4-35b-a3b-dflash2.q4_0-selq4.pack"))
    s.add_argument("--draft-conf", type=float, default=0.5, help="DFlash2 window cut (0.5 measured best here; Strata's NVIDIA default 0.35)")
    s.add_argument("--ctx", type=int, default=32768)
    s.add_argument("--reserve", type=int, default=1280, help="VRAM MiB left to Windows (engine's own 16 GB floor)")
    s.add_argument("--port", type=int, default=8090)
    s.add_argument("--gpu", type=int, default=1, help="HIP device index of the 9070 XT (0 is the Ryzen iGPU on this PC)")
    s.add_argument("--env", action="append", help="extra engine environment K=V")
    s.add_argument("extra", nargs="*", help="extra engine args after --")
    b = sub.add_parser("bench")
    b.add_argument("--url", default="http://127.0.0.1:8090")
    b.add_argument("--reps", type=int, default=2)
    b.add_argument("--max-tokens", type=int, default=600)
    b.add_argument("--effort", default="off", help="reasoning_effort sent: off|low|high|xhigh")
    b.add_argument("--model", help="model name to send (other servers, e.g. LM Studio)")
    b.add_argument("--save")
    b.add_argument("--compare")
    a = ap.parse_args()
    {"prepare": prepare, "serve": serve, "bench": bench}[a.cmd](a)


if __name__ == "__main__":
    main()
