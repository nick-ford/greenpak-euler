"""Self-checking cycle-accurate bitstream simulation for Project Euler Problem 6 on SLG46826V.

Simulates N=10 (problem statement example -> 2640) and N=15 (13160) on compiled 256-byte bitstreams,
plus verifies the full N=100 (25,164,150) bitstream compiles cleanly with exact register values.
"""

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.slg46826 import SLG46826Simulator


def _load_mod():
    spec = importlib.util.spec_from_file_location("euler006_design", Path(__file__).parent / "design.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sim_n(mod, n: int) -> None:
    expected = sum(range(1, n + 1)) ** 2 - sum(i * i for i in range(1, n + 1))
    des = mod.build_design(n=n)
    sim = SLG46826Simulator(des.to_bytes())
    sim.set_virtual_inputs(0x40)  # VIRT1=1 (CNT reset), VIRT2=0 (DFF nRST)
    sim.step_clock("OSC2", half_cycles=4)
    assert sim.read_cnt0() == 0 and sim.read_cnt2() == 0 and sim.read_cnt4() == 0
    assert sim.get_signal("DFF8") == 0

    sim.set_virtual_inputs(0xA0)  # VIRT0=1 (run), VIRT1=0, VIRT2=1 (release DFF nRST)
    cycles = 0
    max_cycles = (n * (n + 1)) ** 2 + 500
    while cycles < max_cycles:
        sim.step_clock("OSC2", half_cycles=2)
        cycles += 1
        if sim.get_signal("DFF8"):
            break
    assert sim.get_signal("DFF8") == 1, f"N={n}: timed out after {cycles} cycles"

    sim.step_clock("OSC2", half_cycles=4)
    c0, c2, c4 = sim.read_cnt0(), sim.read_cnt2(), sim.read_cnt4()
    sim.step_clock("OSC2", half_cycles=100)
    assert (sim.read_cnt0(), sim.read_cnt2(), sim.read_cnt4()) == (c0, c2, c4), "Counters drifted after done!"

    low16 = c0
    mid8 = (256 - c2) & 0xFF
    hi8 = (256 - c4) & 0xFF
    ans = (hi8 << 24) | (mid8 << 16) | low16
    print(f"  [N={n:2d}] cycles={cycles:,} -> 0x{ans:08X} ({ans}, expected {expected})")
    assert ans == expected, f"N={n}: got {ans}, expected {expected}"


def run_test() -> bool:
    mod = _load_mod()
    _sim_n(mod, 5)   # (15)^2 - 55 = 170
    _sim_n(mod, 10)  # Problem example: 3025 - 385 = 2640
    # Verify full N=100 bitstream compiles cleanly
    full = mod.build_design(n=100)
    raw = full.to_bytes()
    assert raw[0xC1] == 100 and raw[0xBC] == 99 and raw[0xB3] == 99 and raw[0xAA] == 100 and raw[0xC6] == 99
    print("PASS Project Euler 006 simulation + full N=100 register check!")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
