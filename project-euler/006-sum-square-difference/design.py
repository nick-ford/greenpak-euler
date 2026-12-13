"""Project Euler Problem 6 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: Find the difference between the sum of the squares of the first one hundred natural
         numbers and the square of the sum.
Answer:  25164150 (0x017FF976).

Architecture — Nested 2D Vernier + Glitch-Free Diagonal Phase-Shift Mask:
  Expands (sum_{a=1..N} a)^2 - sum_{a=1..N} a^2 = sum_{b=1..N} sum_{y=1..b} sum_{a=1..N, a!=b} a:
    - Inner Vernier (CNT6 /(N+1), CNT5 /N on OSC2/2 = 12.5 MHz):
        Generates win_a of descending widths a = N, N-1, ..., 2, 1 across N*(N+1) cycles per sweep!
        inner_done = CNT5_OUT & CNT6_OUT (inside MF5/LUT3_11) pulses once every N*(N+1) cycles.
    - Outer Vernier (CNT3 /N, CNT1 /(N+1) clocked by inner_done):
        Generates win_b of ascending widths b = 1, 2, ..., N sweeps (all after s = 0!).
        Together win_a & win_b emits exactly (sum_{i=1..N} i)^2 pulses (25,502,500 for N=100).
    - Diagonal a == b Mask (CNT7 /N clocked by diag_clk = CNT1_OUT ? CNT5_OUT : CNT6_OUT in MF6):
        During normal sweeps (CNT1_OUT=0), CNT6_OUT (/(N+1)) clocks CNT7 exactly N times per
        N*(N+1)-cycle sweep (0 mod N phase shift -> stays locked to a = b across all b sweeps).
        During each CNT1_OUT=1 sweep (once per b, including s=0), CNT5_OUT (/N) clocks CNT7
        N+1 times (+1 extra clock -> exact -1 phase shift). Because CNT1_OUT only switches at
        inner_done where CNT5_OUT == CNT6_OUT == 1, the mux is 100% glitch-free on silicon!
        Since win_a counts descending (k=0 -> a=N, ..., k=N-1 -> a=1), advancing CNT7 by -1 on
        each CNT1_OUT=1 sweep locks CNT7_OUT=1 onto a=1 for b=1, a=2 for b=2, ..., a=N for b=N!
    - 32-bit I2C-readable Hardware Accumulator (CNT0 + CNT2 + CNT4):
        Accumulates acc_clk = (~OSC2_OUT) & win_a & win_b & (~CNT7_OUT) = 25,164,150 exact pulses!
"""

from tools.slg46826 import SLG46826Design


