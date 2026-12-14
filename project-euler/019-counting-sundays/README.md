# Project Euler 019 — Counting Sundays (SLG46826V Hardware Solver)

> You are given the following information, but you may prefer to do some research for yourself.
> - 1 Jan 1900 was a Monday.
> - Thirty days has September, April, June and November. All the rest have thirty-one, saving February alone, which has twenty-eight, rain or shine. And on leap years, twenty-nine.
> - A leap year occurs on any year evenly divisible by 4, but not on a century unless it is divisible by 400.
>
> How many Sundays fell on the first of the month during the twentieth century (1 Jan 1901 to 31 Dec 2000)?

## Hardware Architecture (Pure-Hardware Gregorian Calendar Engine)

This design implements the **entire Gregorian calendar state machine** autonomously inside a single **SLG46826V** at `2.048 MHz` (`OSC1`), starting from the literal problem axiom (**1 Jan 1900 = Monday**) and stepping month-by-month through **31 Dec 2000** (`101` years / `1,212` months):

1. **5-Slot Month Sequencer + One-Shot Monday Init (`COMBO3_6` Ripple Counter, `SV=6, EV=4, FULL, UP=1`)**:
   - Resets to `Q = 6` (`110`), steps to `Q = 7` (`111`) for one startup cycle to inject the exact `+1` Monday pre-pulse into the mod-7 weekday counter (`0 → 6 = Monday, 1 Jan 1900`), then cycles cleanly through `Q = 0, 1, 2, 3, 4` for every month:
     - **Slot `0` (`000`)**: Idle / weekday-settled margin.
     - **Slot `1` (`001`)**: Advance weekday `+1` if month has `≥ 29` days (`~is_feb | is_leap`).
     - **Slot `2` (`010`)**: Advance weekday `+1` if month has `≥ 30` days (`~is_feb`).
     - **Slot `3` (`011`)**: Advance weekday `+1` if month has `31` days (`PGEN_OUT`).
     - **Slot `4` (`100`)**: `month_clk = s2 & ~s1` latches `is_feb = CNT5_OUT` (`DFF6`); `125 ns` later `PROG_DLY_OUT` advances `CNT5` (`/12`), `PGen`, `CNT6` (`/4`), `CNT3` (`/101`), `in_20c`, and `done`; then at `244 ns` (`~OSC1_OUT`), `sun_clk = (~OSC1_OUT) & in_20c & CNT1_OUT & month_clk` increments `CNT0` cleanly with zero ripple-counter glitches!
2. **12-Bit Month-Length ROM (`COMBO2_3` Programmable Pattern Generator `PGen`, `0x056B`)**:
   - Encodes all 12 Gregorian months (`Jan..Dec`: `1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1`) in a single hardware macrocell.
3. **Exact Gregorian Leap-Year & Century Logic (`CNT5 /12` → `CNT6 /4` + `DFF7 in_20c`)**:
   - `CNT5` (`data = 11`) asserts `CNT5_OUT = 1` every January; its `Dec → Jan` rising edge clocks `CNT6` (`/4` via glitch-free `CNT_END`), `CNT3` (`/101` years), and latches `in_20c = 1` (`DFF7`) on **1 Jan 1901**.
   - `is_leap = in_20c & CNT6_OUT` (`MF6/LUT3_12`) automatically enforces the Gregorian century rule: `1900` is **not** a leap year (`in_20c = 0`), while `1904, 1908, ..., 1996, 2000` **are** leap years (`2000` is divisible by `400`).
4. **Day-of-Week (`CNT1 /7`) & Sunday Counter (`CNT0`, 16-bit I²C-Readable)**:
   - `CNT1` (`data = 6`) advances by `month_days mod 7 ∈ {0, 1, 2, 3}` on every month and asserts `CNT1_OUT = 1` iff the 1st of the month is a Sunday.
   - `CNT3` (`data = 100`) rises `0 → 1` at `Dec 2000 → Jan 2001`, latching `done` (`DFF8`), freezing `CNT0` (`KEEP = done`), halting `OSC1`, and lighting `IO6` (Pin 10).

## Verified Silicon & Resource Metrics

- **Live Silicon Answer**: **`171`** (`CNT0 = 0x00AB`) — verified live on SLG46826V-DIP!
- **Solve Cycles**: `6,061` cycles (`2.96 ms` @ `2.048 MHz` internal `OSC1`)
- **Resources**: `10 / 19` LUTs, `3 / 17` DFFs, `5 / 8` Counters, `1` PGen, `1` Ripple Counter, `1` Prog Delay, `1 / 3` Oscillators, `1 / 15` GPIOs (`IO6`), `54 / 96` Matrix routes
- **Bitstream Size**: `256` bytes (`2,048` bits)

## Usage

```bash
./build.sh build   # Compile 256-byte bitstream (build/design.hex)
./build.sh sim     # Run cycle-accurate 256-byte bitstream simulation
./query.py         # RAM-load (0 NVM wear), run autonomously on silicon, and read CNT0
```
