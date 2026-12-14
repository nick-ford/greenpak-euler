"""Project Euler Problem 120 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: Let r be the remainder when (a-1)^n + (a+1)^n is divided by a^2.
         For 3 <= a <= 1000, find sum r_max(a).
Answer:  333082500 (0x13DA89E4).

Architecture — 2D Triangular Vernier + Prescaled Duty-Cycle & PGen Accumulator:
  By binomial expansion, r_max(a) = 2*a*floor((a-1)/2). Grouping consecutive pairs into
  4-tuples (4m+1, 4m+2, 4m+3, 4m+4) for m = 0..249 yields the exact positive-term sum:
      sum_{a=3}^{1000} r_max(a) = sum_{m=0}^{249} (64*m^2 + 56*m + 14)
                                = 250*14 + 56*sum_{a=1}^{249} a + 64*sum_{m=1}^{249} sum_{a=m}^{249} a.
  Hardware executes this exact triple sum autonomously at OSC2/2 = 12.5 MHz (~79.7 s):
    - /64 Prescaler: CNT1 (/8 on OSC2_25M_DIV4 -> /32: 4 HI, 28 LO!) + RIPP_CNT (/2 -> r0).
      * ~CNT1_OUT is HIGH for 28/32 = 56/64 clocks (exact 56x linear weight with zero extra LUTs!)
      * slow_clk = r0 & (~CNT1_OUT) inside MF1/LUT3_7 clocks the Vernier every 64 OSC2 cycles.
    - Inner Vernier (CNT5 /(N+1), CNT6 /N on slow_clk; N = 249):
      * Generates win_a (DFF2) of descending widths a = 249, 248, ..., 1 per sweep.
    - Upper-Triangle Mask (CNT7 /N on CNT_END from CNT6 + MF7/LUT3_13 + DFF6 in_upper):
      * Because CNT6 (/N) emits N+1 pulses per N*(N+1) sweep, CNT7 shifts by -1 slot each sweep,
        clearing in_upper right after a == m so in_upper == 1 iff a >= m!
    - Sweep Counter (CNT3 /(N+1) on inner_done):
      * Sweep 0 (CNT3_OUT=1): accumulates 56*a for all a=1..N via ~CNT1_OUT.
      * Sweeps 1..N (CNT3_OUT=0): accumulates 64*a for a >= m via in_upper.
    - Constant +14 Generator (PGen 16-bit 0x00FE = 7 ones / 16 clocks -> 14 ones per 32-clock ~r0):
      * Emits +14 during every inner_done tick (startup + ends of sweeps 0..N-1 -> 250 * 14 = 3,500).
    - Zero-Glitch 32-bit Accumulator (CNT0 on OSC2_25M with KEEP = ~acc_en, CNT2, CNT4).
"""

from tools.slg46826 import SLG46826Design


