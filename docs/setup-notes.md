# GreenPAK SLG46826V Workspace Setup & Bring-Up Notes

Engineering context and verified findings from initial environment setup on **2026-12-13**.

## 1. Host Environment
- **Hardware**: Raspberry Pi 500 Rev 1.0 (`aarch64` / ARM64, 4 cores, 7.7 GiB RAM + 1 GiB swap, 29 GB SD/MMC root filesystem with ~14 GB free).
- **OS**: Ubuntu 26.04.1 LTS (`resolute`), kernel `7.0.0-1024-raspi`.
- **Global Antigravity Rule**: `~/.gemini/config/rules/host-environment.md` (`aarch64` only — no `x86_64` binaries).

## 2. Attached Hardware Detection
- **Board**: `SLG4DVKINTRO` (contains `SLG4DVKADV` GreenPAK Universal/Advanced Development Board + `SLG4SA-DIP` + `SLG46826V-DIP`).
- **USB Enumeration**:
  - Reset / Bootloader Mode: `0f0f:8006` (`Silego Technology Inc GreenPak Universal Dev Board (Reset Mode)`, `iSerial = "Emulaion Board"`), exposed as `/dev/hidraw3`.
  - Active Mode (after `SwitchMode` HID command `pkt[60] = 0x09`): `0f0f:0006`.

## 3. Native ARM64 Open-Source Toolchain Decision
- Renesas **Go Configure Software Hub** only distributes Windows and `x86_64` Linux builds (no ARM64 / Raspberry Pi build).
- Because the **SLG46826V** publishes its entire 2048-bit (256-byte) register map and I²C ISP protocol in the official Renesas Datasheet (Rev 3.25) and ISP Guide (Rev 1.5), and the `SLG4DVKADV` USB HID protocol is open-source (LGPL via `azonenberg/openfpga`), this workspace implements a **100% native ARM64 pure-Python toolchain** with zero external binary dependencies:
  - `tools/slg46826.py`: Declarative SLG46826V circuit builder, strict macrocell conflict checker, 256-byte Intel HEX / BIN bitstream compiler, and cycle-accurate bitstream simulator.
  - `tools/gp_devboard.py`: Direct Linux `/dev/hidraw*` driver for `SLG4DVKADV` (`0f0f:8006` → `0f0f:0006`), safe `VDD`/`VDD2` power sequencing, software I²C master on `TP8` (`SCL`) & `TP9` (`SDA`), optional Linux `/dev/i2c-*` backend, and SLG46826V RAM/NVM/EEPROM programmer.
  - `tools/gp_cli.py` + `scripts/gp.sh`: Unified workflow CLI (`check`, `probe`, `build`, `sim`, `load`, `flash`, `reset`, `clean`).

## 4. Required One-Time Linux USB Permission Setup (`udev`)
By default `/dev/hidraw*` for `0f0f:8006` / `0f0f:0006` is owned by `root:root` (`0600`). Because non-interactive `sudo` is unavailable to agents, install `/etc/udev/rules.d/99-greenpak.rules` once:

```bash
sudo tee /etc/udev/rules.d/99-greenpak.rules <<'EOF'
KERNEL=="hidraw*", ATTRS{idVendor}=="0f0f", ATTRS{idProduct}=="8006", MODE="0666", GROUP="plugdev"
KERNEL=="hidraw*", ATTRS{idVendor}=="0f0f", ATTRS{idProduct}=="0006", MODE="0666", GROUP="plugdev"
SUBSYSTEM=="usb", ATTR{idVendor}=="0f0f", ATTR{idProduct}=="8006", MODE="0666", GROUP="plugdev"
SUBSYSTEM=="usb", ATTR{idVendor}=="0f0f", ATTR{idProduct}=="0006", MODE="0666", GROUP="plugdev"
EOF
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Then verify with `./scripts/gp.sh check && ./scripts/gp.sh probe`.
