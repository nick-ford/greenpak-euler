"""Project Euler Problem 1 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: Find the sum of all the multiples of 3 or 5 below 1000.
Answer:  233168 (0x038ED0 = 3 * 65536 + 36560).

Architecture — Glitch-Free Dual-CNT_END Vernier Beat-Frequency Pulse Accumulator:
  On SLG46826V silicon, 8-bit counters in high-level reset mode (cnt_high) reset to Q=0 (OUT=1),
  then on their first clock edge load DATA and count down to 0 every (DATA + 1) clocks:
    - Period-1000 chain: CNT6 (/10 on OSC1_2M) -> CNT7 (/100 on CNT_END).
      b_pulse = CNT6_OUT & CNT7_OUT (inside MF7, zero glitches!) fires at t = 1000 * m.
    - Period-999  chain: CNT4 (/9 on OSC1_2M)  -> CNT5 (/111 on CNT_END).
      a_pulse = CNT4_OUT & CNT5_OUT (inside MF5, zero glitches!) fires at t = 999 * m.
  For every integer m = 1, 2, ..., 999:
    - a_pulse fires at t = 999*m  -> opens window (DFF4 = 1).
    - b_pulse fires at t = 1000*m -> closes window (DFF4 = 0).
    - Window width = 1000*m - 999*m = m clock cycles (m = 1, 2, 3, ..., 999)!
    - CNT3 (mod-3, data=2, clocked directly by CNT5_OUT) is HIGH iff m % 3 == 0 (m = 3, 6, ..., 999).
    - CNT1 (mod-5, data=4, clocked directly by CNT5_OUT) is HIGH iff m % 5 == 0 (m = 5, 10, ..., 995).
    - Glitch-free clock gate acc_clk = (~OSC1_OUT) & window & (CNT3_OUT | CNT1_OUT) drives:
        CNT0 (16-bit UP counter, data=0 wrap per Fig. 48, I2C 0x7C..0x7D) -> sum[15:0]
        CNT2 (8-bit carry down-counter on CNT0_OUT, I2C 0x7E) -> sum[23:16] = (256 - CNT2) & 0xFF
    - At t = 999,000 (m = 999 end / m = 1000 start), a_pulse & b_pulse coincide with started=1
      -> sticky DFF3 (done) latches HIGH, disabling OSC1 via hardware OSC1_EN and lighting IO6!
"""

from tools.slg46826 import SLG46826Design


