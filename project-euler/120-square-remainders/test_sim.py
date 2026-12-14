"""Self-checking cycle-accurate bitstream simulation for Project Euler Problem 120 on SLG46826V.

Simulates scaled instances n=4 (a=3..20 -> 2,550) and n=7 (a=3..32 -> 10,640) on compiled
256-byte bitstreams against direct brute-force evaluation of max_n ((a-1)^n + (a+1)^n) mod a^2,
plus verifies the full n=249 (a=3..1000 -> 333,082,500) bitstream compiles cleanly.
"""

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.slg46826 import SLG46826Simulator


def _load_mod():
    spec = importlib.util.spec_from_file_location("euler120_design", Path(__file__).parent / "design.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _brute_euler120(a_max: int) -> int:
    total = 0
    for a in range(3, a_max + 1):
        a2 = a * a
        best = max((pow(a - 1, k, a2) + pow(a + 1, k, a2)) % a2 for k in range(1, 2 * a + 1))
        total += best
    return total


def _sim_n(mod, n: int) -> None:
    a_max = 4 * (n + 1)
    expected = _brute_euler120(a_max)
    des = mod.build_design(n=n)
    sim = SLG46826Simulator(des.to_bytes())

    sim.set_virtual_inputs(0x40)
    sim.step_clock("OSC2", half_cycles=8)
    assert sim.read_cnt0() == 0 and sim.read_cnt2() == 0 and sim.read_cnt4() == 0
    assert sim.get_signal("DFF8") == 0

    sim.set_virtual_inputs(0xA0)
    cycles = 0
    max_cycles = (n + 1) * n * (n + 1) * 64 + 2000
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
    print(f"  [n={n:2d}, a=3..{a_max:2d}] cycles={cycles:,} -> 0x{ans:08X} ({ans}, expected {expected})")
    assert ans == expected, f"n={n}: got {ans}, expected {expected}"


def run_test() -> bool:
    mod = _load_mod()
    _sim_n(mod, 4)  # a=3..20 -> 2,550
    _sim_n(mod, 7)  # a=3..32 -> 10,640
    # Verify full n=249 (a=3..1000) bitstream compiles cleanly
    full = mod.build_design(n=249)
    raw = full.to_bytes()
    assert raw[0xBC] == 249 and raw[0xC1] == 248 and raw[0xB3] == 249 and raw[0xC6] == 248
    print("PASS Project Euler 120 simulation + full a=3..1000 register check!")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
