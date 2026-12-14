"""Self-checking cycle-accurate bitstream simulation for Project Euler Problem 19 on SLG46826V.

Verifies the full 101-year Gregorian calendar run (1900..2000 -> 171 Sundays in 1901..2000)
as well as a shorter 5-year check (1901..1904 including leap year 1904) directly against
Python's datetime.date ground truth!
"""

import datetime
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.slg46826 import SLG46826Simulator


def _load_mod():
    spec = importlib.util.spec_from_file_location("euler019_design", Path(__file__).parent / "design.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _expected_sundays(last_year: int) -> int:
    return sum(
        1
        for y in range(1901, last_year + 1)
        for m in range(1, 13)
        if datetime.date(y, m, 1).weekday() == 6
    )


def _sim_years(mod, years_from_1900: int) -> None:
    last_year = 1900 + years_from_1900 - 1
    expected = _expected_sundays(last_year)
    des = mod.build_design(years_from_1900=years_from_1900)
    sim = SLG46826Simulator(des.to_bytes())

    sim.set_virtual_inputs(0x40)  # Reset (VIRT1=1, VIRT2=0)
    sim.step_clock("OSC1", half_cycles=4)
    assert sim.read_cnt0() == 0 and sim.get_signal("DFF8") == 0

    sim.set_virtual_inputs(0xA0)  # Run (VIRT0=1, VIRT1=0, VIRT2=1)
    cycles = 0
    max_cycles = years_from_1900 * 12 * 5 + 100
    while cycles < max_cycles:
        sim.step_clock("OSC1", half_cycles=2)
        cycles += 1
        if sim.get_signal("DFF8"):
            break
    assert sim.get_signal("DFF8") == 1, f"1901..{last_year}: timed out after {cycles} cycles"

    sim.step_clock("OSC1", half_cycles=4)
    ans = sim.read_cnt0()
    sim.step_clock("OSC1", half_cycles=100)
    assert sim.read_cnt0() == ans, "CNT0 drifted after done!"

    print(f"  [1901..{last_year}] cycles={cycles:,} ({cycles/2048:.2f} ms @ 2.048 MHz) -> CNT0={ans} (expected {expected})")
    assert ans == expected, f"1901..{last_year}: got {ans}, expected {expected}"


def run_test() -> bool:
    mod = _load_mod()
    _sim_years(mod, 5)    # 1901..1904 (tests 1900 non-leap + 1904 leap)
    _sim_years(mod, 101)  # Full Problem 19: 1901..2000 -> 171
    print("PASS Project Euler 019 on SLG46826V!")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
