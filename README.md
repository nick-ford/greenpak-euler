# GreenPAK SLG46826V Workspace (`greenpak-euler`)

Native **ARM64** open-source development environment for the **Renesas GreenPAK SLG46826V** (`SLG46826V-DIP` mounted on an **SLG4DVKINTRO** / `SLG4DVKADV` development board), built for this Raspberry Pi 500 (`aarch64` / ARM64) host.

## Native ARM64 Open-Source Toolchain

Renesas Go Configure Software Hub is x86_64/Windows-only, so this workspace provides a self-contained pure-Python 3 toolchain (`0` external binary dependencies) derived directly from the official **SLG46826 Datasheet (Rev 3.25)** and **ISPG-SLG46824/6 (Rev 1.5)**:

- **`tools/slg46826.py`** — Declarative SLG46826V circuit builder, strict macrocell conflict checker, 256-byte (`2048`-bit) Intel HEX/BIN compiler, resource utilization reporter, and cycle-accurate bitstream simulator
- **`tools/gp_devboard.py`** — Direct Linux `/dev/hidraw*` driver for `SLG4DVKINTRO` / `SLG4DVKADV` (`0f0f:8006` → `0f0f:0006`) with safe `VDD`/`VDD2` sequencing, software I²C master on `TP8` (`SCL`) & `TP9` (`SDA`), optional Linux `/dev/i2c-*` backend, and SLG46826V RAM/NVM/EEPROM programmer
- **`tools/gp_cli.py` & `scripts/gp.sh`** — Unified workflow CLI mirroring `tinyfpga-euler`

## Quick Start

```bash
# Load workspace PYTHONPATH / PATH (optional — scripts/gp.sh sources this automatically)
source ./env.sh

# Check Python environment and USB HID device permissions
./scripts/gp.sh check

# Probe attached SLG4DVKINTRO + SLG46826V-DIP (switches 0f0f:8006 -> 0f0f:0006, scans I2C)
./scripts/gp.sh probe

# Compile starter smoke-test design (designs/starter/build/design.hex)
./scripts/gp.sh build

# Run cycle-accurate 256-byte bitstream simulation
./scripts/gp.sh sim

# Load compiled bitstream into SLG46826V volatile RAM (0 NVM wear!)
./scripts/gp.sh load

# Program persistent MTP NVM (pages 0..13, protects Page 14/15)
./scripts/gp.sh flash
```

## Project Layout

- `tools/` — Native ARM64 SLG46826V compiler, bitstream simulator, `SLG4DVKADV` USB-HID/I²C driver, and CLI
- `scripts/gp.sh` — Workspace runner supporting `PROJECT=<dir>` for isolated subprojects
- `designs/starter/` — Starter smoke-test design (`OSC0` 2.048 kHz + 16-bit I²C `CNT0` + `IO6` LED blinky)
- `project-euler/` — Per-problem autonomous SLG46826V hardware solvers ([001](./project-euler/001-multiples-of-3-or-5/), [005](./project-euler/005-smallest-multiple/), [006](./project-euler/006-sum-square-difference/), [019](./project-euler/019-counting-sundays/), [028](./project-euler/028-number-spiral-diagonals/), and [120](./project-euler/120-square-remainders/) verified live on silicon, plus the [001–150 Silicon Feasibility Matrix](./project-euler/README.md))
- `docs/` — Setup notes (`docs/setup-notes.md`) and SLG46826V architecture reference (`docs/slg46826-architecture.md`)
- `.agents/skills/` — Antigravity workspace skills for SLG46826V hardware design and bring-up

## One-Time Linux USB Permission Setup (for `SLG4DVKINTRO` / `0f0f:8006` & `0f0f:0006`)

To access the attached `SLG4DVKINTRO` board without `sudo`, install the udev rule once:

```bash
sudo tee /etc/udev/rules.d/99-greenpak.rules <<'EOF'
KERNEL=="hidraw*", ATTRS{idVendor}=="0f0f", ATTRS{idProduct}=="8006", MODE="0666", GROUP="plugdev"
KERNEL=="hidraw*", ATTRS{idVendor}=="0f0f", ATTRS{idProduct}=="0006", MODE="0666", GROUP="plugdev"
SUBSYSTEM=="usb", ATTR{idVendor}=="0f0f", ATTR{idProduct}=="8006", MODE="0666", GROUP="plugdev"
SUBSYSTEM=="usb", ATTR{idVendor}=="0f0f", ATTR{idProduct}=="0006", MODE="0666", GROUP="plugdev"
EOF
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Verify access with `./scripts/gp.sh check && ./scripts/gp.sh probe`.
