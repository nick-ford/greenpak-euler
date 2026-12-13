"""Self-checking cycle-accurate bitstream simulation for Project Euler Problem 5 on SLG46826V.

Simulates two scaled-down instances (including multi-byte CNT0->CNT2 wrap > 65536 and
the problem's own 1..10 example = 2520) directly on the compiled 256-byte bitstreams,
and verifies the full 1..20 (232,792,560) bitstream compiles cleanly with exact register values.
"""

import importlib.util
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.slg46826 import SLG46826Simulator


def _load_mod():
    spec = importlib.util.spec_from_file_location("euler005_design", Path(__file__).parent / "design.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sim_case(mod, label: str, mods, expected: int) -> None:
    des = mod.build_design(mods=mods)
    sim = SLG46826Simulator(des.to_bytes())
    sim.set_virtual_inputs(0x40)
    sim.step_clock("OSC2", half_cycles=4)
    assert sim.read_cnt0() == 0 and sim.read_cnt2() == 0 and sim.read_cnt4() == 0
    assert sim.get_signal("DFF6") == 0

    sim.set_virtual_inputs(0x80)
    cycles = 0
    max_cycles = expected + 500
    while cycles < max_cycles:
        sim.step_clock("OSC2", half_cycles=2)
        cycles += 1
        if sim.get_signal("DFF6"):
            break
    assert sim.get_signal("DFF6") == 1, f"{label}: timed out after {cycles} cycles"

    # Verify counters stay frozen after done
    c0, c2, c4 = sim.read_cnt0(), sim.read_cnt2(), sim.read_cnt4()
    sim.step_clock("OSC2", half_cycles=100)
    assert (sim.read_cnt0(), sim.read_cnt2(), sim.read_cnt4()) == (c0, c2, c4), "Counters drifted after done!"

    low16 = c0
    mid8 = (256 - c2) & 0xFF
    hi8 = (256 - c4) & 0xFF
    ans = (hi8 << 24) | (mid8 << 16) | low16
    print(f"  [{label}] cycles={cycles:,} -> CNT4:CNT2:CNT0 = 0x{ans:08X} ({ans}, expected {expected})")
    assert ans == expected, f"{label}: got {ans}, expected {expected}"


def run_test() -> bool:
    mod = _load_mod()
    # Case 1: Problem statement's 1..10 example (lcm(8,9,5,7,1) = 2520)
    _sim_case(mod, "1..10 example", (8, 9, 5, 7, 10), 2520)
    # Case 2: Multi-byte carry test > 65,536 (lcm(16, 9, 5, 7, 17) = 85,680 -> CNT2 carry!)
    _sim_case(mod, "16-bit wrap carry", (16, 9, 5, 7, 17), math.lcm(16, 9, 5, 7, 17))
    # Case 3: Verify full 1..20 bitstream compiles with exact reload registers (143, 34, 142, 16, 18)
    full = mod.build_design()
    raw = full.to_bytes()
    assert raw[0xAA] == 143 and raw[0xB3] == 34 and raw[0xBC] == 142 and raw[0xC1] == 16 and raw[0xC6] == 18
    print("PASS Project Euler 005 simulation + full 1..20 register check!")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
