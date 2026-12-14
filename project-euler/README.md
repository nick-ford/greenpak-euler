# Project Euler on GreenPAK SLG46826V (Problems 001–150)

Each Project Euler problem lives in its own isolated directory (`NNN-<slug>/`) under `project-euler/`, containing:
- `design.py` — declarative SLG46826V hardware circuit compiled to a 256-byte (`2048`-bit) bitstream
- `test_sim.py` — self-checking cycle-accurate bitstream simulation
- `query.py` — zero-computation host reader over I²C (`SLG4DVKINTRO` USB HID or `/dev/i2c-*`)
- `build.sh` — subproject wrapper invoking `../../scripts/gp.sh`
- `README.md` — problem statement, hardware architecture, and verified silicon metrics

All computation executes strictly inside the **Renesas GreenPAK SLG46826V** programmable mixed-signal matrix (`19` LUTs, `17` DFFs shared across `19` macrocells, `1 × 16-bit` + `7 × 8-bit` counters, `16`-bit `PGen`, `3`-bit `Ripple Counter` / `16`-stage `Pipe Delay`, standalone `Deglitch Filter` & `Programmable Delay`, `2.048 kHz` / `2.048 MHz` / `25 MHz` oscillators, `0` B user RAM, `256` B NVM). Host `query.py` scripts perform **zero mathematical computation** — they only reset/start the chip, poll the hardware `DONE` bit, and read raw I²C counter registers.

## Hardware Feasibility Reality Check (GreenPAK vs. TinyFPGA BX)

| Metric | TinyFPGA BX (`iCE40LP8K`) | GreenPAK (`SLG46826V`) | Ratio |
| --- | --- | --- | --- |
| Logic Cells / LUTs | `7,680` 4-LUTs + FFs | `19` LUTs + `17` DFFs (shared across 19 macrocells) | `~400×` smaller |
| Writable Shift / FF State | `7,680` FFs | `17` DFFs + `16`-stage Pipe Delay (`33` bits absolute max) | `~230×` smaller |
| Hardware Counters | Soft logic | `1 × 16-bit` + `7 × 8-bit` (`72` bits total; `32` bits I²C-readable, static `DATA`) | Dedicated |
| On-Chip RAM / BRAM | `128 Kbit` (`16 KB`) BRAM | `0` general-purpose RAM (`256 B` I²C EEPROM, host-accessible only) | No internal SRAM |
| Bitstream Size | `135,100` bytes | `256` bytes (`2,048` bits) | `528×` smaller |
| Max Internal Clock | `48+ MHz` PLL | `25 MHz` RC oscillator (`OSC2`) / `2.048 MHz` (`OSC1`) | `~2×` slower |

## Verified Live-Silicon Hardware Solutions (`6` Verified Across Problems 001–150)

Every single solver below was compiled to a `256`-byte bitstream, passed cycle-accurate bitstream simulation, loaded into volatile RAM (`0` NVM wear), executed autonomously on the attached **SLG46826V-DIP**, and verified bit-exact against the official Project Euler answer:

