"""Project Euler Problem 1 on Renesas GreenPAK SLG46826V (100% autonomous on-chip hardware!).

Problem: Find the sum of all the multiples of 3 or 5 below 1000.
Answer:  233168 (0x038ED0 = 3 * 65536 + 36560).

Architecture — Vernier Beat-Frequency Pulse Accumulator:
  Because the SLG46826V has 8 hardware counters (1x16-bit + 7x8-bit) and 19 LUTs/17 DFFs,
  we eliminate adders and multipliers completely using a beat-frequency Vernier pair:
    - Period-1000 chain: CNT6 (/10) -> CNT7 (/100). b_pulse = CNT6_OUT & CNT7_OUT (inside MF7!).
      Fires for 1 clock cycle at t = 989 + 1000*k.
    - Period-999  chain: CNT1 (/9)  -> CNT5 (/111). a_pulse = CNT1_OUT & CNT5_OUT (inside MF1!).
      Fires for 1 clock cycle at t = 989 + 999*k.
  Since 10*99 = 9*110 = 990, both chains coincide at t = 989 (k = 0)!
  For each frame k = 0..998:
    - Window opens on b_pulse (t = 989 + 1000*k) and closes on a_pulse (t = 989 + 999*(k+1)).
    - Window width = (989 + 999*(k+1)) - (989 + 1000*k) = 999 - k = n  (n = 999, 998, ..., 1!).
    - CNT3 (mod-3) + DFF6 (1-frame phase align, init=1) asserts div3 iff (999 - k) % 3 == 0.
    - CNT4 (mod-5) asserts div5 iff (999 - k) % 5 == 0.
    - When window & (div3 | div5) is HIGH, OSC2_OUT pulses feed the 24-bit I2C-readable accumulator:
        CNT0 (16-bit UP counter, I2C 0x7C..0x7D) -> low 16 bits of sum
        CNT2 (8-bit down counter on CNT0_OUT, I2C 0x7E) -> high 8 bits = (255 - CNT2)
    - At k = 999 (t = 999989), b_pulse and a_pulse coincide again -> DFF3 (done) latches HIGH,
      disabling OSC2 via hardware OSC2_EN and lighting up IO6 (Pin 10 LED) in ~40 ms @ 25 MHz!
"""

from tools.slg46826 import SLG46826Design


