"""Starter SLG46826V smoke-test design: live 16-bit I2C counter + LED blinky on IO6 (Pin 10).

Resources used:
  - OSC0 (2.048 kHz)
  - CNT0 (16-bit UP counter, I2C-readable at 0x7C..0x7D, gated by I2C_VIRT0)
  - CNT1 (8-bit divider /256 -> ~8 Hz blink pulse)
  - DFF0 (toggle flip-flop -> ~4 Hz 50% duty square wave on IO6 / Pin 10)
  - IO6 (Pin 10 push-pull output -> SLG4DVKADV onboard LED)
"""

from tools.slg46826 import SLG46826Design


def build_design() -> SLG46826Design:
    d = SLG46826Design(name="starter-blinky-counter", control_code=0b0001, pattern_id=0x01)

    # Enable 2.048 kHz internal oscillator (always on, /1)
    d.config_osc("OSC0", always_on=True, post_div=1, matrix_div=1, matrix_out=True)

    # Default virtual inputs: VIRT0=1 (bit 7 of 0x7A) enables counting; VIRT1=0 (bit 6) = reset
    d.set_virtual_inputs_init(0x80)

    # LUT2_0: gated clock = OSC0_OUT & I2C_VIRT0
    d.config_lut2(0, "OSC0_OUT", "I2C_VIRT0", lambda a, b: a & b, desc="gated_clk = OSC0 & VIRT0")

    # CNT0 (16-bit UP counter, I2C readable at 0x7C..0x7D): data=0 reloads to 0 on 65535->0 wrap (Fig. 48)
    d.config_cnt0_fsm(
        data=0,
        clk_src="EXT",
        ext_clk="LUT2_0",
        dly_in="I2C_VIRT1",
        keep="GND",
        up="VDD",
        mode="cnt",
        edge="high",
        set_to_data=False,
        desc="16-bit UP counter (I2C 0x7C..0x7D)",
    )

    # CNT1 (8-bit /256 divider on OSC0) -> ~8 Hz pulse
    d.config_cnt8(
        1,
        data=255,
        clk_src="OSC0_2K",
        dly_in="I2C_VIRT1",
        mode="cnt_high",
        desc="8-bit /256 blink divider",
    )

    # DFF1: toggle flip-flop (~4 Hz LED blink) using inverted Q feedback
    d.config_dff2(1, clk="CNT1_OUT", d="DFF1", init=0, invert_q=True, desc="Toggle FF (~4 Hz)")

    # Drive IO6 (Pin 10) with blinking square wave
    d.config_io_output("IO6", "DFF1", mode="pp1x")

    return d
