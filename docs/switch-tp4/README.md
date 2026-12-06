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
  - Four-rank decode patches (0016-0025), all opt-in and token-exact (32 of 32 greedy and seeded-sampled hashes
    identical at 1 and 8 streams):
    - 0016 `TF_GLM_GATHER_POST4=1`: fused RoCE gather post.
    - 0017 `TF_GLM_DFLASH2_ONE_SYNC=1`: one stream wait per DFlash2 round.
    - 0018 `TF_CUDA_HOST_WFE=1`: host waits park in aarch64 `WFET` instead of spinning, so the CPU runs cooler.
    - 0019 and 0024 `TF_GLM_SAMPLE_TOPK_GATHER=1`: top_k sampling gathers only the top-k rows.
    - 0020 fingerprint layout 27; 0021 DFlash2 result downloads wait through the engine's waiter (pairs with 0017
      and 0018); 0022, 0023 and 0025 tests and docs.
- **Launchers:**
  - Ranks share a secret. TensorFold 1.3.8 and later refuse multi-host ranks without one.
  - `ROCE_MESH=on` passes `TF_ROCE=1` on a switch, which turns on the engine's one-shot RDMA all-gather at four ranks.
  - `PREFILL_REDUCE` accepts `split`.

## Settings used

`scripts/local.sh` keeps the defaults (`PARALLEL=8`, `CONTEXT=auto`, `KV=fp8`, `DENSE=q8`, `HEAD=q8`, DFlash2) plus:

```sh
ROCE_MESH=on
PREFILL_REDUCE=ring
export TF_CUDA_HOST_WFE=1
export TF_GLM_DFLASH2_ONE_SYNC=1
```

`TF_GLM_DRAFT_SPLIT` is not needed: `TF_ROCE=1` already splits the drafter.

On every Spark, `~/.cache/aevonix-glm53/zig-home/home/.nccl.conf` contains `NCCL_ALGO=Ring` and
`NCCL_IB_MERGE_NICS=0`. This file is the ranks' `$HOME`; `NCCL_ALGO` is a launcher-managed name, so exporting it has
no effect.

## Results (published EXL3 weights; sparkDash decode protocol, `sparkdash_decode.py`; cold prefill, `prefill.py`)

Final run on the served settings (2,400 MHz under the thermal guard, `TF_CUDA_HOST_WFE=1`, `TF_GLM_DFLASH2_ONE_SYNC=1`):
medians of 6 runs at 1 stream and 4 at 2, 4 and 8 streams, range in brackets.

| | This branch, switch | README, switchless ring (old engine) | |
|---|---|---|---|
| 1 stream | 74.7 (70.8-82.0) | 77.2 | -3% |
| 2 streams | **103.5** (101.0-107.8) | 98.0 | +6% |
| 4 streams | 131.2 (129.0-134.0) | 134.3 | -2% |
| 8 streams | 163.8 (162.8-167.3) | 172.7 | -5% |
| Prefill, ~16K tokens | **2,003** | 1,794 | +12% |
| Prefill, ~64K tokens | **2,170** | 1,919 | +13% |

Clock sweep on the same build (medians at 1 / 4 / 8 streams): no cap 72.1-73.3 / 131.5-131.8 / 165.5-169.3;
2,400 MHz 75.2-75.8 / 129.0-130.9 / 164.8-167.7. Decode doesn't follow the clock.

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
  - Lifting the GB10 clock cap past 2,400 MHz. Decode waits on the network, not the GPU; with no cap the hottest
    ACPI zone passed 86 C within about 4 minutes of benchmark load. `TF_CUDA_HOST_WFE=1` lowers the sustained
    plateau at 2,400 MHz from 88 C (rising) to 82-83 C.
  - Individually, patches 0016, 0019 and `TF_ROCE_STAGGER=1` are within run-to-run noise.
  - `split` beat `ring` at 16K (2,013) but lost at 64K (1,586).

## Credits

- Recipe: Mia's AI Lab.
- Engine: TensorFold by Ash Hart and contributors.
- Prefill patches: chai-md (recipe PRs #80-#86) and MaverickKB (TensorFold #4701, #4695).

All of it is Apache-2.0; see LICENSE and NOTICE.md.

## Thermal guard (optional)

`thermal/gb10-thermal-guard` with `thermal/gb10-thermal-guard.service` keeps a Spark at `CAP_HIGH` (2,400 MHz) while
it is cool, drops it to `CAP_SAFE` (2,000 MHz) as soon as the hottest ACPI zone passes 86 C, and raises it again
after 5 minutes below 76 C. Settings go in `/etc/default/gb10-clock`. GB10s that run hot under sustained load can
hard-power-off; set limits for your own cooling.
