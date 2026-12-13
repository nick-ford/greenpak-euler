# Project Euler 001 — Multiples of 3 or 5 (SLG46826V Hardware Solver)

> If we list all the natural numbers below 10 that are multiples of 3 or 5, we get 3, 5, 6 and 9. The sum of these multiples is 23.
> Find the sum of all the multiples of 3 or 5 below 1000.

## Hardware Architecture (Dual-`CNT_END` Vernier Beat-Frequency Pulse Accumulator)

The **SLG46826V** has **8 hardware counters** (`1 × 16-bit` + `7 × 8-bit`) and **19 LUTs / 17 DFFs**, with no multipliers, no multi-bit adders, and no general-purpose RAM. Instead of building a 24-bit ripple-carry adder (which would exceed the entire chip's LUT budget), this solver computes the exact sum autonomously inside a single SLG46826V using a glitch-free **Vernier beat-frequency pulse stream**:

1. **Period-1000 Chain (`CNT6 /10` → `CNT7 /100` via `CNT_END`)**:
   - On SLG46826V silicon, 8-bit counters in `cnt_high` reset to `Q = 0` (`OUT = 1`), then count down `DATA..0` every `DATA + 1` clocks.
   - `b_pulse = CNT6_OUT & CNT7_OUT` (`LUT3_13`, embedded inside `MF7`) fires for 1 clock cycle at `t = 1000m` (zero glitches!).
2. **Period-999 Chain (`CNT4 /9` → `CNT5 /111` via `CNT_END`)**:
   - `a_pulse = CNT4_OUT & CNT5_OUT` (`LUT3_11`, embedded inside `MF5`) fires for 1 clock cycle at `t = 999m` (zero glitches!).
3. **Vernier Window (`m = 1, 2, ..., 999`)**:
   - On every frame `m = 1..999`, `window` (`DFF4`) opens at `a_pulse` (`t = 999m`) and closes at `b_pulse` (`t = 1000m`), staying HIGH for **exactly `1000m - 999m = m` clock cycles**.
4. **Zero-Overhead Mod-3 & Mod-5 Divisibility**:
   - `CNT3` (`data = 2`, mod-3) and `CNT1` (`data = 4`, mod-5) are clocked directly by `CNT5_OUT` (rising once per frame at `t = 999m`). Because they reset to `0`, `CNT3_OUT == 1` iff `m % 3 == 0` and `CNT1_OUT == 1` iff `m % 5 == 0` with zero phase-alignment flip-flops!
   - Glitch-free clock gate `acc_clk = (~OSC1_OUT) & window & (CNT3_OUT | CNT1_OUT)` (`LUT2_3` + `LUT3_6`) clocks the accumulator cleanly on the inactive half-cycle.
5. **24-bit I²C-Readable Hardware Accumulator**:
   - `CNT0` (16-bit UP counter, `data = 0` wrap per Datasheet Fig. 48, `KEEP = done`, I²C `0x7C..0x7D`) holds `sum[15:0]`.
   - `CNT2` (8-bit carry down-counter clocked by `CNT0_OUT`, I²C `0x7E`) holds `(256 - sum[23:16]) & 0xFF`.
6. **Synchronous Sticky Halt & DONE LED**:
   - At `t = 999,000` (`487.8 ms` @ `2.048 MHz`), `a_pulse & b_pulse` coincide with `started = 1` (`DFF5`).
   - `DFF3` (`done`) samples `d_done = done | done_trig` (`LUT3_12`, embedded inside `MF6`) synchronously on `OSC1_OUT` at `t = 999,001`, freezing `CNT0` via `KEEP`, shutting down `OSC1` via hardware `OSC1_EN`, and lighting `IO6` (Pin 10).

## Verified Silicon & Resource Metrics

- **Live Silicon Answer**: **`233168`** (`CNT0 = 0x8ED0` [`36560`], `CNT2 = 0xFD` [`253` → `high8 = 3`]) — matches simulation bit-for-bit!
- **Solve Cycles**: `999,001` cycles (`487.79 ms` @ `2.048 MHz` internal `OSC1`)
- **Resources**: `10 / 19` LUTs, `3 / 17` DFFs, `8 / 8` Counters, `1 / 3` Oscillators, `1 / 15` GPIOs (`IO6`), `49 / 96` Matrix routes
- **Bitstream Size**: `256` bytes (`2,048` bits)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation
./query.py         # RAM-load (0 NVM wear), run autonomously on silicon, and read I2C counters
```