def build_design() -> SLG46826Design:
    d = SLG46826Design(name="euler-001-multiples-of-3-or-5", control_code=0b0001, pattern_id=0xE1)

    # Virtual inputs (0x7A): VIRT0 (bit 7) = run enable, VIRT1 (bit 6) = active-high reset
    d.set_virtual_inputs_init(0x80)

    # LUT2_0: nrst = ~I2C_VIRT1 (active-low reset/set for DFFs)
    d.config_lut2(0, "I2C_VIRT1", "GND", lambda r, _: 0 if r else 1, desc="nrst = ~VIRT1")

    # LUT2_1: osc_en = I2C_VIRT0 & (~done)  [done = DFF3] -> drives hardware OSC2_EN!
    d.config_lut2(1, "I2C_VIRT0", "DFF3", lambda en, done: en & (1 - done),
                  desc="osc_en = VIRT0 & ~done")

    # 25 MHz internal oscillator (OSC2) hardware-gated by LUT2_1 (OSC2_EN)
    d.config_osc("OSC2", always_on=False, post_div=1, matrix_div=1, matrix_out=True, enable_src="LUT2_1")

    # --- Vernier Period-1000 Chain: CNT6 (/10) -> CNT7 (/100) ---
    # MF6: CNT6 (/10 on OSC2_25M) + LUT3_12 computes glitch-free frame_step = started & CNT7_OUT
    d.config_cnt8_to_lut3(
        6,
        data=9,
        clk_src="OSC2_25M",
        dly_in="I2C_VIRT1",
        lut_in0="CNT7_OUT",
        lut_in1="DFF5",     # started
        fn=lambda c7, s, _c6: c7 & s,
        mode="cnt_high",
        cnt_desc="Period-1000 prescaler (/10)",
        lut_desc="frame_step = started & CNT7_OUT (glitch-free)",
    )
    # MF7: CNT7 (/100 on CNT_END from CNT6) + LUT3_13 computes b_pulse = CNT7_OUT & CNT6_OUT
    d.config_cnt8_to_lut3(
        7,
        data=99,
        clk_src="CNT_END",
        dly_in="I2C_VIRT1",
        lut_in0="GND",
        lut_in1="CNT6_OUT",
        fn=lambda _0, c6, c7: c6 & c7,
        mode="cnt_high",
        cnt_desc="Period-1000 main (/100 -> 1000 total)",
        lut_desc="b_pulse = CNT6_OUT & CNT7_OUT",
    )

    # --- Vernier Period-999 Chain: CNT1 (/9) -> CNT5 (/111) ---
    # MF1: CNT1 (/9 on OSC2_25M) + LUT3_7 computes a_pulse = CNT1_OUT & CNT5_OUT
    d.config_cnt8_to_lut3(
        1,
        data=8,
        clk_src="OSC2_25M",
        dly_in="I2C_VIRT1",
        lut_in0="GND",
        lut_in1="CNT5_OUT",
        fn=lambda _0, c5, c1: c1 & c5,
        mode="cnt_high",
        cnt_desc="Period-999 prescaler (/9)",
        lut_desc="a_pulse = CNT1_OUT & CNT5_OUT",
    )
    # MF5: CNT5 (/111 on EXT_CLK = CNT1_OUT)
    d.config_cnt8(5, data=110, clk_src="EXT", ext_clk="CNT1_OUT", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Period-999 main (/111 -> 999 total)")

    # --- Frame state: started (DFF5), done (DFF3), window (DFF4) ---
    # LUT2_2: ~CNT7_OUT -> rising edge at t=999 (end of k=0 CNT7_OUT pulse) latches started=1
    # so frame_step = started & CNT7_OUT does NOT fire during k=0 (n=999) and first fires at k=1 (t=1989)!
    d.config_lut2(2, "CNT7_OUT", "GND", lambda c7, _: 1 - c7, desc="not_cnt7 = ~CNT7_OUT")
    d.config_dff3(5, clk="LUT2_2", d="VDD", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="started flag (latches after k=0)")

    # LUT3_4: done_trig = started & a_pulse & b_pulse (coincidence at k=999, t=999989)
    d.config_lut3(4, "DFF5", "LUT3_7", "LUT3_13", lambda s, ap, bp: s & ap & bp,
                  desc="done_trig = started & a_pulse & b_pulse")
    d.config_dff3(3, clk="OSC2_OUT", d="LUT3_4", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="done flag (halts OSC2)")

    # LUT3_5: d_window = b_pulse | (window & ~a_pulse)
    d.config_lut3(5, "DFF4", "LUT3_13", "LUT3_7", lambda w, bp, ap: bp | (w & (1 - ap)),
                  desc="d_window = b_pulse | (window & ~a_pulse)")
    d.config_dff3(4, clk="OSC2_OUT", d="LUT3_5", nrst_or_nset="LUT2_0", is_nset=False, init=0,
                  desc="window (width = n = 999..1)")

    # --- Divisibility detectors: mod-3 (CNT3 + DFF6) & mod-5 (CNT4) ---
    # Clocked by frame_step = LUT3_12 (started & b_pulse)
    d.config_cnt8(3, data=2, clk_src="EXT", ext_clk="LUT3_12", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Mod-3 frame counter")
    d.config_dff3(6, clk="LUT3_12", d="CNT3_OUT", nrst_or_nset="LUT2_0", is_nset=True, init=1,
                  desc="div3 (aligned to n=999,996,...,3)")
    d.config_cnt8(4, data=4, clk_src="EXT", ext_clk="LUT3_12", dly_in="I2C_VIRT1",
                  mode="cnt_high", desc="Mod-5 frame counter (n=995,990,...,5)")

    # --- Accumulator clock gating ---
    # LUT3_6 (11th combo macrocell): acc_en = window & (div3 | CNT4_OUT)
    d.config_lut3(6, "DFF4", "DFF6", "CNT4_OUT", lambda w, d3, d5: w & (d3 | d5),
                  desc="acc_en = window & (div3 | div5)")
    # LUT2_3: acc_clk = (~OSC2_OUT) & acc_en (glitch-free clock gating: acc_en only changes when ~OSC2_OUT == 0!)
    d.config_lut2(3, "OSC2_OUT", "LUT3_6", lambda clk, en: (1 - clk) & en,
                  desc="acc_clk = (~OSC2_OUT) & acc_en (glitch-free)")

    # --- 24-bit I2C-readable Hardware Result Accumulator ---
    # CNT0 (16-bit UP counter, I2C 0x7C..0x7D): sum[15:0], hardware-frozen by KEEP=done (DFF3)!
    d.config_cnt0_fsm(
        data=0xFFFF,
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
    # CNT2 (8-bit down counter, I2C 0x7E): clocked by CNT0_OUT carry; sum[23:16] = 255 - CNT2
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
