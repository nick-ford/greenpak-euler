#!/usr/bin/env python3
"""Host monitor for designs/starter: loads into volatile RAM (default) or runs from NVM,
then reads live CNT0 value over I2C from the SLG46826V-DIP."""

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
    ap = argparse.ArgumentParser(description="Run and query designs/starter on live SLG46826V-DIP")
    ap.add_argument("--from-nvm", action="store_true", help="Run design already programmed in NVM instead of RAM-loading")
    ap.add_argument("--control-code", type=lambda x: int(x, 0), default=0x1)
    ap.add_argument("--vdd", type=float, default=3.3)
    args = ap.parse_args()

    hex_path = Path(__file__).parent / "build" / "design.hex"
    with SLG4DVKBoard() as board:
        board.power_up_slg46826(vdd=args.vdd)
        board.led_enabled[10] = True  # Show IO6 (Pin 10) on board LED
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

        prog.write_virtual_inputs(0x40)  # Reset (VIRT1=1, VIRT0=0)
        cnt_rst = prog.read_counters()["CNT0"]
        t0 = time.monotonic()
        prog.write_virtual_inputs(0x80)  # Run (VIRT1=0, VIRT0=1)
        time.sleep(0.5)
        prog.write_virtual_inputs(0x00)  # Pause (VIRT1=0, VIRT0=0)
        dt = time.monotonic() - t0
        cnt_run = prog.read_counters()["CNT0"]
        time.sleep(0.15)
        cnt_paused = prog.read_counters()["CNT0"]
        print(f"Live SLG46826V CNT0: after_reset={cnt_rst}, after_{dt:.2f}s={cnt_run} (~{cnt_run / dt:.0f} Hz), paused={cnt_paused}")
        assert cnt_rst == 0, f"Expected CNT0=0 during reset, got {cnt_rst}"
        assert cnt_run > 200, f"Expected CNT0 to count @ ~2.048 kHz, got {cnt_run}"
        assert cnt_paused == cnt_run, f"Expected CNT0 to freeze while paused ({cnt_run} vs {cnt_paused})"
        print("PASS live SLG46826V-DIP hardware smoke test!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