def build_design() -> SLG46826Design:
    d = SLG46826Design(name="euler-001-multiples-of-3-or-5", control_code=0b0001, pattern_id=0xE1)

    # Virtual inputs (0x7A): VIRT0 (bit 7) = run enable, VIRT1 (bit 6) = active-high reset
    d.set_virtual_inputs_init(0x80)

    # LUT2_0: nrst = ~I2C_VIRT1 (active-low async reset for DFFs)
    d.config_lut2(0, "I2C_VIRT1", "GND", lambda r, _: 0 if r else 1, desc="nrst = ~VIRT1")

    # LUT2_1: osc_en = I2C_VIRT0 & (~done)  [done = DFF3] -> hardware OSC1_EN
    d.config_lut2(1, "I2C_VIRT0", "DFF3", lambda en, done: en & (1 - done),
                  desc="osc_en = VIRT0 & ~done")

    # 2.048 MHz internal oscillator (OSC1) hardware-gated by LUT2_1 -> solves in 487.8 ms!
    d.config_osc("OSC1", always_on=False, post_div=1, matrix_div=1, matrix_out=True, enable_src="LUT2_1")

    # --- Vernier Period-1000 Chain (glitch-free CNT_END): CNT6 (/10) -> CNT7 (/100) ---
    # MF6: CNT6 (/10 on OSC1_2M) + LUT3_12 computes sticky d_done = done | done_trig
    d.config_cnt8_to_lut3(
        6,
        data=9,
        clk_src="OSC1_2M",
        dly_in="I2C_VIRT1",
        lut_in0="DFF3",
        lut_in1="LUT3_4",
        fn=lambda done, trig, _c6: done | trig,
        mode="cnt_high",
        cnt_desc="Period-1000 prescaler (/10)",
        lut_desc="d_done = done | done_trig (synchronous sticky hold)",
    )
    d.config_cnt8_to_lut3(
        7,
        data=99,
        clk_src="CNT_END",
        dly_in="I2C_VIRT1",
        lut_in0="GND",
        lut_in1="CNT6_OUT",
        fn=lambda _0, c6, c7: c6 & c7,
        mode="cnt_high",
        cnt_desc="Period-1000 main (/100 on CNT_END -> 1000 total)",
        lut_desc="b_pulse = CNT6_OUT & CNT7_OUT (t = 1000*m)",
    )

    # --- Vernier Period-999 Chain (glitch-free CNT_END): CNT4 (/9) -> CNT5 (/111) ---
    d.config_cnt8(4, data=8, clk_src="OSC1_2M", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Period-999 prescaler (/9)")
    d.config_cnt8_to_lut3(
        5,
        data=110,
        clk_src="CNT_END",
        dly_in="I2C_VIRT1",
        lut_in0="GND",
        lut_in1="CNT4_OUT",
        fn=lambda _0, c4, c5: c4 & c5,
        mode="cnt_high",
        cnt_desc="Period-999 main (/111 on CNT_END -> 999 total)",
        lut_desc="a_pulse = CNT4_OUT & CNT5_OUT (t = 999*m)",
    )

    # --- Frame state: started (DFF5), done (sticky DFF3), window (DFF4) ---
    # LUT2_2: ~CNT7_OUT -> rises 0->1 at t=10 (when CNT7 exits initial Q=0 state) -> latches started=1
    d.config_lut2(2, "CNT7_OUT", "GND", lambda c7, _: 1 - c7, desc="not_cnt7 = ~CNT7_OUT")
    d.config_dff3(5, clk="LUT2_2", d="VDD", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="started flag (latches at t=10)")

    # LUT3_4: done_trig = started & a_pulse & b_pulse (coincidence at t = 999,000!)
    d.config_lut3(4, "DFF5", "LUT3_11", "LUT3_13", lambda s, ap, bp: s & ap & bp,
                  desc="done_trig = started & a_pulse & b_pulse")
    # Synchronous + Sticky DFF3 (done): samples d_done = done | done_trig on OSC1_OUT rising edge (t=999,001)
    # -> immune to combinational transients AND cannot clear itself during OSC1 shutdown!
    d.config_dff3(3, clk="OSC1_OUT", d="LUT3_12", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="done flag (sync sticky latch, halts OSC1)")

    # LUT3_5: d_window = (a_pulse & ~b_pulse) | (window & ~b_pulse) = (~b_pulse) & (a_pulse | window)
    # Opens on a_pulse (t=999*m), closes on b_pulse (t=1000*m) -> width = m cycles (m = 1..999)!
    d.config_lut3(5, "DFF4", "LUT3_11", "LUT3_13", lambda w, ap, bp: (1 - bp) & (ap | w),
                  desc="d_window = (~b_pulse) & (a_pulse | window)")
    d.config_dff3(4, clk="OSC1_OUT", d="LUT3_5", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="window (width = m = 1..999)")

    # --- Divisibility detectors: mod-3 (CNT3) & mod-5 (CNT1) ---
    # Clocked directly by CNT5_OUT (rises at t=999*m for m=1,2,...,999; zero extra phase DFF needed!)
    d.config_cnt8(3, data=2, clk_src="EXT", ext_clk="CNT5_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Mod-3 detector (OUT=1 iff m % 3 == 0)")
    d.config_cnt8(1, data=4, clk_src="EXT", ext_clk="CNT5_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Mod-5 detector (OUT=1 iff m % 5 == 0)")

    # --- Accumulator clock gating ---
    # LUT3_6 (11th combo macrocell): acc_en = window & (CNT3_OUT | CNT1_OUT)
    d.config_lut3(6, "DFF4", "CNT3_OUT", "CNT1_OUT", lambda w, d3, d5: w & (d3 | d5),
                  desc="acc_en = window & (div3 | div5)")
    # LUT2_3: acc_clk = (~OSC1_OUT) & acc_en (glitch-free clock gate!)
    d.config_lut2(3, "OSC1_OUT", "LUT3_6", lambda clk, en: (1 - clk) & en,
                  desc="acc_clk = (~OSC1_OUT) & acc_en (glitch-free)")

    # --- 24-bit I2C-readable Hardware Result Accumulator ---
    # CNT0 (16-bit UP counter, I2C 0x7C..0x7D): data=0 reloads to 0 on 65535->0 wrap (Fig. 48), KEEP=done
    d.config_cnt0_fsm(
        data=0,
        clk_src="EXT",
        ext_clk="LUT2_3",
        dly_in="I2C_VIRT1",
        keep="DFF3",
        up="VDD",
        mode="cnt",
        edge="high",
        set_to_data=False,
        desc="24-bit Sum [15:0] (I2C 0x7C..0x7D, KEEP=done)",
    )
    # CNT2 (8-bit carry counter, I2C 0x7E): resets to 0, first CNT0_OUT -> 255, 2nd -> 254, 3rd -> 253
    # => high8 = (256 - CNT2) & 0xFF!
    d.config_cnt8(
        2,
        data=255,
        clk_src="EXT",
        ext_clk="CNT0_OUT",
        dly_in="I2C_VIRT1",
        mode="cnt_high",
        desc="24-bit Sum [23:16] carry counter (I2C 0x7E)",
    )

    # Drive IO6 (Pin 10 onboard LED) HIGH when computation finishes
    d.config_io_output("IO6", "DFF3", mode="pp1x")

    return d
