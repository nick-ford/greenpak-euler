#!/usr/bin/env python3
"""Zero-computation host reader for Project Euler 019 on SLG46826V-DIP.

Loads build/design.hex into volatile RAM (default, 0 NVM wear), runs the autonomous
Gregorian calendar engine (~3 ms @ 2.048 MHz), polls DFF8 (DONE), and reads the 16-bit
hardware Sunday count directly from CNT0 (0x7C..0x7D).
"""

import argparse
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.gp_devboard import SLG46826Programmer, SLG4DVKBoard, SLG4DVKI2CAdapter
from tools.slg46826 import from_intel_hex


def main() -> int:
    ap = argparse.ArgumentParser(description="Run and query Project Euler 019 on live SLG46826V-DIP")
    ap.add_argument("--from-nvm", action="store_true", help="Run design already programmed in NVM")
    ap.add_argument("--control-code", type=lambda x: int(x, 0), default=0x1)
    ap.add_argument("--vdd", type=float, default=3.3)
    args = ap.parse_args()

    hex_path = Path(__file__).parent / "build" / "design.hex"
    with SLG4DVKBoard() as board:
        board.power_up_slg46826(vdd=args.vdd)
        board.led_enabled[10] = True  # IO6 (Pin 10) DONE LED
        board.apply_io_config()
        i2c = SLG4DVKI2CAdapter(board)
        prog = SLG46826Programmer(i2c, control_code=args.control_code)

        if not args.from_nvm:
            if not hex_path.exists():
                print(f"ERROR: {hex_path} not found — run ./build.sh build first", file=sys.stderr)
                return 1
            image = from_intel_hex(hex_path.read_text(encoding="utf-8"))
            t_load = time.monotonic()
            prog.load_ram_image(image)
            print(f"Loaded {hex_path.name} into SLG46826V volatile RAM in {time.monotonic() - t_load:.2f}s (0 NVM wear)")

        prog.write_virtual_inputs(0x40)  # Reset (VIRT1=1 resets CNTs, VIRT2=0 resets DFF/PGen/RippCnt)
        t0 = time.monotonic()
        prog.write_virtual_inputs(0xA0)  # Run @ 2.048 MHz (~3 ms for 101 years!)

        # Poll DFF8 (MI 23 -> byte 0x76 bit 7)
        done = False
        while time.monotonic() - t0 < 5.0:
            mi = prog.read_matrix_inputs()
            if (mi[2] >> 7) & 1:
                done = True
                break
            time.sleep(0.05)
        dt = time.monotonic() - t0
        if not done:
            cnts = prog.read_counters()
            mi = prog.read_matrix_inputs()
            print(f"ERROR: Timed out waiting for DONE (DFF8) after {dt:.2f}s. mi={mi.hex()} cnts={cnts}", file=sys.stderr)
            return 1

        cnts = prog.read_counters()
        answer = cnts["CNT0"]
        print(f"SLG46826V Hardware Answer (Euler 019): {answer}  (wall+poll: {dt*1000:.1f} ms)")
        print(f"  Raw I2C counter: CNT0=0x{answer:04X} ({answer})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
