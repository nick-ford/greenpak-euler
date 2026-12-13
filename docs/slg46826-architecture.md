# Renesas GreenPAK SLG46826V Hardware Architecture Reference

Summary of key hardware resources and register conventions from the official **Renesas SLG46826 Datasheet (Rev 3.25)** and **ISPG-SLG46824/6 (Rev 1.5)**.

## 1. Chip Pinout (`SLG46826V-DIP` / STQFN-20L)

Matches the 20-pin socket on `SLG4DVKADV` (`SLG4DVKINTRO` + `SLG4SA-DIP`) pin-for-pin:

| Pin / TP | Name | Function | Notes |
| --- | --- | --- | --- |
| `1` (`TP1`) | `VDD` | Primary supply (`2.5 V – 5.5 V`) | Powers core, IOs 0–6, SCL, SDA |
| `2..7` (`TP2..7`) | `IO0..IO5` | GPIO (`IO2..5` = optional `SLA_0..3`) | `IO0, IO5` also I²C expander outputs |
| `8` (`TP8`) | `SCL` | I²C Serial Clock | Up to `400 kHz` write / `1 MHz` read |
| `9` (`TP9`) | `SDA` | I²C Serial Data | Open-drain bidirectional |
| `10` (`TP10`) | `IO6` | GPO | Convenient onboard LED output |
| `11` (`TP11`) | `GND` | Ground | Fixed ground on `SLG4DVKADV` |
| `12` (`TP12`) | `IO7` | GPO | Powered by `VDD2` |
| `13` (`TP13`) | `IO8` | GPIO | Powered by `VDD2` |
| `14` (`TP14`) | `VDD2` | Secondary IO supply (`1.8 V – 5.5 V`) | Must satisfy `VDD2 <= VDD` |
| `15..20` (`TP15..20`) | `IO9..IO14` | GPIO / Vref / ACMP inputs | Powered by `VDD2` |

## 2. Logic & Counter Inventory

- **11 Combination Function Macrocells**:
  - `3 ×` 2-bit LUT or DFF/LATCH (`LUT2_0..2` / `DFF0..2`)
  - `1 ×` 2-bit LUT or 16-bit Programmable Pattern Generator (`LUT2_3` / `PGEN`)
  - `6 ×` 3-bit LUT or DFF/LATCH with async `nRST`/`nSET` (`LUT3_0..5` / `DFF3..8`)
  - `1 ×` 3-bit LUT or 16-stage Pipe Delay / 3-bit Ripple Counter (`LUT3_6` / `PIPE` / `RIPP`)
- **8 Multi-Function Macrocells** (can run **both** CNT/DLY and LUT/DFF simultaneously in `CNT -> LUT/DFF` or `LUT/DFF -> CNT` modes!):
  - `MF0`: 4-bit LUT0 / DFF9 + **16-bit CNT/DLY/FSM0** (UP/DOWN/KEEP, **I²C-readable at `0x7C..0x7D`**)
  - `MF1..MF7`: 3-bit LUT7..13 / DFF10..16 + **8-bit CNT/DLY1..7** (`CNT2` **I²C-readable at `0x7E`**, `CNT4` **I²C-readable at `0x7F`**)
- **3 Internal Oscillators**:
  - `OSC0`: `2.048 kHz`
  - `OSC1`: `2.048 MHz`
  - `OSC2`: `25 MHz` (supports hardware gating via Connection Matrix `OSC2_EN`)
- **Connection Matrix**:
  - `64` Matrix Input sources (`0..63`), including `8` I²C Virtual Inputs (`0x7A`) and `14` GPIO inputs.
  - `96` Matrix Output destinations (`0..95`), packed 6 bits each in bytes `0x00..0x47`.

## 3. I²C Memory Spaces & Key Registers

7-bit I²C target address = `(control_code << 3) | block_addr` (default `control_code = 0b0001`):
- **Block `0b000` (`0x08`)**: **Volatile RAM** configuration + live readback/control (**0 NVM wear**; preferred for development!)
- **Block `0b010` (`0x0A`)**: **MTP NVM** (`16` pages × `16` bytes; Page 14 = protection, Page 15 = read-only service page — **never erase/write Page 15!**)
- **Block `0b011` (`0x0B`)**: **Emulated EEPROM** (`256` bytes, 16 pages × 16 bytes)

Key RAM registers:
- `0x74..0x79`, `0x7B`: Read-only live states of all 64 Connection Matrix inputs
- `0x7A`: Read/Write Connection Matrix Virtual Inputs (`bit 7 = I2C_VIRT0` .. `bit 0 = I2C_VIRT7`)
- `0x7C..0x7D`: Read-only live 16-bit `CNT0` count (`Q[7:0]`, `Q[15:8]`)
- `0x7E`: Read-only live 8-bit `CNT2` count (`Q[7:0]`)
- `0x7F`: Read-only live 8-bit `CNT4` count (`Q[7:0]`)
- `0xC8`: Bit 1 = I²C Soft Reset (reloads RAM from NVM)
- `0xCA`: I²C Control Code (`bits [3:0]`, default `0x01`)
- `0xE3`: NVM/EEPROM Page Erase Register (`ERSE` = bit 7; Renesas errata XC causes non-compliant NACK on data byte)
