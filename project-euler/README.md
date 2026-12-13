# Project Euler on GreenPAK SLG46826V

Each Project Euler problem lives in its own isolated directory (`NNN-<slug>/`) under `project-euler/`, containing:
- `design.py` — declarative SLG46826V hardware circuit compiled to a 256-byte (`2048`-bit) bitstream
- `test_sim.py` — self-checking cycle-accurate bitstream simulation
- `query.py` — zero-computation host reader over I²C (`SLG4DVKINTRO` USB HID or `/dev/i2c-*`)
- `build.sh` — subproject wrapper invoking `../../scripts/gp.sh`
- `README.md` — problem statement, hardware architecture, and verified silicon metrics

All computation executes strictly inside the **Renesas GreenPAK SLG46826V** programmable mixed-signal matrix (`19` LUTs, `17` DFFs, `1 × 16-bit` + `7 × 8-bit` counters, `2.048 kHz` / `2.048 MHz` / `25 MHz` oscillators).

## Hardware Feasibility Reality Check (GreenPAK vs. TinyFPGA BX)

| Metric | TinyFPGA BX (`iCE40LP8K`) | GreenPAK (`SLG46826V`) | Ratio |
| --- | --- | --- | --- |
| Logic Cells / LUTs | `7,680` 4-LUTs + FFs | `19` LUTs + `17` DFFs (shared across 19 macrocells) | `~400×` smaller |
| Hardware Counters | Soft logic | `1 × 16-bit` + `7 × 8-bit` (`72` bits total; `32` bits I²C-readable) | Dedicated |
| On-Chip RAM / BRAM | `128 Kbit` (`16 KB`) BRAM | `0` general-purpose RAM (`256 B` I²C EEPROM, host-accessible only) | No internal SRAM |
| Bitstream Size | `135,100` bytes | `256` bytes (`2,048` bits) | `528×` smaller |
| Max Internal Clock | `48+ MHz` PLL | `25 MHz` RC oscillator (`OSC2`) / `2.048 MHz` (`OSC1`) | `~2×` slower |

Because the SLG46826V has **zero general-purpose RAM** and **19 logic macrocells**, completing all 900+ Project Euler problems autonomously inside a single SLG46826V is not physically possible (problems requiring sieves, big-integer arrays, sorting, or DP tables cannot fit in 19 macrocells). However, a surprising set of early/math Project Euler problems *can* be solved 100% autonomously on-chip using pulse-stream, Vernier counter, bit-serial, and FSM architectures!

## Verified Hardware Solutions

| # | Project | Silicon Answer | Status | Solve Cycles @ 2.048 MHz | Silicon Time | LUTs | DFFs | CNTs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | [001-multiples-of-3-or-5](./001-multiples-of-3-or-5/) | `233168` (`0x038ED0`) | **Verified on SLG46826V-DIP** | `999,001` | `487.8 ms` | `10 / 19` | `3 / 17` | `8 / 8` |