def build_design(n: int = 249) -> SLG46826Design:
    """Build SLG46826V solver for sum_{m=0}^{n} (64*m^2 + 56*m + 14) (n=249 -> a=3..1000)."""
    if not (2 <= n <= 254):
        raise ValueError(f"n must be 2..254, got {n}")

    d = SLG46826Design(name="euler-120-square-remainders", control_code=0b0001, pattern_id=0x78)

    # Virtual inputs (0x7A): VIRT0=run, VIRT1=active-high CNT rst, VIRT2=active-low DFF/PGen/Ripp nRST
    d.set_virtual_inputs_init(0xA0)

    # LUT2_0: osc_pd = (~I2C_VIRT0) | done [active-high Force Power-Down for OSC2!]
    # Using matrix_pd=True (Table 59 bit 1033=0) forces OSC2 completely OFF when done=1,
    # overriding CNT0/CNT1 auto-power-on!
    d.config_lut2(0, "I2C_VIRT0", "DFF8", lambda en, done: (1 - en) | done,
                  desc="osc_pd = (~VIRT0) | done [Force Power-Down OSC2]")

    # 25 MHz / 2 = 12.5 MHz internal oscillator (80 ns period -> ~79.7 s for n=249)
    d.config_osc("OSC2", always_on=True, post_div=2, matrix_div=1, matrix_out=True,
                 enable_src="LUT2_0", matrix_pd=True)

    # --- /64 Prescaler: CNT1 (/8 on OSC2_25M_DIV4 = /32: 4 HI, 28 LO) + RIPP_CNT (/2 -> r0) ---
    # MF1: CNT1 + LUT3_7 computes slow_clk = r0 & (~CNT1_OUT) (rises at t=36 mod 64, 100% glitch-free)
    d.config_cnt8_to_lut3(
        1,
        data=7,
        clk_src="OSC2_25M_DIV4",
        dly_in="I2C_VIRT1",
        lut_in0="RIPP_OUT0",
        lut_in1="GND",
        fn=lambda r0, _0, c1: r0 & (1 - c1),
        mode="cnt_high",
        cnt_desc="Prescaler /32 (4 HI, 28 LO -> ~CNT1_OUT = 56/64!)",
        lut_desc="slow_clk = r0 & (~CNT1_OUT) [/64, glitch-free]",
    )
    r0, _, _ = d.config_ripp_cnt(
        sv=0,
        ev=1,
        clk="CNT1_OUT",
        nset="I2C_VIRT2",
        up="VDD",
        ranged=True,
        desc="Prescaler /2 (r0: 32 cyc LO, 32 cyc HI)",
    )

    # PGen (COMBO2_3): 16-bit 0x03F8 (7 ones in D[9..3]) -> 14 ones in every 32-clock ~r0 window
    # (D[0..2]=0 and D[15..10]=0 guarantees exact 14 pulses even on startup t=0..31!)
    pgen_out = d.config_pgen(
        pattern=0x03F8,
        size=16,
        clk="OSC2_OUT",
        nrst="I2C_VIRT2",
        desc="16-bit 7/16 pulse train (0x03F8 -> exact 14 pulses per ~r0)",
    )

    # --- Inner Vernier: CNT5 (/(n+1)) & CNT6 (/n) on slow_clk ---
    d.config_cnt8(5, data=n, clk_src="EXT", ext_clk="LUT3_7", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Inner Vernier /{n+1}")
    d.config_cnt8(6, data=n - 1, clk_src="EXT", ext_clk="LUT3_7", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Inner Vernier /{n}")

    # LUT2_1: inner_done_raw = CNT5_OUT & CNT6_OUT -> Deglitch Filter (~52 ns spike rejection)
    # eliminates any ~3 ns overlap runt glitch at t=n^2 while passing the 5,120 ns real pulse cleanly!
    d.config_lut2(1, "CNT5_OUT", "CNT6_OUT", lambda c5, c6: c5 & c6,
                  desc="inner_done_raw = CNT5_OUT & CNT6_OUT")
    idn_filt = d.config_filter("LUT2_1", desc="inner_done deglitched (~52 ns filter rejects t=n^2 runt)")

    # --- Outer Sweep Counter: CNT3 (/(n+1)) on deglitched inner_done ---
    # Sweep m=0: CNT3_OUT=1; Sweeps m=1..n: CNT3_OUT=0; End of sweep n: CNT3_OUT rises 0->1 -> done!
    d.config_cnt8(3, data=n, clk_src="EXT", ext_clk=idn_filt, dly_in="I2C_VIRT1",
                  mode="cnt_high", desc=f"Outer sweep /{n+1} (OUT=1 on sweep 0 and done)")

    # --- Upper-Triangle Diagonal Counter (MF7: CNT7 /n on CNT_END from CNT6) ---
    # Ascending win_a (d_win_a = (~CNT5_OUT) & (CNT6_OUT | win_a)) runs a = 1, 2, ..., n and is
    # 0 during inner_done (leaving inner_done 100% free for +14!).
    # Because CNT6 (/n) pulses n+1 times per sweep, CNT7_OUT rises 0->1 at the exact start of
    # a = n-k on sweep k (k=1..n-1) and a = n on sweep n, latching DFF6 (in_upper) HIGH for
    # a = n-k..n so each a in 1..n is accumulated exactly a times (sum a^2)!
    d.config_cnt8_to_lut3(
        7,
        data=n - 1,
        clk_src="CNT_END",
        dly_in="I2C_VIRT1",
        lut_in0=idn_filt,
        lut_in1="GND",
        fn=lambda idn, _0, _c7: 0 if idn else 1,
        mode="cnt_high",
        cnt_desc=f"Diagonal a==m counter /{n} (on CNT_END from CNT6)",
        lut_desc="not_inner_done = ~inner_done (resets in_upper at sweep start)",
    )
    d.config_dff3(6, clk="CNT7_OUT", d="VDD", nrst_or_nset="LUT3_13", is_nset=False, init=0,
                  desc="in_upper flag (sets at CNT7_OUT, resets at inner_done)")

    # --- Ascending Inner Window (a = 1, 2, ..., n; 0 during inner_done!) ---
    # Clock DFF2 on CNT1_OUT (rises 28 OSC2 clocks AFTER slow_clk updated CNT5/CNT6 -> zero hold-time race!)
    d.config_lut3(0, "DFF2", "CNT6_OUT", "CNT5_OUT", lambda w, c6, c5: (1 - c5) & (c6 | w),
                  desc="d_win_a = (~CNT5_OUT) & (CNT6_OUT | win_a) [a = 1..n]")
    d.config_dff2(2, clk="CNT1_OUT", d="LUT3_0", init=0,
                  desc="win_a state FF (latches d_win_a 28 clocks after slow_clk)")

    # --- Rate Selector & Constant +14 Gate ---
    # Sweep 0 (CNT3_OUT=1): 56/64 via ~CNT1_OUT; Sweeps 1..n (CNT3_OUT=0): 64/64 when in_upper=1
    d.config_lut3(1, "CNT3_OUT", "CNT1_OUT", "DFF6", lambda s0, c1, up: (1 - c1) if s0 else up,
                  desc="rate_en = CNT3_OUT ? (~CNT1_OUT) : in_upper")
    d.config_lut3(2, idn_filt, r0, pgen_out, lambda idn, br0, pg: idn & (1 - br0) & pg,
                  desc="c14_en = inner_done & (~r0) & PGEN [+14/sweep]")

    # LUT3_4: not_acc_en = ~((d_win_a & rate_en) | c14_en) -> drives CNT0_KEEP directly!
    d.config_lut3(4, "LUT3_0", "LUT3_1", "LUT3_2", lambda wa, re, c14: 0 if ((wa & re) | c14) else 1,
                  desc="not_acc_en = ~((d_win_a & rate_en) | c14_en) -> CNT0_KEEP")

    # DFF8: done latches 1 on CNT3_OUT rising 0->1 at end of sweep n (r0=1 -> c14_en=0, win_a=0!)
    d.config_dff3(8, clk="CNT3_OUT", d="VDD", nrst_or_nset="I2C_VIRT2", is_nset=False, init=0,
                  desc="done flag (halts OSC2 with not_acc_en=1)")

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
