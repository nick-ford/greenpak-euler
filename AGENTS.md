# GreenPAK SLG46826V Project Workspace Guidelines

## Hardware & Environment
- **Target Hardware**: Renesas GreenPAK **SLG46826V-DIP** (STQFN-20L on DIP adapter) mounted in **SLG4DVKINTRO** (`SLG4DVKADV` + `SLG4SA-DIP`).
  - USB VID:PID: `0f0f:8006` (Reset/Bootloader Mode) → `0f0f:0006` (Active Mode via `SwitchMode` HID report `pkt[60] = 0x09`).
  - Chip resources: `19` LUTs, `17` DFFs (shared across `11` Combination + `8` Multi-Function macrocells), `1 × 16-bit` (`CNT0/FSM0`) + `7 × 8-bit` (`CNT1..7`) counters, `3` internal oscillators (`2.048 kHz`, `2.048 MHz`, `25 MHz`), `256`-byte volatile RAM / MTP NVM / EEPROM, I²C Virtual Inputs (`0x7A`), live 64-bit matrix readback (`0x74..0x7B`), live counter readback (`CNT0` `0x7C..0x7D`, `CNT2` `0x7E`, `CNT4` `0x7F`).
- **Host**: Raspberry Pi 500 Rev 1.0 (`aarch64` / ARM64, Ubuntu 26.04.1 LTS `resolute`). See global rule `~/.gemini/config/rules/host-environment.md`.
- **Toolchain**: Pure-Python 3 native ARM64 toolchain in `tools/` (`0` x86_64 binaries, `0` external dependencies).

## Standard Workflow Commands
Run from the workspace root (or pass `PROJECT=<subproject-dir>`, or run `./build.sh` inside a subproject):
- `./scripts/gp.sh check` — verify Python 3 and `/dev/hidraw*` detection/permissions for `0f0f:8006` / `0f0f:0006`
- `./scripts/gp.sh probe` — switch board to Active Mode (`0f0f:0006`), power `VDD`/`VDD2` (`3.3 V`), scan I²C control codes, dump silicon ID & live counters
- `./scripts/gp.sh build` — compile `design.py` → `build/design.hex`, `build/design.bin` (256 bytes), and `build/resources.txt`
- `./scripts/gp.sh sim` — run self-checking cycle-accurate bitstream simulation (`test_sim.py`)
- `./scripts/gp.sh load` — load compiled bitstream into **volatile RAM** (Block `0b000`, **zero NVM wear** — preferred during development!)
- `./scripts/gp.sh flash` — erase, program, verify **MTP NVM** (Block `0b010`, pages `0..13` only), and issue I²C soft reset (`0xC8 <- 0x02`)
- `./scripts/gp.sh reset` — soft-reset SLG46826V from NVM

## Multi-Project & Project Euler Layout
- Keep `designs/starter/` as the smoke-test reference (`starter-blinky-counter`); do **not** overwrite it with challenge solutions.
- Place each Project Euler challenge in its own self-contained folder under `project-euler/NNN-<slug>/` containing:
  - `design.py` (declarative SLG46826V hardware circuit returning `SLG46826Design`)
  - `test_sim.py` (self-checking bitstream simulation using `SLG46826Simulator`)
  - `query.py` (zero-computation host I²C reader)
  - `build.sh` (wrapper invoking `PROJECT="$PROJECT_DIR" ../../scripts/gp.sh "$@"`)
  - `README.md` (problem statement, architecture, resource metrics, and usage)
- Update `project-euler/README.md` whenever a new Project Euler solver is added or verified on silicon.

## Safety & Hardware Rules
1. **Prefer Volatile RAM (`load`) Over MTP NVM (`flash`)**: Writing Block `0b000` (RAM) has unlimited endurance and updates the circuit live. Only use `flash` when persistence across power cycles is desired.
2. **Never Write Service Page 15 (`0xF0..0xFF`) or Lock Bits (`0xE0..0xE4`)**: `SLG46826Programmer.program_nvm()` enforces this guard automatically.
3. **Power Sequencing (`VDD2 <= VDD1`)**: Always enable `VDD1` (`TP1`) before `VDD2` (`TP14`), as handled by `SLG4DVKBoard.power_up_slg46826()`.
4. **Zero Host Computation**: Just like `tinyfpga-euler`, `query.py` must only reset/start the chip, poll the hardware DONE signal, and read raw I²C counter/matrix registers — all mathematical computation must execute inside the SLG46826V silicon.

## Workspace Skills & Notes
- `.agents/skills/greenpak-slg46826-toolchain/` — SLG46826V macrocell packing, register compilation, bitstream simulation, and `SLG4DVKINTRO` USB-HID/I²C bring-up
- `docs/setup-notes.md` — environment setup log, udev rule, and hardware findings
- `docs/slg46826-architecture.md` — concise SLG46826V pinout, macrocell inventory, and I²C register map
