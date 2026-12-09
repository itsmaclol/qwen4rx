# Results (this PC only)

RX 9070 XT 16 GB (gfx1201, HIP device 1), Ryzen iGPU as device 0, Windows 11, AMD TheRock ROCm 10.2 nightly
(`toolchain/rocm`), Strata pinned at `3c18849d1`, model **GSQ-RCO IQ2_S** (`prepare --name iq2s`), data on an NVMe SSD (G:),
`--ple-io mmap`, 32K context, int8 KV.

`qwen4rx.py bench`: 3 code + 3 prose prompts, greedy, `reasoning_effort: off`, up to 600 tokens, two passes. Decode tok/s is the
engine's own timing. Every answer's md5 is compared with the MTP spec-3 run: **"same as MTP" 12/12 means the speed
setting did not change a single token.**
"cold" is the first pass after the server starts (the 11.5 GB n-gram/PLE table is not yet in the file cache), "warm" is the second.

## Headline

| setting | code | prose | all | prose cold | prose warm | code warm | same as MTP |
|---|---|---|---|---|---|---|---|
| MTP, spec 3 (Strata's choice for gfx1201) | 146.6 | 110.7 | 127.4 | 110.4 | 110.9 | 145.5 | 12/12 |
| DFlash2, spec 6, conf 0.5 (pruned head) | 207.0 | 121.5 | 152.2 | 120.7 | 123.5 | 209.0 | 12/12 |
| **DFlash2, spec 6, conf 0.5, native head** | **228.2** | **133.4** | **173.6** | 124.5 | **143.1** | **241.5** | 12/12 |
| DFlash2, spec 8, conf 0.5, native head | 234.9 | 136.8 | 175.8 | 134.7* | 139.2 | 239.8 | 12/12 |

\* spec 8 ran straight after spec 6, so its "cold" pass was already warm; on the warm passes spec 6 is equal or better.

Conf sweep with the native head, one session, in this order (a throw-away start first, then conf 0.5 again last as the
same-session reference):

| setting | code | prose | all | prose 1st pass | prose 2nd pass | same as MTP |
|---|---|---|---|---|---|---|
| spec 6, conf 0.5 (warm-up start, right after the stall runs) | 215.4 | 129.1 | 164.3 | 115.4 | 141.3 | 12/12 |
| spec 6, conf 0.65 | 232.4 | 136.6 | 173.8 | 135.5 | 137.6 | 12/12 |
| spec 6, conf 0.8 | 217.1 | 128.4 | 165.4 | 127.1 | 129.8 | 12/12 |
| **spec 6, conf 0.5 (shipped default)** | **240.8** | **142.8** | **180.2** | 142.6 | 143.0 | 12/12 |

Run-to-run spread for one setting is ~5-10 % (the first pass after heavy disk use is the slowest), so 0.5 and 0.65 are
level; 0.8 is worse. Warm, the shipped default does **code ~241, prose ~143, overall ~180 tok/s**.

So: code 230-240 tok/s, prose ~125 (cold) to ~143 (warm), overall median 174-180. **Prose does not reach 150.**
Prose is limited by how many drafted tokens the target accepts (~1.7-2 a window against ~5 for code), not by the drafter's
cost any more: a window is ~10 ms of verify plus ~3.5 ms of drafting.

## Against LM Studio (same PC, same 6 prompts, `scripts/lms-bench.ps1`)

LM Studio (app name "Bionic" on this PC), llama.cpp Vulkan runtime 2.86.1, 8K context, 1 slot. Its tok/s is tokens / wall
time (the prompts are ~40 tokens, so prompt time is negligible). The Qwen4-35B files are the very same IQ2_S GGUF,
shown to LM Studio through a junction (`scripts/lms-junction.ps1`).

| engine, model | placement | code | prose |
|---|---|---|---|
| LM Studio, Qwen4-35B-A3B IQ2_S | automatic (4.7 GB on the card, rest on CPU) | 13.0-13.8 | - |
| LM Studio, Qwen4-35B-A3B IQ2_S | `--gpu max` | 34.7-35.1 | 35.4 |
| LM Studio, Qwen3.8 27B Q2_K_P (dense) | defaults / `--gpu max` + 1 slot + its MTP | 15.6-16.9 | 16.6 |
| **qwen4rx, Qwen4-35B-A3B IQ2_S** | everything resident, DFlash2 | **~241** | **~143** |

Same model, same card: **~5x LM Studio's best setting on prose, ~7x on code**, and ~13x its automatic setting.

## What moved the number

| step | effect |
|---|---|
| ROCm runtime from the same TheRock build as the compiler (`bundle-runtime.ps1`) | needed for a stable start |
| gfx1201 env set (`STRATA_ATTN_LANECELL=0`, `STRATA_SPEC_COST=1`, `STRATA_ROUTE_WIN=1`, `STRATA_VERIFY_ASYNC_LAUNCH=1`) | MTP 127 tok/s all-median |
| data on an NVMe SSD + `--ple-io mmap` | the n-gram table is read at random each token: an HDD is unusable |
| DFlash2 block drafter (RadixArk pack q4_0-selq4, `get-dflash2.ps1`), started with `"drafting": "manual"` | 127 -> 152 |
| `STRATA_DF2_HEAD=native` (drafter head on the target's resident head instead of its pruned 106K-row copy) | drafter head 2.80 -> 0.99 ms a round, 152 -> 174 |

## Drafter stage profile (`scripts/df2profile.py`, `STRATA_DF2_PROFILE=1`, ms per drafting round)

| variant | head (native_mmvq) | whole round | decode (400 tok, direct engine run) |
|---|---|---|---|
| pruned head (default) | 2.80 | 5.36 | 167.9 |
| pruned head, own copy (`STRATA_DF2_SHARE_HEAD_OFF=1`) | 2.80 | 5.36 | 167.9 |
| **native head (`STRATA_DF2_HEAD=native`)** | **0.99** | **3.55** | **187.8** |
| head as 1-column launches (`STRATA_DF2_HEAD_SPLIT=1`, our patch) | 13.74 | 16.19 | 108.6 |
| `STRATA_DF2_HEAD_SPLIT=2 / 3 / 4` | 8.31 / 5.54 / 5.47 | | 130.1 / 148.9 / 149.5 |

The rest of the round: attention 0.43, down-proj 0.38, the q/k/gate projections ~0.25 each, norms/quantization ~0.15 each.

## Tried and rejected

| setting | result |
|---|---|
| `STRATA_HIP_FAST_DEC=1` (RDNA decode kernels) | 0/12 answers identical to MTP, no speed gain: rejected |
| `STRATA_DF2_FORK=1` | -7 % (all 143 vs 154) |
| `STRATA_DF2_PRIO=1` | no change |
| DFlash2 conf 0.2 / 0.35 | slightly below 0.5 |
| DFlash2 conf 0.65 / 0.8 (native head) | 0.65 level with 0.5, 0.8 worse |
| reading the whole n-gram table into the file cache at start | not done: 31 GB RAM with ~6 GB free while serving and the commit limit within 0.7 GB; it would only push other programs out |
| DFlash2 spec 4 | 150 all-median, below spec 6 |
| `STRATA_DF2_HEAD_SPLIT` (head in smaller launches) | every split slower; the patch stays off by default |
| `--spec 0` (no drafter) | the native IQ pack needs `--spec >= 2`: no plain-decode baseline is possible |
| `STRATA_DF2_SKIP=attn/mlp/qkvo/head/small` | diagnostics only: wrecks the drafts (75-96 tok/s), text still identical |

## DFlash2 prompt stall (Strata's reason for not using DFlash2 on gfx1201 by default)

Strata's note: on 0.2.11, 11 of 50 gfx1201 engine starts never got past the prompt. `scripts/startstress.py` starts the server
fresh N times with the shipped DFlash2 config and runs `scripts/stalltest.py` on each start (a tiny first request, two ~3.4K and
two ~13.3K-token unique prompts, and a 4-turn chat; a request over 300 s, a wall time more than 3 s over the engine's own, or a
prompt read under 200 tok/s counts as a stall). Results: see below.

**10 of 10 fresh starts clean, 0 stalls in 80 requests** (`results/stall/`): load 17-20 s, first reply 0.20-0.23 s, the
client's wall time never more than 0.03 s over the engine's own, all 40 long-prompt answers on topic.
At Strata's reported rate (11 of 50 starts) ten clean starts in a row would happen by chance about 8 % of the time, so
this is good evidence the stall does not affect this build, not proof. The fallback is `--drafter mtp`.

## Long prompts (from the stall runs)

| prompt | prompt read | decode |
|---|---|---|
| ~3.4K tokens | 541-660 tok/s | 107-145 tok/s |
| ~13.3K tokens | 550-649 tok/s | 108-139 tok/s |

## Linux

`scripts/build-linux.sh` builds the same engine (q4_lite, gfx1201, TheRock ROCm 7.10 wheels) on Ubuntu 26.04 under
WSL2: all 157 build steps pass and `strata --version` reports 0.1.78. Two fixes were needed: `HIP_PLATFORM=amd` for
TheRock's `hip-config.cmake`, and the wheels' `include/` on the compiler path for `hipblas/hipblas.h`. WSL gives ROCm
no `/dev/kfd`, so nothing has been run on the GPU under Linux yet: Linux speed is unmeasured.
