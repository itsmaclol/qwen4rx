# qwen4rx

**Qwen4-35B-A3B at ~180 tok/s on a single AMD Radeon RX 9070 XT.**

![Benchmark: code 231 tok/s, prose 131 tok/s, 168 overall, 12/12 answers identical to plain decoding; LM Studio 35 tok/s](results/qwen4rx-bench.png)

*One run from 2026-12-09 ([raw data](results/bench-2026-12-09-warm.json)). Speed varies from run to run: overall medians have ranged from 168 to 180 tok/s, prose from 131 to 143.*

qwen4rx is a build-and-run kit for one model on one card. It compiles the [Strata](https://github.com/Niko1221/Strata)
engine (MIT) for the RX 9070 / 9070 XT (`gfx1201`), prepares the model so that every expert stays in the card's 16 GB,
and serves it with the DFlash2 block drafter turned on. Strata normally leaves DFlash2 off on this card. You get an
OpenAI-compatible server and a chat page in your browser.

| Same PC, same prompts, same model file | Code | Prose |
|---|---|---|
| **qwen4rx** (DFlash2, everything on the GPU) | **~241 tok/s** | **~143 tok/s** |
| qwen4rx with Strata's own setting for this card (MTP drafter) | ~127 tok/s (overall) | |
| LM Studio (llama.cpp Vulkan), `--gpu max` | ~35 tok/s | ~35 tok/s |
| LM Studio (llama.cpp Vulkan), automatic offload | ~13 tok/s | |

These figures come from one RX 9070 XT on Windows 11, with greedy decoding and 600-token answers. The LM Studio figures were read from its console runs
(`scripts/lms-bench.ps1`), not saved to `results/`. Every qwen4rx answer
was checked token for token against plain MTP decoding: 12 of 12 were identical. All numbers, sweeps and the things
that did not help are in [RESULTS.md](RESULTS.md).

## What you need

| | |
|---|---|
| GPU | AMD Radeon **RX 9070 or 9070 XT** (16 GB, RDNA4 / gfx1201). Other cards are not supported. |
| OS | **Windows 11** (tested) or **Linux** (builds; see the Linux section) |
| RAM | 32 GB recommended |
| Disk | ~45 GB for the model files, **on an SSD**; plus ~10 GB for the toolchain (any drive) |
| Driver | a current AMD Adrenalin driver (Windows) |
| Python | Python 3 on PATH, only to create the private ROCm venv (tested with 3.15) |

Nothing is installed system-wide. The compiler (portable MSVC), ROCm (AMD's TheRock wheels), CMake and Ninja all go into
`toolchain\` inside the checkout.

## Install (Windows)

```powershell
git clone --recurse-submodules https://github.com/itsmaclol/qwen4rx
cd qwen4rx

# 1. Toolchain (~10 GB, all inside toolchain\)
powershell -ExecutionPolicy Bypass -File scripts\setup-rocm.ps1    # ROCm for gfx1201 + cmake/ninja/numpy/gguf
powershell -ExecutionPolicy Bypass -File scripts\get-msvc.ps1      # fetches portable-msvc.py
cd toolchain; python portable-msvc.py --vs 2022; cd ..             # you accept Microsoft's Build Tools license here

# 2. Build the engine (takes a while: ~150 GPU kernel files)
scripts\build-windows.bat
powershell -ExecutionPolicy Bypass -File scripts\bundle-runtime.ps1   # ROCm's HIP runtime next to strata.exe

# 3. Model files (~42 GB) and the DFlash2 drafter (223 MB, hash-checked)
$env:QRX_WORK = 'E:\qwen4rx-data\work'    # optional: put prepared models on a fast SSD (default: .\work)
powershell -ExecutionPolicy Bypass -File scripts\fetch-models.ps1
powershell -ExecutionPolicy Bypass -File scripts\get-dflash2.ps1

# 4. Prepare the model once
toolchain\rocm\Scripts\python qwen4rx.py prepare --name iq2s `
  --gguf models\Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00001-of-00002.gguf `
  --ple  models\Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf
```

If `models\` is on a hard disk, run `scripts\move-to-ssd.ps1 -dst E:\qwen4rx-data` after step 4. The n-gram table is
read at random while the model writes, so a hard disk makes every answer stall.

## Use it

```powershell
$env:QRX_WORK = 'E:\qwen4rx-data\work'      # only if you set it during install
toolchain\rocm\Scripts\python qwen4rx.py serve --name iq2s
```

- **Chat in the browser:** open <http://127.0.0.1:8090/>.
- **API:** OpenAI-compatible at `http://127.0.0.1:8090/v1`. Use it from Open WebUI, Continue, Cline, the `openai`
  Python package, or any other OpenAI-compatible client:

```python
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8090/v1", api_key="none")
r = client.chat.completions.create(model="strata", messages=[{"role": "user", "content": "Write a quicksort in Rust"}])
print(r.choices[0].message.content)
```

- **Benchmark your own card:** this runs the same 6 prompts used in RESULTS.md and compares the answers token for token:

```powershell
toolchain\rocm\Scripts\python qwen4rx.py bench --save results\mine.json --compare results\iq2s-spec3-rocmrt.json
```

### Serve options

| Option | What it does |
|---|---|
| `--gpu 1` (default) | Selects the HIP device. On Ryzen 7000/9000 PCs device 0 is the CPU's iGPU and the RX 9070 is device 1. **Use `--gpu 0` if your CPU has no iGPU.** |
| `--drafter dflash2 --spec 6 --draft-conf 0.5` (default) | The fastest setting measured. Falls back to MTP if the DFlash2 pack is missing. |
| `--drafter mtp` | Strata's own choice for this card (~127 tok/s). Use it as the safe fallback. |
| `--ctx 32768` (default) | Context length. |
| `--port 8090` (default) | Server port. |
| `--env K=V` | Passes any extra engine switch. |
| `-- <engine args>` | Passes arguments straight to `strata.exe`, e.g. `-- --ple-io direct` (`direct`, `mmap` or `ram`; default here `mmap`). |

## Linux

```bash
git clone --recurse-submodules https://github.com/itsmaclol/qwen4rx && cd qwen4rx
bash scripts/build-linux.sh            # TheRock ROCm wheels for gfx120X in toolchain/rocm-linux, then the engine
toolchain/rocm-linux/bin/python qwen4rx.py prepare --name iq2s --gguf <shard1.gguf> --ple <shard2.gguf>
toolchain/rocm-linux/bin/python qwen4rx.py serve --name iq2s --gpu 0
```

You need the `amdgpu` kernel driver with `/dev/kfd` access, which means your user must be in the `render` and `video`
groups. To download the model files on Linux, fetch the three files listed in `scripts/fetch-models.ps1` from Hugging
Face, or use `huggingface-cli download`. `get-dflash2.ps1` is a short script: its curl and `dflash2_pack.py` lines run
the same way in bash.

**Status:** the Linux engine compiles and starts (Ubuntu 26.04 under WSL2, ROCm 7.10 wheels), but it has **not been
run on a GPU** yet: WSL gives ROCm no `/dev/kfd`, so speed on native Linux is unmeasured. Reports welcome.
Under WSL, `scripts/wsl-build.sh` does the same build with a pip bootstrap for Pythons that lack `ensurepip`.

## Which model file

| Build | Size | Why |
|---|---|---|
| ISTA-DASLab GSQ-RCO **IQ2_S** | 13.4 GB | Every expert fits in 16 GB of VRAM, so no expert ever crosses PCIe. This is the speed build. |
| Unsloth **UD-IQ3_XXS** | 17.2 GB | Better quality, slower: part of the experts live in system RAM. |

Shard 2 (11.5 GB) is the model's n-gram (PLE) table. It is the same file for every Unsloth IQ1 to Q4 build, and the
engine reads it from disk.

## Known limits

- **First answers after a start** are ~10% slower, until the n-gram table is in the file cache.
- **DFlash2 stall:** Strata keeps DFlash2 off for gfx1201 because of an intermittent stall right after the prompt
  (11 of 50 starts on their builds). It was not seen here: 10 of 10 fresh starts and 80 requests, all clean
  (`scripts/startstress.py`). If a request ever hangs right after a start, restart the server or use `--drafter mtp`.
- **Windows commit charge:** the engine reserves its expert memory up front. With a small page file it can exit
  silently with `0xC0000409`. If that happens, make the page file larger (it can be on any drive).
- `--spec 0` is not possible with the native IQ pack (the engine needs `--spec >= 2`).
- `STRATA_HIP_FAST_DEC=1` changes the generated text on this card, so do not use it.

## How it got fast

In short (the details are in RESULTS.md):

1. **Every expert in VRAM.** The IQ2_S build plus Strata's native IQ expert kernels means decoding never waits on PCIe.
2. **DFlash2 on HIP.** RadixArk's block drafter proposes 6 tokens per step, and the target model checks them all in one pass.
3. **Native head for the drafter** (`STRATA_DF2_HEAD=native`). The drafter reuses the target's resident output head,
   so the head's cost per round drops from 2.8 ms to 0.99 ms (+12 to 14%).
4. **Draft confidence cut tuned for this card** (0.5 instead of 0.35), and the n-gram table read through a memory-mapped file.

## Repository layout

```
qwen4rx.py          prepare / serve / bench
scripts/            toolchain, build, download and test scripts
strata/             Strata engine (git submodule, pinned)
patches/            optional local change to Strata (see below)
results/            the raw benchmark and stall-test results behind RESULTS.md
```

`patches/strata-df2-head-split.patch` adds an experimental `STRATA_DF2_HEAD_SPLIT` switch to the drafter. It is off by
default and measured slower; it is included only so the experiment can be repeated (`git -C strata apply ../patches/...`).

## Credits and licenses

- **Engine:** [Strata](https://github.com/Niko1221/Strata), MIT. qwen4rx is a thin layer of build and serve tooling on top of it.
- **Model:** Qwen4-35B-A3B (Qwen license). The quantizations are by ISTA-DASLab (GSQ-RCO) and Unsloth.
- **Drafter:** [RadixArk/Qwen4-35B-A3B-Dflash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2), Apache-2.0.
- **Toolchain:** [portable-msvc.py](https://gist.github.com/mmozeiko/7f3162ec2988e81e56d5c4e22cde9977) by mmozeiko
  (downloads Microsoft's Build Tools, whose license you accept), and AMD's TheRock ROCm wheels.
- **qwen4rx's own scripts:** MIT ([LICENSE](LICENSE)).
