#!/usr/bin/env python3
"""Host monitor for designs/starter: reads live CNT0 value over I2C from the SLG46826V."""

from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.gp_devboard import SLG46826Programmer, SLG4DVKBoard, SLG4DVKI2CAdapter


def main() -> int:
    with SLG4DVKBoard() as board:
        board.power_up_slg46826(vdd=3.3)
        board.led_enabled[10] = True  # Show IO6 (Pin 10) on board LED
        board.apply_io_config()
        i2c = SLG4DVKI2CAdapter(board)
        prog = SLG46826Programmer(i2c, control_code=0b0001)
        prog.write_virtual_inputs(0x40)  # Reset
        prog.write_virtual_inputs(0x80)  # Run
        t0 = time.monotonic()
        time.sleep(0.5)
        cnt = prog.read_counters()["CNT0"]
        dt = time.monotonic() - t0
        print(f"Live SLG46826V CNT0 after {dt:.2f}s @ ~2.048 kHz: {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
