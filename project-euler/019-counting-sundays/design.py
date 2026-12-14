"""Project Euler Problem 19 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: 1 Jan 1900 was a Monday. How many Sundays fell on the first of the month during
         the twentieth century (1 Jan 1901 to 31 Dec 2000)?
Answer:  171 (0x00AB).

Architecture — Pure-Hardware Gregorian Calendar Engine (PGen + Ripple Counter + Prog Delay):
  Executes every Gregorian calendar rule directly inside SLG46826V silicon starting from
  the exact problem axiom (1 Jan 1900 = Monday) through 31 Dec 2000 (101 years / 1,212 months):
    - 3-bit Ripple Counter (COMBO3_6, SV=6, EV=4, FULL, UP=1):
        - Reset state Q=6 (110): idle
        - t=1 state Q=7 (111): injects exact +1 Monday pre-pulse into CNT1 (0 -> 6 = Mon, 1 Jan 1900)
        - Repeating 5-slot month cycle Q=0..4 (000..100):
            * Q=0 (000): check Sunday-on-1st (in_20c & CNT1_OUT) -> increment CNT0 (Sunday count!)
            * Q=1 (001): +1 DOW pulse if month >= 29 days (~is_feb | is_leap)
            * Q=2 (010): +1 DOW pulse if month >= 30 days (~is_feb)
            * Q=3 (011): +1 DOW pulse if month == 31 days (PGEN_OUT)
            * Q=4 (100): month_clk = s2 & ~s1 latches is_feb = CNT5_OUT, then 125 ns later
                         PROG_DLY_OUT advances CNT5 (/12) and PGen (12-bit 31-day mask 0x056B)
    - PGen (COMBO2_3, 12-bit circular pattern 0x056B): encodes 31-day months Jan..Dec
    - CNT1 (/7): Day-of-Week counter (Q=0 / OUT=1 iff Sunday)
    - CNT5 (/12): Month counter (OUT=1 on Jan; Dec->Jan rising edge clocks CNT6, CNT3, and in_20c)
    - CNT6 (/4 on CNT_END from CNT5) + embedded LUT3_12: is_leap = in_20c & CNT6_OUT
        * 1900: in_20c=0 -> NOT leap (exact Gregorian century rule!)
        * 1904..2000: in_20c=1 & CNT6_OUT=1 -> leap year (including 2000 divisible by 400!)
    - CNT3 (/101): Year counter (1900..2000); Dec 2000 -> Jan 2001 rising edge latches done (DFF8)
    - CNT0 (16-bit UP, I2C 0x7C..0x7D, KEEP=done): counts Sundays on 1st of month -> 171!
"""

from tools.slg46826 import SLG46826Design