| # | Project | Silicon Answer | Status | Clock | Solve Cycles | Silicon Time | LUTs | DFFs | CNTs | Special Cells |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **001** | [001-multiples-of-3-or-5](./001-multiples-of-3-or-5/) | `233168` (`0x038ED0`) | **Verified on Silicon** | `2.048 MHz` (`OSC1`) | `999,001` | `487.8 ms` | `10/19` | `3/17` | `8/8` | — |
| **005** | [005-smallest-multiple](./005-smallest-multiple/) | `232792560` (`0x0DE021F0`) | **Verified on Silicon** | `12.5 MHz` (`OSC2/2`) | `232,792,560` | `~18.6 s` (`27.3 s` wall) | `6/19` | `2/17` | `8/8` | — |
| **006** | [006-sum-square-difference](./006-sum-square-difference/) | `25164150` (`0x017FF976`) | **Verified on Silicon** | `12.5 MHz` (`OSC2/2`) | `102,010,001` | `~8.16 s` (`13.3 s` wall) | `9/19` | `4/17` | `8/8` | — |
| **019** | [019-counting-sundays](./019-counting-sundays/) | `171` (`0x00AB`) | **Verified on Silicon** | `2.048 MHz` (`OSC1`) | `6,061` | `2.96 ms` | `10/19` | `3/17` | `5/8` | `PGen`, `RippCnt`, `ProgDly` |
| **028** | [028-number-spiral-diagonals](./028-number-spiral-diagonals/) | `669171001` (`0x27E2BD39`) | **Verified on Silicon** | `12.5 MHz` (`OSC2/2`) | `~2,008,000,000` | `~160.6 s` (`167.1 s` wall) | `8/19` | `3/17` | `8/8` | `PGen`, `RippCnt`, `Filter`, `OSC2 PD` |
| **120** | [120-square-remainders](./120-square-remainders/) | `333082500` (`0x13DA6F84`) | **Verified on Silicon** | `12.5 MHz` (`OSC2/2`) | `996,000,000` | `~79.7 s` (`87.1 s` wall) | `8/19` | `3/17` | `8/8` | `PGen`, `RippCnt`, `Filter`, `OSC2 PD` |

## Project Euler 001–150 SLG46826V Silicon Feasibility Matrix

Under the strict **zero-host-computation / single-SLG46826V** rule (`19` shared macrocells, `33` absolute max writable FF + Pipe Delay bits, `0` B user RAM, `2,048`-bit NVM, static non-fabric-writable counter `DATA` registers, and `32`-bit I²C counter readback):

### Detailed Breakdown: Problems 001–010

| # | Problem | Answer (Width) | Status on 1× SLG46826V | Exact Hardware Architecture / Physical Silicon Limit |
| --- | --- | --- | --- | --- |
| **001** | Multiples of 3 or 5 | `233,168` (`18` b) | **Solved & Verified** | Dual-`CNT_END` Vernier beat-frequency pulse accumulator (`10` LUTs, `3` DFFs, `8` CNTs). |
| **002** | Even Fibonacci Numbers | `4,613,732` (`23` b) | **Infeasible (Nearest Miss)** | Bit-serial `E(k) = 4E(k-1) + E(k-2)` needs `≥ 42` mutable shift bits (`> 33` max FF+Pipe bits). A 3×24-bit Minsky down-counter machine fits the state in `CNT0..7` (`72` b), but unidirectional `CNT1..7` counters force a 4-phase negate-and-accumulate FSM (`~21` COMBO macrocells needed vs. `11` available once `MF0..7` hold all 8 counters). |
| **003** | Largest Prime Factor (`600,851,475,143`) | `6,857` (`13` b) | **Infeasible** | `40`-bit mutable quotient exceeds `33`-bit max FF+Pipe state; static counter `DATA` registers cannot perform dynamic trial division. |
| **004** | Largest Palindrome Product | `906,609` (`20` b) | **Infeasible** | Requires `10×10` multiplier, `6`-digit BCD palindrome check, and `20`-bit running max (`≥ 60` mutable bits `> 33`). |
| **005** | Smallest Multiple (`1..20`) | `232,792,560` (`28` b) | **Solved & Verified** | Parallel 5-counter divisibility search (`144, 35, 143, 17, 19`) + 32-bit I²C counter. |
| **006** | Sum Square Difference (`N=100`) | `25,164,150` (`25` b) | **Solved & Verified** | Nested 2D Vernier + glitch-free `CNT1 ? CNT5 : CNT6` diagonal `a == b` phase-shift mask. |
| **007** | 10,001st Prime | `104,743` (`17` b) | **Infeasible** | Trial division up to `√104743 = 323` requires `57` mutable bits (`17`b candidate + `17`b remainder + `9`b divisor + `14`b prime count `> 33`), and counter `DATA` registers are static. |
| **008** | Largest Product in a 1000-Digit Series | `23,514,624,000` (`35` b) | **Information-Theoretically Impossible** | 1,000-digit input needs `3,322–4,000` bits of ROM (`> 2,048`-bit entire chip NVM) AND `35`-bit answer exceeds `32`-bit I²C counter readback. |
| **009** | Special Pythagorean Triplet | `31,875,000` (`25` b) | **Infeasible** | Runtime-discovered `(a, b)` cannot reload static counter `DATA` registers; DFF storage + product test + 3-way `25`-bit multiply exceed `19` macrocells. |
| **010** | Summation of Primes Below 2M | `142,913,828,922` (`38` b) | **Infeasible** | `38`-bit answer exceeds `32`-bit I²C counter readback AND primality up to `2M` requires RAM (sieve) or `≥ 53` mutable bits (trial division). |

