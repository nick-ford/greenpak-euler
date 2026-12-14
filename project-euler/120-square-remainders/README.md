# Project Euler 120 — Square Remainders (SLG46826V Hardware Solver)

> Let $r$ be the remainder when $(a - 1)^n + (a + 1)^n$ is divided by $a^2$.
> For $3 \le a \le 1000$, find $\sum r_{\max}(a)$.

## Hardware Architecture (2D Ascending Triangular Vernier + `PGen` + Force Power-Down)

By the binomial theorem, $(a - 1)^n + (a + 1)^n \equiv 2 \pmod{a^2}$ for even $n$ and $\equiv 2na \pmod{a^2}$ for odd $n$, so $r_{\max}(a) = 2a \lfloor (a - 1)/2 \rfloor$. Grouping consecutive 4-tuples $(4m+1, 4m+2, 4m+3, 4m+4)$ for $m = 0 \dots 249$ (with $r_{\max}(1) = r_{\max}(2) = 0$) yields the exact positive-term decomposition:

$$\sum_{a=3}^{1000} r_{\max}(a) = \sum_{m=0}^{249} (64m^2 + 56m + 14) = 250 \cdot 14 + 56 \sum_{a=1}^{249} a + 64 \sum_{a=1}^{249} a^2$$

The **SLG46826V** evaluates this exact triple sum autonomously at `OSC2 / 2 = 12.5 MHz`:

1. **`/64` Prescaler & Free `56/64` Duty Cycle (`CNT1` + `RIPP_CNT`)**:
   - `CNT1` (`data = 7`, `OSC2_25M_DIV4`) divides by `32` (`4` cycles HIGH, `28` cycles LOW), so `~CNT1_OUT` naturally provides an exact `28/32 = 56/64` pulse density with zero extra logic!
   - `RIPP_CNT` (`COMBO3_6`, `/2`, clocked by `CNT1_OUT`) yields `r0`, and `MF1/LUT3_7` computes glitch-free `slow_clk = r0 & (~CNT1_OUT)` (`/64`).
2. **Ascending Inner Vernier (`CNT5 /250`, `CNT6 /249` on `slow_clk`)**:
   - `d_win_a = (~CNT5_OUT) & (CNT6_OUT | win_a)` (`LUT3_0`, state latched into `DFF2` on `CNT1_OUT` 28 cycles after `slow_clk` for zero hold-time races) generates ascending windows `a = 1, 2, ..., 249` and stays `0` during `inner_done`.
   - The standalone `EDET_FILTER` (`~52 ns` spike rejection) deglitches `inner_done = CNT5_OUT & CNT6_OUT`, rejecting any `~3 ns` overlap runt at `t = 249^2` while passing the `5.12 µs` real pulse cleanly.
3. **Upper-Triangle Diagonal Counter (`CNT7 /249` on `CNT_END` from `CNT6` + `DFF6`)**:
   - Because `CNT6` (`/249`) pulses `250` times per `249 × 250` sweep, `CNT7_OUT` advances by `-1` slot each sweep, setting `DFF6` (`in_upper`) at the exact start of `a = 249 - k` on sweep `k` (and `a = 249` on sweep `249`) and resetting at `inner_done` — accumulating every `a ∈ 1..249` **exactly `a` times** (`∑ 64a²`).
   - On sweep `0` (`CNT3_OUT = 1`), `rate_en` selects `~CNT1_OUT` (`56/64`), emitting `∑ 56a`.
4. **Constant `+14` Generator (`PGen`, `16`-bit `0x03F8`)**:
   - Pattern `0x03F8` (`7` ones per `16` clocks, padded with zeros at `D[0..2]` and `D[15..10]`) gated by `inner_done & (~r0)` emits **exact `14` pulses** on every `inner_done` tick (`250 × 14 = 3,500`).
5. **32-bit Accumulator (`CNT0 + CNT2 + CNT4`) + `OSC2` Matrix Force Power-Down**:
   - `CNT0` clocks directly on `OSC2_25M` with `KEEP = not_acc_en` (`LUT3_4`).
   - `OSC2` uses **Matrix Power-Down mode** (`bit 1033 = 0`, `OSC2_EN = (~VIRT0) | done`), immediately overriding counter auto-power-on to halt `OSC2` dead cold the instant `done` (`DFF8`) asserts.

## Verified Silicon & Resource Metrics

- **Live Silicon Answer**: **`333082500`** (`0x13DA6F84`; `CNT0 = 0x6F84`, `CNT2 = 0x26` → `mid8 = 0xDA`, `CNT4 = 0xED` → `hi8 = 0x13`, `87.12 s` wall+poll) — bit-exact match!
- **Solve Cycles**: `996,000,000` cycles (`~79.7 s` silicon compute @ `12.5 MHz` `OSC2/2`)
- **Resources**: `8 / 19` LUTs, `3 / 17` DFFs, `8 / 8` Counters, `1` PGen, `1` Ripple Counter, `1` Deglitch Filter, `1 / 3` Oscillators, `1 / 15` GPIOs (`IO6`), `52 / 96` Matrix routes
- **Bitstream Size**: `256` bytes (`2,048` bits)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation (n=4, n=7, full n=249 check)
./query.py         # RAM-load (0 NVM wear), run autonomously on silicon, and read I2C counters
```
