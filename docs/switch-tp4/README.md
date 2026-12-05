# Four DGX Sparks on a switch, TensorFold 1.3.10

This branch runs the recipe's `./start-tp4.sh` (four Sparks on a switch) on TensorFold v1.3.10. It was measured on
four GB10 machines (two ASUS GX10, two Acer GN100), each with one 200G link to a MikroTik CRS812 (RoCE v2, MTU 9000).

## What changed from main (6c55c20)

- **Engine:** TensorFold v1.3.10 (`45aae07b`).
  - The recipe's 1.3.0 patches are rebased (0001-0008: E4M3 KV on pages, reply cap, `TF_EXTRA_EOS` /
    `TF_THINK_OFF_SPLIT`, tool-call guard). Patches already upstream are dropped. `KV_SHARD` is not ported.
  - Prefill patches (0009-0015):
    - 0009: a PDL wait before the E4M3 latent write (a correctness fix).
    - 0010: 8-byte E4M3 key loads.
    - 0011: pipelined 4-bit EXL3 prompt expert tiles (upstream #4701).
    - 0012: two-stage packed prompt blocks.
    - 0013: 4,096-row prompt chunks.
    - 0014: no target-MTP prompt pass beside DFlash2 (upstream #4695).
    - 0015: prompt pairing beside DFlash2 (a port of chai-md's recipe PR).
- **Launchers:**
  - Ranks share a secret. TensorFold 1.3.8 and later refuse multi-host ranks without one.
  - `ROCE_MESH=on` passes `TF_ROCE=1` on a switch, which turns on the engine's one-shot RDMA all-gather at four ranks.
  - `PREFILL_REDUCE` accepts `split`.

## Settings used

`scripts/local.sh` keeps the defaults (`PARALLEL=8`, `CONTEXT=auto`, `KV=fp8`, `DENSE=q8`, `HEAD=q8`, DFlash2) plus:

```sh
ROCE_MESH=on
export TF_GLM_DRAFT_SPLIT=1
PREFILL_REDUCE=ring
```

On every Spark, `~/.cache/aevonix-glm53/zig-home/home/.nccl.conf` contains `NCCL_ALGO=Ring` and
`NCCL_IB_MERGE_NICS=0`. This file is the ranks' `$HOME`; `NCCL_ALGO` is a launcher-managed name, so exporting it has
no effect.

## Results (published EXL3 weights; sparkDash decode protocol, `sparkdash_decode.py`; cold prefill, `prefill.py`)

| | This branch, switch | README, switchless ring (old engine) |
|---|---|---|
| 1 stream | 68-78 tok/s (sampling spread; median ~73) | 77.2 |
| 2 streams | 96-101 | 98.0 |
| 4 streams | 126-130 | 134.3 |
| 8 streams | 153-158 | 172.7 |
| Prefill, ~16K tokens | **1,893** | 1,794 |
| Prefill, ~64K tokens | **2,038** | 1,919 |

- **Correctness:** a 32K-token prompt with a planted fact is answered correctly with thinking off and on, and on a
  prompt-cache hit. Token hashes are byte-identical with `TF_GLM_PROMPT_PAIR` on and off, and across `ring` and
  `split`.
- **Where a switch wins and loses:**
  - It wins on hops. The engine's RDMA all-gather reaches every rank in one step, where a ring takes three.
  - It loses bandwidth. Each Spark has one 200G port instead of two, which shows at 4-8 streams. Two links per Spark
    on the switch should close that gap.
- **Settings that didn't help here:**
  - `TF_GLM_DRAFT_NOISE`
  - `TF_GLM_MOE_DIRECT`
  - `TF_GLM_DRAFT_CONFIDENCE=0.4`
  - `TF_ROCE_MAX_KB=256`
  - Lifting the GB10 clock cap
  - `split` beat `ring` at 16K (2,013) but lost at 64K (1,586).

## Credits

- Recipe: Mia's AI Lab.
- Engine: TensorFold by Ash Hart and contributors.
- Prefill patches: chai-md (recipe PRs #80-#86) and MaverickKB (TensorFold #4701, #4695).

All of it is Apache-2.0; see LICENSE and NOTICE.md.
