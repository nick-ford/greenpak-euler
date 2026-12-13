# Project Euler 001 — Multiples of 3 or 5 (SLG46826V Hardware Solver)

> If we list all the natural numbers below 10 that are multiples of 3 or 5, we get 3, 5, 6 and 9. The sum of these multiples is 23.
> Find the sum of all the multiples of 3 or 5 below 1000.

## Hardware Architecture (Vernier Beat-Frequency Pulse Accumulator)

The **SLG46826V** has **8 hardware counters** (1 × 16-bit + 7 × 8-bit) and **19 LUTs / 17 DFFs**, with no multipliers, no multi-bit adders, and no general-purpose RAM. Instead of building a 24-bit ripple-carry adder (which would exceed the entire chip's LUT budget), this solver computes the exact sum autonomously inside a single SLG46826V using a **Vernier beat-frequency pulse stream**:

1. **Period-1000 Counter (`CNT6 /10` → `CNT7 /100`)**:
   - Generates a 1-cycle `b_pulse` (`LUT3_13`, embedded inside `MF7`) at `t = 989 + 1000k`.
2. **Period-999 Counter (`CNT1 /9` → `CNT5 /111`)**:
   - Generates a 1-cycle `a_pulse` (`LUT3_7`, embedded inside `MF1`) at `t = 989 + 999k`.
3. **Exact Phase Alignment**:
   - Because `10 × 99 = 9 × 110 = 990`, both chains fire simultaneously at `t = 989` (`k = 0`).
   - On every frame `k = 0..998`, `window` (`DFF4`) turns ON at `b_pulse` (`989 + 1000k`) and OFF at `a_pulse` (`989 + 999(k+1)`), staying HIGH for **exactly `n = 999 - k` clock cycles** (`n = 999, 998, ..., 1`).
4. **Mod-3 & Mod-5 Divisibility**:
   - `frame_step` (`LUT3_12`, embedded inside `MF6`) clocks `CNT3` (mod-3) + `DFF6` (1-frame phase align, `init = 1`) and `CNT4` (mod-5) once per frame.
   - `acc_en = window & (div3 | div5)` (`LUT3_6`) gates `OSC2` (`25 MHz`) into the accumulator.
5. **24-bit I²C-Readable Hardware Accumulator**:
   - `CNT0` (16-bit UP counter, I²C `0x7C..0x7D`) holds `sum[15:0]`.
   - `CNT2` (8-bit carry down-counter clocked by `CNT0_OUT`, I²C `0x7E`) holds `255 - sum[23:16]`.
6. **Autonomous Halt & DONE LED**:
   - At `k = 999` (`t = 999,989`, `~40.0 ms` @ `25 MHz`), `a_pulse` and `b_pulse` coincide again, latching `done` (`DFF3 = 1`), disabling `OSC2` via hardware `OSC2_EN`, and lighting `IO6` (Pin 10).

## Resource Utilization

- **Counters**: `8 / 8` (`CNT0` 16-bit + `CNT1..CNT7` 8-bit)
- **LUTs**: `10 / 19` (`LUT2_0..3`, `LUT3_4..7`, `LUT3_12..13`)
- **DFFs**: `4 / 17` (`DFF3..6`)
- **Oscillators**: `1 / 3` (`OSC2` @ `25 MHz`, hardware-gated)
- **GPIOs**: `1 / 15` (`IO6` DONE LED)
- **Expected Answer**: `233168` (`0x038ED0` → `CNT0 = 0x8ED0`, `CNT2 = 0xFC`)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation
./build.sh load    # Load into volatile RAM (0 NVM wear)
./query.py         # Trigger autonomous solve and read 24-bit I2C counter result
```
