"""Project Euler Problem 28 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: Starting with the number 1 and moving to the right in a clockwise direction,
         what is the sum of the numbers on the diagonals in a 1001 by 1001 spiral?
Answer:  669171001 (0x27E26F69).

Architecture — 2D Ascending Triangular Vernier + PGen + Dual Deglitchers + OSC2 Force Power-Down:
  A (4N + 1) x (4N + 1) spiral has 2N rings (N = 250 -> 500 rings -> 1001 x 1001 spiral).
  Ring r has 4 corners summing to 16r^2 + 4r + 4. Pairing consecutive rings (2a-1, 2a) for a = 1..N:
      Ans(N) = 1 + sum_{a=1}^{N} (128*a^2 - 48*a + 20)
             = 1 + 20*N + 80*sum_{a=1}^{N} a + 128*sum_{a=1}^{N} a*(a - 1).
  Hardware executes this exact triple sum autonomously at OSC2/2 = 12.5 MHz (~160.6 s):
    - /128 Prescaler: CNT1 (/32 on OSC2_25M) + RIPP_CNT (/4 -> r0, r1) + MF1/LUT3_7 slow_clk.
    - Ascending Inner Vernier (CNT5 /(N+1), CNT6 /N on slow_clk; N = 250):
        * Generates ascending windows a = 1..250 (0 during inner_done).
        * Standalone FILTER (inverted, ~52 ns rejection) produces deglitched ~inner_done (resets DFF6).
        * Standalone PROG_DLY (125 ns both-edge delay) produces deglitched inner_done (clocks CNT3).
    - Diagonal Counter (CNT7 /N on CNT_END from CNT6 + MF7/LUT3_13 + DFF6 in_upper):
        * Across N sweeps, each a in 1..N has CNT7_OUT=1 once (rate 80/128 = 10/16 via PGen 0x03FF)
          and in_upper & ~CNT7_OUT exactly a-1 times (rate 128/128 = 100%) -> 128a^2 - 48a!
    - Constant 1 + 20*N via PGen (16-bit 0x03FF = 10 ones in D[9..0] with D[0]=1):
        * On startup inner_done (t=0..32 = 33 edges), D[0]=1 is sampled 3x -> 20 + 1 = 21 pulses!
        * On subsequent inner_done ticks (sweeps 1..N-1, 32 edges each) -> exact 20 pulses each!
    - 32-bit I2C-Readable Accumulator (CNT0 on OSC2_25M with KEEP=not_acc_en, CNT2, CNT4)
      + OSC2 Matrix Force Power-Down (bit 1033=0) halting OSC2 dead cold when done=1!
"""

from tools.slg46826 import SLG46826Design


