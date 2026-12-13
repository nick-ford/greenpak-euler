---
name: greenpak-slg46826-toolchain
description: Build, simulate, RAM-load, and NVM-program Renesas GreenPAK SLG46826V designs on Linux ARM64 using the native Python toolchain and attached SLG4DVKINTRO (SLG4DVKADV) USB HID board.
---

# GreenPAK SLG46826V Native ARM64 Toolchain

Use this skill when designing, simulating, compiling, or loading hardware circuits onto the attached **Renesas GreenPAK SLG46826V-DIP** (`SLG4DVKINTRO` / `SLG4DVKADV`) on this Raspberry Pi 500 (`aarch64`).

## Key Hardware Constraints (SLG46826V)
- **Macrocells**:
  - 4 × 2-input Combination slots (`LUT2_0..2` / `DFF0..2`, `LUT2_3` / `PGEN`)
  - 6 × 3-input Combination slots (`LUT3_0..5` / `DFF3..8` with async `nRST`/`nSET`)
  - 1 × 3-input Pipe/Ripp slot (`LUT3_6` / 16-stage Pipe Delay / 3-bit Ripple Counter)
  - 8 × Multi-Function slots (`MF0`: 16-bit `CNT0/FSM0` + 4-LUT/DFF9; `MF1..7`: 8-bit `CNT1..7` + 3-LUT/DFF10..16)
- **Simultaneous `CNT -> LUT` Trick**: Whenever an 8-bit counter (`MF1..MF7`) uses an internal oscillator (`OSC*`) or `CNT_END` (no `EXT_CLK`), call `d.config_cnt8_to_lut3(...)` to use **both** the 8-bit counter AND its 3-bit LUT in the same macrocell!
- **Hardware Clock Gating**: Drive `OSC2_EN` (`config_osc("OSC2", always_on=False, enable_src=...)`) instead of burning extra LUTs + `EXT_CLK` pins to halt the circuit on `done`.
- **I²C Live Readback**:
  - `CNT0` (16-bit): `0x7C..0x7D`
  - `CNT2` (8-bit): `0x7E`
  - `CNT4` (8-bit): `0x7F`
  - All 64 Matrix Inputs: `0x74..0x79`, `0x7B`
  - 8 Virtual Inputs: `0x7A` (`bit 7 = VIRT0`, ..., `bit 0 = VIRT7`)

## Workflow
1. Write `design.py` implementing `build_design() -> SLG46826Design`.
2. Compile and verify zero macrocell conflicts: `./build.sh build`
3. Verify the exact 256-byte bitstream in cycle-accurate simulation (`test_sim.py`): `./build.sh sim`
4. Load into volatile RAM (0 NVM wear): `./build.sh load`
5. Run zero-computation host query (`query.py`): `./query.py`
6. Only flash MTP NVM (`./build.sh flash`) when non-volatile persistence is required; never modify Page 15 (`0xF0..0xFF`) or lock bits (`0xE0..0xE4`).