def build_design(years_from_1900: int = 101) -> SLG46826Design:
    """Build SLG46826V Gregorian calendar solver for [1901 .. 1900 + years_from_1900 - 1]."""
    if not (2 <= years_from_1900 <= 256):
        raise ValueError(f"years_from_1900 must be 2..256, got {years_from_1900}")

    d = SLG46826Design(name="euler-019-counting-sundays", control_code=0b0001, pattern_id=0xE9)

    # Virtual inputs (0x7A):
    #   VIRT0 (bit 7) = run enable, VIRT1 (bit 6) = active-high CNT reset,
    #   VIRT2 (bit 5) = active-low DFF/PGen/RippCnt nRST (0x40=reset, 0xA0=run)
    d.set_virtual_inputs_init(0xA0)

    # LUT2_0: osc_en = I2C_VIRT0 & (~done) [done = DFF8]
    d.config_lut2(0, "I2C_VIRT0", "DFF8", lambda en, done: en & (1 - done),
                  desc="osc_en = VIRT0 & ~done")

    # 2.048 MHz internal oscillator (488 ns period -> ~2.96 ms for 101 years!)
    d.config_osc("OSC1", always_on=False, post_div=1, matrix_div=1, matrix_out=True, enable_src="LUT2_0")

    # 3-bit Ripple Counter (COMBO3_6): SV=6 (110) -> 7 (111, Mon init) -> 0..4 (5 slots/month)
    s0, s1, s2 = d.config_ripp_cnt(
        sv=6,
        ev=4,
        clk="OSC1_OUT",
        nset="I2C_VIRT2",
        up="VDD",
        ranged=False,
        desc="5-slot/month + Mon-init sequencer (6->7->0..4)",
    )

    # LUT2_1: month_clk = s2 & (~s1) [HIGH strictly on Slot 4 (100)]
    d.config_lut2(1, s2, s1, lambda b2, b1: b2 & (1 - b1),
                  desc="month_clk = s2 & ~s1 (Slot 4)")

    # Standalone Programmable Delay (125 ns Both Edge Delay): guarantees 125 ns hold for is_feb!
    month_clk_dly = d.config_prog_dly(
        "LUT2_1",
        mode="both_delay",
        delay_ns=125,
        desc="month_clk delayed 125 ns (hold margin for is_feb)",
    )

    # PGen (COMBO2_3): 12-bit 31-day month pattern Jan..Dec
    # D[0]=Jan(1), D[11]=Feb(0), D[10]=Mar(1), D[9]=Apr(0), D[8]=May(1), D[7]=Jun(0),
    # D[6]=Jul(1), D[5]=Aug(1), D[4]=Sep(0), D[3]=Oct(1), D[2]=Nov(0), D[1]=Dec(1) -> 0x056B
    pgen_out = d.config_pgen(
        pattern=0x056B,
        size=12,
        clk=month_clk_dly,
        nrst="I2C_VIRT2",
        desc="12-bit 31-day month ROM (Jan..Dec = 0x056B)",
    )

    # CNT5 (MF5): /12 Month counter (OUT=1 on Jan; Dec->Jan rising edge clocks CNT6, CNT3, in_20c)
    d.config_cnt8(5, data=11, clk_src="EXT", ext_clk=month_clk_dly, dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Month counter /12 (OUT=1 on Jan)")

    # CNT6 (MF6): /4 Leap year counter on CNT_END from CNT5 + embedded LUT3_12: is_leap = in_20c & CNT6_OUT
    d.config_cnt8_to_lut3(
        6,
        data=3,
        clk_src="CNT_END",
        dly_in="I2C_VIRT1",
        lut_in0="DFF7",
        lut_in1="GND",
        fn=lambda in20c, _0, c6: in20c & c6,
        mode="cnt_high",
        cnt_desc="Leap-year /4 (on CNT_END from CNT5)",
        lut_desc="is_leap = in_20c & CNT6_OUT (1900=non-leap, 1904..2000=leap)",
    )

    # CNT3 (MF3): /101 Year counter (1900..2000 -> OUT rises 0->1 at Dec 2000 -> Jan 2001)
    d.config_cnt8(3, data=years_from_1900 - 1, clk_src="EXT", ext_clk="CNT5_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Year counter /{years_from_1900} (1900..{1900 + years_from_1900 - 1})")

    # DFF6: is_feb latches CNT5_OUT at Slot 4 rising edge (125 ns BEFORE CNT5 updates!)
    d.config_dff3(6, clk="LUT2_1", d="CNT5_OUT", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="is_feb flag (samples Jan=CNT5_OUT before month_clk_dly)")

    # DFF7: in_20c latches 1 on first Dec->Jan rising edge (1 Jan 1901)
    d.config_dff3(7, clk="CNT5_OUT", d="VDD", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="in_20c flag (1 for years >= 1901)")

    # DFF8: done latches 1 on Dec 2000 -> Jan 2001 rising edge of CNT3_OUT (363 ns before Slot 0!)
    d.config_dff3(8, clk="CNT3_OUT", d="VDD", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="done flag (halts OSC1 & freezes CNT0 before 1 Jan 2001)")

    # --- Day-of-Week Step Pulse Generator (MF2, MF4, MF7 + LUT2_2 + LUT3_0) ---
    # Slot 1 (001): ~is_feb | is_leap (>=29d); Slot 2 (010): ~is_feb (>=30d); Slot 3 (011): PGEN (31d)
    # Startup Q=7 (111): s2=1, s1=1, s0=1, PGEN=D[0]=1 -> emits exact +1 Monday pre-pulse!
    d.config_mf8_lut3(2, s0, pgen_out, "DFF6", lambda b0, p31, feb: p31 if b0 else (1 - feb),
                      desc="dow_hi = s0 ? is_31 : ~is_feb (Slots 2, 3 & Q=7)")
    d.config_mf8_lut3(4, s0, "DFF6", "LUT3_12", lambda b0, feb, leap: b0 & ((1 - feb) | leap),
                      desc="dow_lo = s0 & (~is_feb | is_leap) (Slot 1)")
    d.config_mf8_lut3(7, s1, "LUT3_8", "LUT3_10", lambda b1, hi, lo: hi if b1 else lo,
                      desc="dow_en_raw = s1 ? dow_hi : dow_lo")
    d.config_lut2(2, s2, s0, lambda b2, b0: (1 - b2) | b0,
                  desc="dow_ok = (~s2) | s0 (suppresses Q=6 and Q=4)")
    d.config_lut3(0, "OSC1_OUT", "LUT3_13", "LUT2_2", lambda clk, en, ok: (1 - clk) & en & ok,
                  desc="dow_clk = (~OSC1_OUT) & dow_en_raw & dow_ok [glitch-free]")

    # CNT1 (MF1): /7 Day-of-Week counter (Q=0 / OUT=1 iff Sunday; Q=6 after Q=7 Mon pre-pulse)
    d.config_cnt8(1, data=6, clk_src="EXT", ext_clk="LUT3_0", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Day-of-Week /7 (OUT=1 iff Sunday)")

    # --- Sunday-on-1st Detector & 16-bit I2C-Readable Accumulator (CNT0) ---
    # Sample on Slot 4 (month_clk=1) falling half-cycle (~OSC1_OUT=1, 244 ns after RIPP_CNT
    # and ~100 ns after month_clk_dly updated in_20c/done -> 100% immune to ripple glitches!).
    d.config_lut3(1, "DFF7", "CNT1_OUT", "LUT2_1", lambda c20, sun, mclk: c20 & sun & mclk,
                  desc="sun_en = in_20c & is_sunday & month_clk (Slot 4)")
    d.config_lut3(2, "OSC1_OUT", "LUT3_1", "GND", lambda clk, en, _: (1 - clk) & en,
                  desc="sun_clk = (~OSC1_OUT) & sun_en [100% ripple-glitch-free]")

    d.config_cnt0_fsm(
        data=0,
        clk_src="EXT",
        ext_clk="LUT3_2",
        dly_in="I2C_VIRT1",
        keep="DFF8",
        up="VDD",
        mode="cnt",
        edge="high",
        set_to_data=False,
        desc="16-bit Sunday count (I2C 0x7C..0x7D, KEEP=done)",
    )

    # Drive IO6 (Pin 10 onboard LED) HIGH when done
    d.config_io_output("IO6", "DFF8", mode="pp1x")

    return d
