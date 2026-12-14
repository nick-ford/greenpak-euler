# Project Euler 028 — Number Spiral Diagonals (SLG46826V Hardware Solver)

> Starting with the number 1 and moving to the right in a clockwise direction, a 5 by 5 spiral is formed.
> It can be verified that the sum of the numbers on the diagonals is 101.
> What is the sum of the numbers on the diagonals in a 1001 by 1001 spiral formed in the same way?

## Hardware Architecture (2D Ascending Triangular Vernier + `PGen` 5-Zero Guard Band + Force Power-Down)

A `(4N + 1) × (4N + 1)` clockwise spiral has `2N` concentric rings (`N = 250` → `500` rings → `1001 × 1001`). The four corners of ring `r` sum to `16r² + 4r + 4`. Grouping consecutive ring pairs `(2a - 1, 2a)` for `a = 1..250`:

$$\text{Ans}(250) = 1 + \sum_{a=1}^{250} (128a^2 - 48a + 20) = 1 + 20 \cdot 250 + 80 \sum_{a=1}^{250} a + 128 \sum_{a=1}^{250} a(a - 1) = 669{,}171{,}001$$

The **SLG46826V** evaluates this exact sum autonomously over `~2.008 billion` clock cycles at `OSC2 / 2 = 12.5 MHz`:

1. **`/128` Prescaler & PVT-Immune `+1` Spiral Center (`CNT1 /32` inverted + `RIPP_CNT /4` + `PGen 0x83FE`)**:
   - `CNT1` (`data = 7`, `OSC2_25M_DIV4`, `invert_out = True`) holds `CNT1_OUT = 0` for `4` startup cycles (`cyc = 1..4`) before rising `0 → 1` to advance `RIPP_CNT` from `00 → 01`.
   - `PGen` (`16`-bit `0x83FE`: `D[15] = 1`, **`D[14..10] = 00000` guard band**, `D[9..1] = 1`, `D[0] = 0`, `10` ones total) emits **exactly `+1` single pulse** during the `4`-cycle startup window (landing dead-center inside the 5-zero guard band!) and **exact `+20` pulses** during every subsequent `32`-cycle `inner_done` (`r = 00`) window (`1 + 250 × 20 = 5,001`).
   - `MF1/LUT3_7` generates glitch-free `slow_clk = r1 & r0 & (~CNT1_OUT)` (`4` cycles wide, once per `128` clocks).
2. **Ascending Inner Vernier (`CNT5 /251`, `CNT6 /250`) + Deglitch Filter**:
   - `d_win_a = (~CNT5_OUT) & (CNT6_OUT | win_a)` (`LUT3_0`, state latched into `DFF2` on `CNT1_OUT`) generates ascending windows `a = 1, 2, ..., 250` and stays `0` during `inner_done`.
   - The standalone `EDET_FILTER` (`invert = True`, `~52 ns` spike rejection) produces deglitched `~inner_done`, rejecting any `~3 ns` overlap runt at `t = 250²`, resetting `DFF6` (`in_upper`), and clocking `CNT3` (`/251`) right after sweep `250`'s `+20` completes.
3. **Diagonal & Upper-Triangle Accumulator (`CNT7 /250` on `CNT_END` + `MF7/LUT3_13`)**:
   - Across `250` sweeps, each `a ∈ 1..250` sees `CNT7_OUT = 1` once (`80/128 = 10/16` via `PGen 0x83FE` → `∑ 80a`) and `in_upper & ~CNT7_OUT` exactly `a - 1` times (`128/128` → `∑ 128a(a - 1)`), totaling `∑ (128a² - 48a)`.
4. **32-bit I²C-Readable Accumulator (`CNT0 + CNT2 + CNT4`) + `OSC2` Matrix Force Power-Down**:
   - `CNT0` clocks on `OSC2_25M` with `KEEP = not_acc_en` (`LUT3_4`), and `OSC2` (`matrix_pd = True`, `bit 1033 = 0`, `OSC2_EN = (~VIRT0) | done`) halts dead cold when `done` (`DFF8`) asserts.

## Verified Silicon & Resource Metrics

- **Live Silicon Answer**: **`669171001`** (`0x27E2BD39`; `CNT0 = 0xBD39`, `CNT2 = 0x1E` → `mid8 = 0xE2`, `CNT4 = 0xD9` → `hi8 = 0x27`, `167.12 s` wall+poll) — bit-exact match across `~2.008 billion` clock cycles!
- **Solve Cycles**: `~2,008,000,000` cycles (`~160.6 s` silicon compute @ `12.5 MHz` `OSC2/2`)
- **Resources**: `8 / 19` LUTs, `3 / 17` DFFs, `8 / 8` Counters, `1` PGen, `1` Ripple Counter, `1` Deglitch Filter, `1 / 3` Oscillators, `1 / 15` GPIOs (`IO6`), `52 / 96` Matrix routes
- **Bitstream Size**: `256` bytes (`2,048` bits)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation (9x9, 17x17, full 1001x1001 check)
./query.py         # RAM-load (0 NVM wear), run autonomously on silicon, and read I2C counters
```
