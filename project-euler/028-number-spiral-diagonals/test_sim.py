"""Self-checking cycle-accurate bitstream simulation for Project Euler Problem 28 on SLG46826V.

Simulates scaled spirals n=2 (9x9 -> 537) and n=4 (17x17 -> 3,425) against direct spiral-walk
ground truth, plus verifies the full n=250 (1001x1001 -> 669,171,001) bitstream compiles cleanly.
"""

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.slg46826 import SLG46826Simulator


def _load_mod():
    spec = importlib.util.spec_from_file_location("euler028_design", Path(__file__).parent / "design.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _spiral_diag_sum(side: int) -> int:
    total = 1
    cur = 1
    for step in range(2, side, 2):
        for _ in range(4):
            cur += step
            total += cur
    return total


def _sim_n(mod, n: int) -> None:
    side = 4 * n + 1
    expected = _spiral_diag_sum(side)
    des = mod.build_design(n=n)
    sim = SLG46826Simulator(des.to_bytes())

    sim.set_virtual_inputs(0x40)
    sim.step_clock("OSC2", half_cycles=8)
    assert sim.read_cnt0() == 0 and sim.read_cnt2() == 0 and sim.read_cnt4() == 0
    assert sim.get_signal("DFF8") == 0

    sim.set_virtual_inputs(0xA0)
    cycles = 0
    max_cycles = n * n * (n + 1) * 128 + 2000
    while cycles < max_cycles:
        sim.step_clock("OSC2", half_cycles=2)
        cycles += 1
        if sim.get_signal("DFF8"):
            break
    assert sim.get_signal("DFF8") == 1, f"n={n}: timed out after {cycles} cycles"

    sim.step_clock("OSC2", half_cycles=8)
    c0, c2, c4 = sim.read_cnt0(), sim.read_cnt2(), sim.read_cnt4()
    sim.step_clock("OSC2", half_cycles=200)
    assert (sim.read_cnt0(), sim.read_cnt2(), sim.read_cnt4()) == (c0, c2, c4), "Counters drifted after done!"

    low16 = c0
    mid8 = (256 - c2) & 0xFF
    hi8 = (256 - c4) & 0xFF
    ans = (hi8 << 24) | (mid8 << 16) | low16
    print(f"  [n={n:2d}, {side:2d}x{side:<2d}] cycles={cycles:,} -> 0x{ans:08X} ({ans}, expected {expected})")
    assert ans == expected, f"n={n}: got {ans}, expected {expected}"


def run_test() -> bool:
    mod = _load_mod()
    _sim_n(mod, 2)  # 9x9 spiral -> 537
    _sim_n(mod, 4)  # 17x17 spiral -> 3,425
    # Verify full n=250 (1001x1001 -> 669,171,001) bitstream compiles cleanly
    full = mod.build_design(n=250)
    raw = full.to_bytes()
    assert raw[0xBC] == 250 and raw[0xC1] == 249 and raw[0xB3] == 250 and raw[0xC6] == 249
    print("PASS Project Euler 028 simulation + full 1001x1001 register check!")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