def build_design(n: int = 250) -> SLG46826Design:
    """Build SLG46826V solver for a (4*n + 1) x (4*n + 1) spiral (n=250 -> 1001x1001 -> 669171001)."""
    if not (2 <= n <= 254):
        raise ValueError(f"n must be 2..254, got {n}")

    d = SLG46826Design(name="euler-028-number-spiral-diagonals", control_code=0b0001, pattern_id=0x28)

    # Virtual inputs (0x7A): VIRT0=run, VIRT1=active-high CNT rst, VIRT2=active-low DFF/PGen/Ripp nRST
    d.set_virtual_inputs_init(0xA0)

    # LUT2_0: osc_pd = (~I2C_VIRT0) | done [active-high Force Power-Down for OSC2!]
    d.config_lut2(0, "I2C_VIRT0", "DFF8", lambda en, done: (1 - en) | done,
                  desc="osc_pd = (~VIRT0) | done [Force Power-Down OSC2]")

    # 25 MHz / 2 = 12.5 MHz internal oscillator (80 ns period -> ~160.6 s for n=250)
    d.config_osc("OSC2", always_on=True, post_div=2, matrix_div=1, matrix_out=True,
                 enable_src="LUT2_0", matrix_pd=True)

    # --- /128 Prescaler: CNT1 (/8 on OSC2_25M_DIV4 = /32, invert_out=True) + RIPP_CNT (/4) ---
    # With invert_out=True on OSC2_25M_DIV4, CNT1_OUT stays 0 for 4 startup cycles (cyc 1..4)
    # before rising 0->1 -> r advances 00->01 dead-center inside PGen 0x83FE's 5-zero guard band
    # (D[0]=0, D[15]=1, D[14..10]=00000 -> exact +1 spiral center!), while every subsequent
    # inner_done r=00 window lasts 32 cycles (exact +20 per ring-pair)!
    d.config_cnt8_to_lut3(
        1,
        data=7,
        clk_src="OSC2_25M_DIV4",
        dly_in="I2C_VIRT1",
        lut_in0="RIPP_OUT0",
        lut_in1="RIPP_OUT1",
        fn=lambda r0, r1, c1: r1 & r0 & (1 - c1),
        mode="cnt_high",
        invert_out=True,
        cnt_desc="Prescaler /32 inverted (4 cyc LO on startup -> +1 center; 28 HI)",
        lut_desc="slow_clk = r1 & r0 & (~CNT1_OUT) [/128, 4-cyc glitch-free]",
    )
    r0, r1, _ = d.config_ripp_cnt(
        sv=0,
        ev=3,
        clk="CNT1_OUT",
        nset="I2C_VIRT2",
        up="VDD",
        ranged=True,
        desc="Prescaler /4 (r1:r0 = 0..3, 32 cyc each)",
    )

    # PGen (COMBO2_3): 16-bit 0x83FE (10 ones: D[15]=1, D[14..10]=00000 guard band, D[9..1]=1, D[0]=0)
    # 10/16 = 80/128 on diagonal, exact +1 on 4-cycle startup, exact +20 on every 32-cycle inner_done!
    pgen_out = d.config_pgen(
        pattern=0x83FE,
        size=16,
        clk="OSC2_OUT",
        nrst="I2C_VIRT2",
        desc="16-bit 10/16 pulse train (0x83FE -> 80/128 diag, +1 startup, +20/sweep)",
    )

    # --- Ascending Inner Vernier: CNT5 (/(n+1)) & CNT6 (/n) on slow_clk ---
    d.config_cnt8(5, data=n, clk_src="EXT", ext_clk="LUT3_7", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Inner Vernier /{n+1}")
    d.config_cnt8(6, data=n - 1, clk_src="EXT", ext_clk="LUT3_7", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Inner Vernier /{n}")

    # LUT2_1: inner_done_raw = CNT5_OUT & CNT6_OUT -> Deglitch Filter (inverted, ~52 ns rejection)
    d.config_lut2(1, "CNT5_OUT", "CNT6_OUT", lambda c5, c6: c5 & c6,
                  desc="inner_done_raw = CNT5_OUT & CNT6_OUT")
    not_idn = d.config_filter("LUT2_1", invert=True,
                              desc="not_inner_done deglitched (~52 ns filter, clocks CNT3 & resets DFF6)")

    # --- Outer Sweep Counter: CNT3 (/(n+1)) on deglitched ~inner_done ---
    # Clocks at start of Sweeps 1..n and right after Sweep n's +20 finishes -> wraps to 0 -> done!
    d.config_cnt8(3, data=n, clk_src="EXT", ext_clk=not_idn, dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Outer sweep /{n+1} (done right after sweep {n}'s +20)")

    # --- Diagonal Counter (MF7: CNT7 /n on CNT_END from CNT6 + LUT3_13) ---
    # Each a in 1..n has CNT7_OUT=1 once (80/128 via PGen) and in_upper & ~CNT7_OUT (a-1) times (128/128)!
    d.config_cnt8_to_lut3(
        7,
        data=n - 1,
        clk_src="CNT_END",
        dly_in="I2C_VIRT1",
        lut_in0=pgen_out,
        lut_in1="GND",
        fn=lambda pg, _0, c7: (1 - c7) | pg,
        mode="cnt_high",
        cnt_desc=f"Diagonal counter /{n} (on CNT_END from CNT6)",
        lut_desc="diag_rate = (~CNT7_OUT) | PGEN [128/128 upper, 80/128 diag]",
    )
    d.config_dff3(6, clk="CNT7_OUT", d="VDD", nrst_or_nset=not_idn, is_nset=False, init=0,
                  desc="in_upper flag (sets at CNT7_OUT, resets at inner_done)")

    # --- Ascending Inner Window (a = 1..n; 0 during inner_done!) ---
    # Clock DFF2 on CNT1_OUT (rises 32 clocks after slow_clk -> zero hold-time race!)
    d.config_lut3(0, "DFF2", "CNT6_OUT", "CNT5_OUT", lambda w, c6, c5: (1 - c5) & (c6 | w),
                  desc="d_win_a = (~CNT5_OUT) & (CNT6_OUT | win_a) [a = 1..n]")
    d.config_dff2(2, clk="CNT1_OUT", d="LUT3_0", init=0,
                  desc="win_a state FF (latches d_win_a after slow_clk)")

    # --- Accumulator Enable & Constant 1 + 20*n Gate ---
    d.config_lut3(1, "LUT3_0", "DFF6", "LUT3_13", lambda wa, up, dr: wa & up & dr,
                  desc="win_en = d_win_a & in_upper & diag_rate")
    d.config_lut3(2, not_idn, r0, r1, lambda nidn, br0, br1: (1 - nidn) & (1 - br0) & (1 - br1),
                  desc="c20_win = inner_done & (~r1) & (~r0) [1 cyc startup (+1), 32 cyc/sweep (+20)]")
    d.config_lut3(4, "LUT3_1", "LUT3_2", pgen_out, lambda wen, c20, pg: 0 if (wen | (c20 & pg)) else 1,
                  desc="not_acc_en = ~(win_en | (c20_win & PGEN)) -> CNT0_KEEP")

    # DFF8: done latches 1 on CNT3_OUT rising 0->1 at end of sweep n (r1=1,r0=1 -> c20_win=0, win_en=0!)
    d.config_dff3(8, clk="CNT3_OUT", d="VDD", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="done flag (Force Power-Downs OSC2 cleanly)")

    # --- 32-bit I2C-Readable Accumulator (CNT0 on OSC2_25M with KEEP=not_acc_en, CNT2, CNT4) ---
    d.config_cnt0_fsm(
        data=0,
        clk_src="OSC2_25M",
        dly_in="I2C_VIRT1",
        keep="LUT3_4",
        up="VDD",
        mode="cnt",
        edge="high",
        set_to_data=False,
        desc="32-bit Sum [15:0] (I2C 0x7C..0x7D, KEEP=not_acc_en)",
    )
    d.config_cnt8(2, data=255, clk_src="EXT", ext_clk="CNT0_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="32-bit Sum [23:16] carry counter (I2C 0x7E)")
    d.config_cnt8(4, data=255, clk_src="EXT", ext_clk="CNT2_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="32-bit Sum [31:24] carry counter (I2C 0x7F)")

    # Drive IO6 (Pin 10 onboard LED) HIGH when done
    d.config_io_output("IO6", "DFF8", mode="pp1x")

    return d
