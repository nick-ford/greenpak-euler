"""Self-checking cycle-accurate bitstream simulation for Project Euler Problem 1 on SLG46826V."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.slg46826 import SLG46826Simulator
import importlib.util


def _load_design():
    spec = importlib.util.spec_from_file_location("euler001_design", Path(__file__).parent / "design.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.build_design()


def run_test() -> bool:
    design = _load_design()
    raw = design.to_bytes()
    sim = SLG46826Simulator(raw)

    # Hold reset (VIRT1=1, VIRT0=0)
    sim.set_virtual_inputs(0x40)
    sim.step_clock("OSC1", half_cycles=4)
    assert sim.read_cnt0() == 0
    assert sim.read_cnt2() == 0
    assert sim.get_signal("DFF3") == 0

    # Release reset and start (VIRT0=1, VIRT1=0)
    sim.set_virtual_inputs(0x80)

    # Step up to 1,001,000 OSC1 cycles (~488 ms @ 2.048 MHz) until DFF3 (done) asserts
    cycles = 0
    done = 0
    max_cycles = 1_005_000
    batch = 5_000
    while cycles < max_cycles:
        for _ in range(batch):
            sim.step_clock("OSC1", half_cycles=2)
            cycles += 1
            if sim.get_signal("DFF3"):
                done = 1
                break
        if done:
            break

    assert done == 1, f"Timed out waiting for done after {cycles} cycles"

    # Let final half-cycle settle (OSC1 falls 1->0 when disabled) and verify clock stays halted
    sim.step_clock("OSC1", half_cycles=4)
    cnt0_at_done = sim.read_cnt0()
    cnt2_at_done = sim.read_cnt2()
    sim.step_clock("OSC1", half_cycles=200)
    assert sim.read_cnt0() == cnt0_at_done, "CNT0 changed after done!"
    assert sim.read_cnt2() == cnt2_at_done, "CNT2 changed after done!"

    low16 = cnt0_at_done
    high8 = (256 - cnt2_at_done) & 0xFF
    answer = (high8 << 16) | low16
    expected = sum(n for n in range(1, 1000) if n % 3 == 0 or n % 5 == 0)

    print(f"SLG46826V Simulation completed in {cycles:,} cycles ({cycles / 2048.0:.2f} ms @ 2.048 MHz)")
    print(f"  CNT0 (0x7C..0x7D) = {low16} (0x{low16:04X})")
    print(f"  CNT2 (0x7E)       = {cnt2_at_done} -> high8 = {high8} (0x{high8:02X})")
    print(f"  24-bit Result     = {answer} (expected {expected})")
    assert answer == expected, f"MISMATCH: got {answer}, expected {expected}"
    print("PASS Project Euler 001 on SLG46826V!")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if run_test() else 1)
