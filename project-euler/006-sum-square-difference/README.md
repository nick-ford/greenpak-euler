# Project Euler 006 — Sum Square Difference (SLG46826V Hardware Solver)

> Find the difference between the sum of the squares of the first one hundred natural numbers and the square of the sum.

## Hardware Architecture (Nested 2D Vernier + Glitch-Free Diagonal Phase-Shift Mask)

Expanding the target expression directly into a 2D sum of unit pulses:

$$\left(\sum_{a=1}^{N} a\right)^2 - \sum_{a=1}^{N} a^2 = \sum_{b=1}^{N} \sum_{y=1}^{b} \sum_{\substack{a=1 \\ a \neq b}}^{N} a$$

The SLG46826V evaluates this triple sum autonomously with zero multipliers and zero adders using two nested Vernier beat-frequency pulse generators plus a single phase-shifting diagonal mask counter at `OSC2 / 2 = 12.5 MHz`:

1. **Inner Vernier (`CNT5 /100`, `CNT6 /101` on `OSC2_25M`)**:
   - Generates `win_a` (`DFF2`) of descending widths `a = 100, 99, ..., 1` across each `100 × 101 = 10,100`-cycle sweep (`∑ a = 5,050` pulses per sweep).
   - `inner_done = (~OSC2_OUT) & CNT5_OUT & CNT6_OUT` (`LUT3_11`, embedded inside `MF5`) fires cleanly on the falling half-cycle once per `10,100` cycles, eliminating any `CNT5`/`CNT6` overlap glitch and giving `40 ns` setup/hold margin to the outer stage.
2. **Outer Vernier (`CNT3 /100`, `CNT1 /101` clocked by `inner_done`)**:
   - Generates `win_b` (`DFF7`) of ascending widths `b = 1, 2, ..., 100` sweeps across `10,100` sweeps (`102,010,000` total cycles).
   - Intersecting `win_a & win_b` emits exactly `(∑_{i=1}^{100} i)^2 = 25,502,500` pulses.
3. **Glitch-Free Diagonal `a == b` Mask (`CNT7 /100` + `MF6/LUT3_12`)**:
   - `diag_clk = CNT1_OUT ? CNT5_OUT : CNT6_OUT` (`LUT3_12`, embedded inside `MF6`) clocks `CNT7`.
   - Because `CNT1_OUT` only switches at `inner_done` where `CNT5_OUT == CNT6_OUT == 1`, the 2:1 clock mux is **100% glitch-free** on silicon.
   - During normal sweeps (`CNT1_OUT = 0`), `CNT6_OUT` (`/101`) delivers exactly `100` edges per `10,100`-cycle sweep (`0 mod 100` phase shift, holding `CNT7` locked onto slot `a = b`).
   - During each `CNT1_OUT = 1` sweep (once between `b` and `b + 1`, including `s = 0`), `CNT5_OUT` (`/100`) delivers `101` edges (`+1` extra clock → `-1` phase shift on down-counter `CNT7`), stepping the masked slot through `a = 1` for `b = 1`, `a = 2` for `b = 2`, …, `a = 100` for `b = 100` and removing exactly `∑ b^2 = 338,350` pulses!
4. **32-bit I²C-Readable Hardware Accumulator (`CNT0 + CNT2 + CNT4`)**:
   - `acc_clk = (~OSC2_OUT) & win_a & win_b & (~CNT7_OUT)` (`LUT3_6` + `LUT2_3`) clocks the 32-bit counter chain (`CNT0` `0x7C..0x7D`, `CNT2` `0x7E`, `CNT4` `0x7F`), accumulating `25,164,150` exact pulses.
5. **Synchronous Sticky Halt (`DFF8`)**:
   - Uses `I2C_VIRT2` as active-low DFF `nRST` (`0x40` reset, `0xA0` run), freeing `LUT2_0` for `d_done = done | (started & CNT1_OUT & CNT3_OUT)`.
   - `DFF8` latches `done = 1` synchronously on `OSC2_OUT`, freezing `CNT0` (`KEEP = done`), halting `OSC2`, and lighting `IO6` (Pin 10).

## Verified Silicon & Resource Metrics

- **Live Silicon Answer**: **`25164150`** (`0x017FF976`; `CNT0 = 0xF976`, `CNT2 = 0x81` → `mid8 = 0x7F`, `CNT4 = 0xFF` → `hi8 = 0x01`) — exact match!
- **Solve Cycles**: `102,010,001` cycles (`~8.16 s` silicon compute @ `12.5 MHz` `OSC2/2`; `13.29 s` measured wall+poll time)
- **Resources**: `9 / 19` LUTs, `4 / 17` DFFs, `8 / 8` Counters, `1 / 3` Oscillators, `1 / 15` GPIOs (`IO6`), `51 / 96` Matrix routes
- **Bitstream Size**: `256` bytes (`2,048` bits)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation (N=5, N=10, full N=100 check)
./query.py         # RAM-load (0 NVM wear), run autonomously on silicon, and read I2C counters
```