def build_design(n: int = 100) -> SLG46826Design:
    if not (2 <= n <= 254):
        raise ValueError(f"N must be 2..254, got {n}")

    d = SLG46826Design(name="euler-006-sum-square-difference", control_code=0b0001, pattern_id=0xE6)

    # Virtual inputs (0x7A):
    #   VIRT0 (bit 7) = run enable, VIRT1 (bit 6) = active-high CNT reset,
    #   VIRT2 (bit 5) = active-low DFF nRST (0 during reset=0x40, 1 during run=0xA0)
    d.set_virtual_inputs_init(0xA0)

    # LUT2_1: osc_en = I2C_VIRT0 & (~done) [done = DFF8]
    d.config_lut2(1, "I2C_VIRT0", "DFF8", lambda en, done: en & (1 - done),
                  desc="osc_en = VIRT0 & ~done")

    # 25 MHz / 2 = 12.5 MHz internal oscillator (80 ns period -> ~8.16 s for N=100)
    d.config_osc("OSC2", always_on=False, post_div=2, matrix_div=1, matrix_out=True, enable_src="LUT2_1")

    # --- Inner Vernier: CNT6 (/(N+1)) & CNT5 (/N) on OSC2_25M ---
    # MF5: CNT5 (/N) + LUT3_11 computes inner_done = (~OSC2_OUT) & CNT5_OUT & CNT6_OUT.
    # Gating by ~OSC2_OUT eliminates the CNT5/CNT6 overlap runt glitch at t=N^2 and shifts
    # CNT1/CNT3 updates to the OSC2 falling edge (40 ns setup/hold margin before DFF7/DFF8)!
    d.config_cnt8_to_lut3(
        5,
        data=n - 1,
        clk_src="OSC2_25M",
        dly_in="I2C_VIRT1",
        lut_in0="OSC2_OUT",
        lut_in1="CNT6_OUT",
        fn=lambda clk, c6, c5: (1 - clk) & c6 & c5,
        mode="cnt_high",
        cnt_desc=f"Inner Vernier /{n}",
        lut_desc="inner_done = (~OSC2_OUT) & CNT5_OUT & CNT6_OUT [glitch-free]",
    )
    # MF6: CNT6 (/(N+1)) + LUT3_12 computes diag_clk = CNT1_OUT ? CNT5_OUT : CNT6_OUT
    # Glitch-free because CNT1_OUT only transitions at inner_done where CNT5_OUT == CNT6_OUT == 1!
    d.config_cnt8_to_lut3(
        6,
        data=n,
        clk_src="OSC2_25M",
        dly_in="I2C_VIRT1",
        lut_in0="CNT5_OUT",
        lut_in1="CNT1_OUT",
        fn=lambda c5, c1, c6: c5 if c1 else c6,
        mode="cnt_high",
        cnt_desc=f"Inner Vernier /{n+1}",
        lut_desc="diag_clk = CNT1_OUT ? CNT5_OUT : CNT6_OUT [glitch-free -1 shift]",
    )

    # --- Outer Vernier: CNT3 (/N) & CNT1 (/(N+1)) clocked by inner_done ---
    d.config_cnt8(3, data=n - 1, clk_src="EXT", ext_clk="LUT3_11", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Outer Vernier /{n}")
    d.config_cnt8(1, data=n, clk_src="EXT", ext_clk="LUT3_11", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Outer Vernier /{n+1}")

    # --- Diagonal a == b Mask Counter: CNT7 (/N) clocked by diag_clk ---
    d.config_cnt8(7, data=n - 1, clk_src="EXT", ext_clk="LUT3_12", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Diagonal a==b mask /{n} (aligns idx=N..1 with b=1..N)")

    # --- Window Flip-Flops: win_a (DFF2, descending N..1) and win_b (DFF7, ascending 1..N) ---
    # LUT3_0: d_win_a = (~CNT5_OUT) & (CNT6_OUT | win_a)? No: CNT6 is /(N+1), CNT5 is /N ->
    # At t=0: CNT6=1, CNT5=1; t=N: CNT5=1 (closes); t=N+1: CNT6=1 (opens for width N-1); ...
    # At t=0 (s=0), win_a opens at t=1 (b=0 anyway so win_b=0!); during sweep s>=1:
    # t=N*(N+1)*s: CNT6=1 & CNT5=1 -> opens win_a for width N (until t+N)!
    d.config_lut3(0, "DFF2", "CNT6_OUT", "CNT5_OUT", lambda w, c6, c5: c6 | (w & (1 - c5)),
                  desc="d_win_a = CNT6_OUT | (win_a & ~CNT5_OUT) [a = N..1]")
    d.config_dff2(2, clk="OSC2_OUT", d="LUT3_0", init=0, desc="win_a (width = a = N, N-1, ..., 1)")

    # LUT3_1: d_win_b = (~CNT1_OUT) & (CNT3_OUT | win_b) [b = 1, 2, ..., N, all after s=0!]
    d.config_lut3(1, "DFF7", "CNT3_OUT", "CNT1_OUT", lambda w, c3, c1: (1 - c1) & (c3 | w),
                  desc="d_win_b = (~CNT1_OUT) & (CNT3_OUT | win_b) [b = 1..N]")
    d.config_dff3(7, clk="OSC2_OUT", d="LUT3_1", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="win_b (width = b = 1..N sweeps)")

    # DFF6 (COMBO3_3): started flag! Latches on first win_b rising edge at s=N (b=1)
    d.config_dff3(6, clk="DFF7", d="VDD", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="started flag (latches on first win_b rising edge at s=N)")

    # --- Synchronous Sticky DONE Register (DFF8 clocked by OSC2_OUT, 40 ns after inner_done) ---
    d.config_lut3(2, "DFF6", "CNT1_OUT", "CNT3_OUT", lambda s, c1, c3: s & c1 & c3,
                  desc="done_trig = started & CNT1_OUT & CNT3_OUT")
    d.config_lut2(0, "DFF8", "LUT3_2", lambda done, trig: done | trig,
                  desc="d_done = done | done_trig [synchronous, glitch-free]")
    d.config_dff3(8, clk="OSC2_OUT", d="LUT2_0", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="done flag (synchronous sticky latch, halts OSC2)")

    # --- Accumulator Clock Gate ---
    d.config_lut3(6, "DFF2", "DFF7", "CNT7_OUT", lambda wa, wb, diag: wa & wb & (1 - diag),
                  desc="acc_en = win_a & win_b & ~diag (masks a == b)")
    d.config_lut2(3, "OSC2_OUT", "LUT3_6", lambda clk, en: (1 - clk) & en,
                  desc="acc_clk = (~OSC2_OUT) & acc_en (glitch-free)")

    # --- 32-bit I2C-readable Hardware Accumulator (CNT0 + CNT2 + CNT4) ---
    d.config_cnt0_fsm(
        data=0,
        clk_src="EXT",
        ext_clk="LUT2_3",
        dly_in="I2C_VIRT1",
        keep="DFF8",
        up="VDD",
        mode="cnt",
        edge="high",
        set_to_data=False,
        desc="32-bit Sum [15:0] (I2C 0x7C..0x7D, KEEP=done)",
    )
    d.config_cnt8(2, data=255, clk_src="EXT", ext_clk="CNT0_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="32-bit Sum [23:16] carry counter (I2C 0x7E)")
    d.config_cnt8(4, data=255, clk_src="EXT", ext_clk="CNT2_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="32-bit Sum [31:24] carry counter (I2C 0x7F)")

    # Drive IO6 (Pin 10 onboard LED) HIGH when done
    d.config_io_output("IO6", "DFF8", mode="pp1x")

    return d