### Physical Impossibility Taxonomy: Problems 011–150 (`137 / 140` Infeasible, `3 / 140` Verified on Silicon)

Every remaining problem in **011–150** hits at least one hard physical wall of a single SLG46826V:

| Hard Physical Wall on SLG46826V | Problems Blocked in `011–150` | Why Impossible on 1× SLG46826V |
| --- | --- | --- |
| **Solved & Verified on Silicon** | **`019`**, **`028`**, **`120`** | Pure hardware Gregorian calendar (`PGen` + `RippCnt` + `ProgDly`) and 2D Ascending Triangular Verniers (`PGen` + `Filter` + `OSC2` Matrix Force Power-Down). |
| **Input Data Exceeds `2,048`-bit NVM** | `011, 013, 018, 022, 042, 054, 059, 067, 079, 081, 082, 083, 089, 096, 098, 099, 102, 105, 107` | External problem datasets (`400`-entry grid, `5,000`-digit sum, `46 KB` names, `16 KB` words, Poker hands, Sudoku grids, `80×80` matrices, etc.) exceed the chip's entire `256`-byte NVM/RAM. |
| **Output Exceeds `32`-bit I²C Readback** | `015, 024, 043, 048, 049, 062, 068, 072, 097, 100, 101, 110, 113, 114, 115, 116, 117, 119, 121, 134, 137, 138, 140, 141, 148` | Exact answers require `34–51+` bits (`> 32`-bit `CNT0 + CNT2 + CNT4` I²C counter readback, with no free DFFs to extend output width). |
| **Primality, Factoring, Sieves & Dynamic `mod d`** | `012, 021, 023, 026, 027, 035, 037, 041, 046, 047, 050, 051, 058, 060, 069, 070, 071, 073, 075, 077, 087, 088, 095, 108, 111, 118, 123, 124, 127, 128, 129, 130, 131, 132, 133, 135, 136, 139, 146` | SLG46826V has `0` B user RAM (no sieves/factor tables) and static counter `DATA` registers that cannot be dynamically reloaded by fabric logic for trial division or `mod d`. |
| **Multi-Precision Arithmetic / Big-Int / Floating-Point** | `016, 020, 025, 029, 053, 055, 056, 057, 063, 064, 065, 066, 080, 104, 144` | Requires `70–3,300+` bits of mutable register/RAM state (`2^1000`, `100!`, `1000`-digit Fibonacci, Pell/continued-fraction convergents, `100`-digit `√n`, or floating-point ray reflection). |
| **RAM / DP / Search / Multi-Variable Datapath (`> 33` Mutable Bits & `> 19` Macrocells)** | `014, 017, 030, 031, 032, 033, 034, 036, 038, 039, 040, 044, 045, 052, 061, 074, 076, 078, 084, 085, 086, 090, 091, 092, 093, 094, 103, 106, 109, 112, 122, 125, 126, 142, 143, 145, 147, 149, 150` | Requires mutable arrays/histograms (DP, Kadane, addition chains, cuboid layers, coin partitions), English word-length ROM (`017`), `8`-coin nested state (`031`), `62`-target dart score mapping (`109`), multi-digit BCD/pandigital/palindrome datapaths, or dynamic multiplication/comparison far exceeding `19` macrocells and `33` max FF+Pipe bits. |
