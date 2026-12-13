"""Self-checking bitstream simulation testbench for designs/starter."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from designs.starter.design import build_design
from tools.slg46826 import SLG46826Simulator


def run_test() -> bool:
    design = build_design()
    sim = SLG46826Simulator(design.to_bytes())

    # Reset via VIRT1=1, VIRT0=0
    sim.set_virtual_inputs(0x40)
    sim.step_clock("OSC0", half_cycles=4)
    assert sim.read_cnt0() == 0, f"Expected CNT0=0 after reset, got {sim.read_cnt0()}"

    # Enable counting (VIRT0=1, VIRT1=0) and step 100 OSC0 cycles
    sim.set_virtual_inputs(0x80)
    sim.step_clock("OSC0", half_cycles=200)
    assert sim.read_cnt0() == 100, f"Expected CNT0=100, got {sim.read_cnt0()}"

    # Pause counting (VIRT0=0, VIRT1=0) and step 50 OSC0 cycles -> must hold 100
    sim.set_virtual_inputs(0x00)
    sim.step_clock("OSC0", half_cycles=100)
    assert sim.read_cnt0() == 100, f"Expected CNT0=100 while paused, got {sim.read_cnt0()}"

    # Step enough cycles for CNT1 (/256) to toggle DFF1
    q0 = sim.get_signal("DFF1")
    sim.step_clock("OSC0", half_cycles=600)
    q1 = sim.get_signal("DFF1")
    assert q0 != q1, "Expected DFF1 blinky output to toggle"

    print(f"PASS starter-blinky-counter: CNT0={sim.read_cnt0()} (verified run/pause/reset + LED toggle)")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
