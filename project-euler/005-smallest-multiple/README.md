# Project Euler 005 — Smallest Multiple (SLG46826V Hardware Solver)

> 2520 is the smallest number that can be divided by each of the numbers from 1 to 10 without any remainder.
> What is the smallest positive number that is evenly divisible by all of the numbers from 1 to 20?

## Hardware Architecture (Parallel 5-Counter Hardware Divisibility Search)

Instead of computing prime powers or GCDs in software, this design executes a **100% autonomous brute-force divisibility search** across `n = 1, 2, 3, ...` inside a single SLG46826V at `OSC2 / 2 = 12.5 MHz` (`80 ns` period for generous silicon timing margin):

1. **Five Parallel Hardware Modulo Counters (Covering All Divisors `1..20`)**:
   - `CNT1` (`data = 143`, period `144 = 16 × 9`): tests divisibility by `2, 3, 4, 6, 8, 9, 12, 16, 18`
   - `CNT3` (`data = 34`, period `35 = 5 × 7`): tests divisibility by `5, 7, 10, 14, 15, 20`
   - `CNT5` (`data = 142`, period `143 = 11 × 13`): tests divisibility by `11, 13`
   - `CNT6` (`data = 16`, period `17`): tests divisibility by `17`
   - `CNT7` (`data = 18`, period `19`): tests divisibility by `19`
   - All five counters clock directly from `OSC2_25M` (`/2 = 12.5 MHz`) in `cnt_high` mode and reset to `Q = 0` (`OUT = 1`), asserting `OUT = 1` simultaneously on every common multiple `n`.
2. **Zero-Overshoot Candidate Counter (`32-bit` I²C-Readable)**:
   - `CNT0` (16-bit UP counter, `data = 0` wrap per Datasheet Fig. 48, I²C `0x7C..0x7D`): holds `n[15:0]`.
   - `CNT2` (8-bit carry down-counter on `CNT0_OUT`, I²C `0x7E`): holds `(256 - n[23:16]) & 0xFF`.
   - `CNT4` (8-bit carry down-counter on `CNT2_OUT`, I²C `0x7F`): holds `(256 - n[31:24]) & 0xFF`.
3. **Glitch-Free Stop & Freeze**:
   - `DFF7` (`started`) latches `1` on `t = 1` when `CNT7_OUT` exits its reset state (`1 → 0`), suppressing the trivial `n = 0` match.
   - A 3-LUT AND tree (`LUT3_0`, `LUT3_1`, `LUT3_2`) computes `d_done = done | (started & CNT1 & CNT3 & CNT5 & CNT6 & CNT7)`.
   - `d_done` drives `CNT0_KEEP` directly (freezing `CNT0` on the exact cycle `n = 232,792,560` with zero `+1` overshoot) and is latched synchronously by `DFF6` (`done`), disabling `OSC2` via `OSC2_EN` and illuminating `IO6` (Pin 10).

## Verified Silicon & Resource Metrics

- **Live Silicon Answer**: **`232792560`** (`0x0DE021F0`; `CNT0 = 0x21F0`, `CNT2 = 0x20` → `mid8 = 0xE0`, `CNT4 = 0xF3` → `hi8 = 0x0D`) — exact match!
- **Solve Cycles**: `232,792,560` cycles (`~18.6 s` silicon compute @ `12.5 MHz` `OSC2/2`; `27.33 s` measured wall+poll time)
- **Resources**: `6 / 19` LUTs, `2 / 17` DFFs, `8 / 8` Counters, `1 / 3` Oscillators, `1 / 15` GPIOs (`IO6`)
- **Bitstream Size**: `256` bytes (`2,048` bits)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation (1..10 & 16-bit wrap)
./query.py         # RAM-load (0 NVM wear), run autonomously on silicon, and read I2C counters
```
