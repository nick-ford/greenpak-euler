"""Project Euler Problem 5 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: What is the smallest positive number that is evenly divisible by all of the numbers from 1 to 20?
Answer:  232792560 (0x0DE021F0).

Architecture — Parallel 5-Counter Hardware Divisibility Search + 32-bit Counter:
  All 5 hardware modulo counters and the 32-bit candidate counter n run in parallel on OSC2/2 (12.5 MHz,
  80 ns period for ample silicon timing margin -> solves n = 1..232,792,560 in ~18.6 seconds!):
    - CNT1 (period 144 = 16*9): checks divisibility by 2, 3, 4, 6, 8, 9, 12, 16, 18
    - CNT3 (period  35 = 5*7):  checks divisibility by 5, 7, 10, 14, 15, 20
    - CNT5 (period 143 = 11*13): checks divisibility by 11, 13
    - CNT6 (period  17): checks divisibility by 17
    - CNT7 (period  19): checks divisibility by 19
  Together these 5 parallel counters test every divisor in {1..20} on every single clock tick n = 1, 2, 3, ...
  Meanwhile, the 32-bit I2C-readable counter tracks n directly:
    - CNT0 (16-bit UP, data=0 wrap per Fig. 48, I2C 0x7C..0x7D): n[15:0]
    - CNT2 (8-bit carry down-counter on CNT0_OUT, I2C 0x7E):     n[23:16] = (256 - CNT2) & 0xFF
    - CNT4 (8-bit carry down-counter on CNT2_OUT, I2C 0x7F):     n[31:24] = (256 - CNT4) & 0xFF
  The exact cycle all 5 modulo counters simultaneously assert OUT=1 (with started=1),
  d_done = done | all5 immediately asserts CNT0_KEEP (freezing n with zero +1 overshoot!),
  and DFF6 latches done=1 on the next clock edge, shutting down OSC2 and lighting IO6 (Pin 10).
"""

from typing import Tuple
from tools.slg46826 import SLG46826Design


def build_design(mods: Tuple[int, int, int, int, int] = (144, 35, 143, 17, 19)) -> SLG46826Design:
    m1, m3, m5, m6, m7 = mods
    for m in mods:
        if not (1 <= m <= 256):
            raise ValueError(f"Each modulus must be 1..256, got {m}")

    d = SLG46826Design(name="euler-005-smallest-multiple", control_code=0b0001, pattern_id=0xE5)

    # Virtual inputs (0x7A): VIRT0 (bit 7) = run enable, VIRT1 (bit 6) = active-high reset
    d.set_virtual_inputs_init(0x80)

    # LUT2_0: nrst = ~I2C_VIRT1
    d.config_lut2(0, "I2C_VIRT1", "GND", lambda r, _: 0 if r else 1, desc="nrst = ~VIRT1")

    # LUT2_1: osc_en = I2C_VIRT0 & (~done)  [done = DFF6]
    d.config_lut2(1, "I2C_VIRT0", "DFF6", lambda en, done: en & (1 - done),
                  desc="osc_en = VIRT0 & ~done")

    # 25 MHz / 2 = 12.5 MHz internal oscillator (80 ns period -> ~18.6 s for 232,792,560 cycles)
    d.config_osc("OSC2", always_on=False, post_div=2, matrix_div=1, matrix_out=True, enable_src="LUT2_1")

    # 5 parallel modulo counters checking all divisors 1..20 directly on OSC2_25M (pre-divided to 12.5 MHz)
    d.config_cnt8(1, data=m1 - 1, clk_src="OSC2_25M", dly_in="I2C_VIRT1", mode="cnt_high",
                  desc=f"Mod-{m1} counter (16*9)")
    d.config_cnt8(3, data=m3 - 1, clk_src="OSC2_25M", dly_in="I2C_VIRT1", mode="cnt_high",
                  desc=f"Mod-{m3} counter (5*7)")
    d.config_cnt8(5, data=m5 - 1, clk_src="OSC2_25M", dly_in="I2C_VIRT1", mode="cnt_high",
                  desc=f"Mod-{m5} counter (11*13)")
    d.config_cnt8(6, data=m6 - 1, clk_src="OSC2_25M", dly_in="I2C_VIRT1", mode="cnt_high",
                  desc=f"Mod-{m6} counter")
    d.config_cnt8(7, data=m7 - 1, clk_src="OSC2_25M", dly_in="I2C_VIRT1", mode="cnt_high",
                  desc=f"Mod-{m7} counter")

    # started flag (DFF7): latches 1 on t=1 when CNT7 exits initial reset Q=0 (OUT: 1->0)
    d.config_lut2(2, "CNT7_OUT", "GND", lambda c7, _: 1 - c7, desc="not_cnt7 = ~CNT7_OUT")
    d.config_dff3(7, clk="LUT2_2", d="VDD", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="started flag (latches at t=1)")

    # 6-input AND (5 modulo counters + started) + sticky done hold
    d.config_lut3(0, "CNT1_OUT", "CNT3_OUT", "CNT5_OUT", lambda a, b, c: a & b & c,
                  desc="g1 = CNT1 & CNT3 & CNT5")
    d.config_lut3(1, "CNT6_OUT", "CNT7_OUT", "DFF7", lambda a, b, s: a & b & s,
                  desc="g2 = CNT6 & CNT7 & started")
    d.config_lut3(2, "DFF6", "LUT3_0", "LUT3_1", lambda done, g1, g2: done | (g1 & g2),
                  desc="d_done = done | (g1 & g2) [drives CNT0_KEEP + DFF6.D]")

    # Synchronous sticky done latch (DFF6)
    d.config_dff3(6, clk="OSC2_OUT", d="LUT3_2", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="done flag (sync sticky latch, halts OSC2)")

    # 32-bit I2C-readable candidate counter n = CNT4:CNT2:CNT0
    # CNT0_KEEP = LUT3_2 (d_done) freezes CNT0 on the exact cycle n = lcm(1..20) with zero +1 overshoot!
    d.config_cnt0_fsm(
        data=0,
        clk_src="OSC2_25M",
        dly_in="I2C_VIRT1",
        keep="LUT3_2",
        up="VDD",
        mode="cnt",
        edge="high",
        set_to_data=False,
        desc="32-bit n[15:0] (I2C 0x7C..0x7D, KEEP=d_done)",
    )
    d.config_cnt8(2, data=255, clk_src="EXT", ext_clk="CNT0_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="32-bit n[23:16] carry counter (I2C 0x7E)")
    d.config_cnt8(4, data=255, clk_src="EXT", ext_clk="CNT2_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="32-bit n[31:24] carry counter (I2C 0x7F)")

    # Drive IO6 (Pin 10 onboard LED) HIGH when found
    d.config_io_output("IO6", "DFF6", mode="pp1x")

    return d
