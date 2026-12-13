#!/usr/bin/env python3
"""Zero-computation host reader for Project Euler 001 on SLG46826V.

Resets the chip via I2C Virtual Input (0x7A), waits for the on-chip DONE flag (DFF3 / matrix bit 18),
and reads the 24-bit result directly from CNT0 (0x7C..0x7D) and CNT2 (0x7E).
"""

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
        board.led_enabled[10] = True  # IO6 (Pin 10) DONE LED
        board.apply_io_config()
        i2c = SLG4DVKI2CAdapter(board)
        prog = SLG46826Programmer(i2c, control_code=0b0001)

        # Reset & start autonomous on-chip solve
        prog.write_virtual_inputs(0x40)  # VIRT1=1 (reset), VIRT0=0
        t0 = time.monotonic()
        prog.write_virtual_inputs(0x80)  # VIRT1=0, VIRT0=1 (run @ 25 MHz)

        # Poll DFF3 (Matrix Input 18 -> byte 0x76 bit 2)
        done = False
        while time.monotonic() - t0 < 5.0:
            time.sleep(0.05)
            mi = prog.read_matrix_inputs()
            if (mi[2] >> 2) & 1:
                done = True
                break
        if not done:
            print("ERROR: Timed out waiting for SLG46826V DONE flag (DFF3)", file=sys.stderr)
            return 1

        cnts = prog.read_counters()
        low16 = cnts["CNT0"]
        high8 = (255 - cnts["CNT2"]) & 0xFF
        answer = (high8 << 16) | low16
        print(f"SLG46826V Hardware Answer (Euler 001): {answer}")
        print(f"  Raw I2C counters: CNT0=0x{low16:04X}, CNT2=0x{cnts['CNT2']:02X} (high8=0x{high8:02X})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
