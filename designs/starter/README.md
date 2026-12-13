# Starter Smoke Test (`starter-blinky-counter`)

Minimal SLG46826V reference design verifying:
- Internal `OSC0` (`2.048 kHz`) clocking
- `I2C_VIRT0` (run enable) and `I2C_VIRT1` (reset) control via I2C register `0x7A`
- Live 16-bit `CNT0` hardware counter readout via I2C registers `0x7C..0x7D`
- `IO6` (Pin 10) push-pull LED blinky at `~4 Hz`

## Usage

```bash
./build.sh sim
./build.sh build
./build.sh load
./query.py
```
