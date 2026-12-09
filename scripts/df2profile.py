"""Run the engine once without the server (the serve config's own arguments, --serve swapped for a fixed prompt), with
STRATA_DF2_PROFILE=1, so the DFlash2 drafter prints its per-stage GPU times at exit.  Extra KEY=VALUE arguments are
added to the environment.  Usage: df2profile.py [KEY=VALUE ...]"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = json.load(open(os.path.join(os.environ.get("QRX_WORK", os.path.join(ROOT, "work")), "iq2s", "strata.json")))
args = [a for a in cfg["args"] if a != "--serve"]
base_env = {k: v for k, v in cfg.get("env", {}).items() if k in ("STRATA_ATTN_LANECELL", "STRATA_SPEC_COST", "STRATA_ROUTE_WIN", "STRATA_VERIFY_ASYNC_LAUNCH")}
env = dict(os.environ, **base_env, STRATA_DF2_PROFILE="1", HIP_VISIBLE_DEVICES=str(cfg.get("gpu", 1)))
env["PATH"] = os.pathsep.join(cfg.get("lib_dirs", []) + [env["PATH"]])
for kv in sys.argv[1:]:
    k, v = kv.split("=", 1)
    env[k] = v
tokens = ",".join(str(t) for t in range(1000, 1060))
cmd = [cfg["exe"], *args, "--tokens", tokens, "--max-new", "400"]
print(" ".join(cmd[:3]), "...", flush=True)
p = subprocess.run(cmd, env=env, cwd=cfg["cwd"], capture_output=True, text=True, errors="replace")
out = (p.stdout or "") + (p.stderr or "")
keep = [l for l in out.splitlines() if "df2" in l.lower() or "dflash" in l.lower() or "tok/s" in l or "error" in l.lower()]
print("\n".join(keep[-80:]))
print("exit", p.returncode)
