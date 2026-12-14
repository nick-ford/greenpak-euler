"""SLG46826V Register Map, Bitstream Compiler, Resource Checker & Cycle-Accurate Simulator.

Derived directly from the official Renesas SLG46826 Datasheet (Rev 3.25) and
In-System Programming Guide for SLG46824/6 (Rev 1.5).

Memory spaces (256 bytes = 2048 bits each):
  - Block 0b000: Volatile Configuration RAM + live status/counter/virtual-I/O registers
  - Block 0b010: Non-Volatile Memory (MTP NVM, 16 pages x 16 bytes; Page 15 is read-only service page)
  - Block 0b011: Emulated Serial EEPROM (256 bytes, 16 pages x 16 bytes)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Tuple


# Factory default 256-byte NVM image (SLG46826, control code 0b0001, all IOs 1M pulldown input).
DEFAULT_NVM_HEX_LINES = [
    "00000000000000000000000000000000",  # 0x00
    "00000000000000000000000000000000",  # 0x10
    "00000000000000000000000000000000",  # 0x20
    "00000000000000000000000000000000",  # 0x30
    "00000000000000000000000000000000",  # 0x40
    "00000000000000000000000000000000",  # 0x50
    "00303000303030300000303030003030",  # 0x60
    "30303030000000000000000000000000",  # 0x70
    "00000000001422300C00000000000000",  # 0x80
    "00000000000000000000000000000000",  # 0x90
    "00000020000100000002010000020001",  # 0xA0
    "00000201000002000100000201000002",  # 0xB0
    "00010000020001000000010100000000",  # 0xC0
    "00000000000000000000000000000000",  # 0xD0
    "00000000000000000000000000000000",  # 0xE0
    "000000000000000000000000000000A5",  # 0xF0 (service page - never write to NVM)
]

DEFAULT_NVM = bytes.fromhex("".join(DEFAULT_NVM_HEX_LINES))
assert len(DEFAULT_NVM) == 256


# Table 21: Matrix Input Table (64 6-bit source signal IDs)
MATRIX_INPUTS: Dict[str, int] = {
    "GND": 0,
    "IO0_IN": 1,
    "IO1_IN": 2,
    "IO2_IN": 3,
    "IO3_IN": 4,
    "IO4_IN": 5,
    "IO5_IN": 6,
    "IO8_IN": 7,
    "IO9_IN": 8,
    "IO10_IN": 9,
    "IO11_IN": 10,
    "IO12_IN": 11,
    "IO13_IN": 12,
    "IO14_IN": 13,
    "LUT2_0": 14, "DFF0": 14,
    "LUT2_1": 15, "DFF1": 15,
    "LUT2_2": 16, "DFF2": 16,
    "LUT2_3": 17, "PGEN": 17,
    "LUT3_0": 18, "DFF3": 18,
    "LUT3_1": 19, "DFF4": 19,
    "LUT3_2": 20, "DFF5": 20,
    "LUT3_3": 21, "DFF6": 21,
    "LUT3_4": 22, "DFF7": 22,
    "LUT3_5": 23, "DFF8": 23,
    "LUT3_6": 24, "PIPE_OUT0": 24, "RIPP_OUT0": 24,
    "PIPE_OUT1": 25, "RIPP_OUT1": 25,
    "RIPP_OUT2": 26,
    "FILTER_OUT": 27,
    "PROG_DLY_OUT": 28,
    "CNT1_OUT": 29,
    "OSC1_OUT": 30,
    "OSC0_OUT": 31,
    "OSC2_OUT": 32,
    "CNT2_OUT": 33,
    "CNT3_OUT": 34,
    "CNT4_OUT": 35,
    "CNT5_OUT": 36,
    "CNT6_OUT": 37,
    "CNT7_OUT": 38,
    "LUT4_0": 39, "DFF9": 39, "MF0_LUT": 39,
    "LUT3_7": 40, "DFF10": 40, "MF1_LUT": 40,
    "LUT3_8": 41, "DFF11": 41, "MF2_LUT": 41,
    "LUT3_9": 42, "DFF12": 42, "MF3_LUT": 42,
    "LUT3_10": 43, "DFF13": 43, "MF4_LUT": 43,
    "LUT3_11": 44, "DFF14": 44, "MF5_LUT": 44,
    "LUT3_12": 45, "DFF15": 45, "MF6_LUT": 45,
    "LUT3_13": 46, "DFF16": 46, "MF7_LUT": 46,
    "CNT0_OUT": 47,
    "I2C_VIRT7": 48,
    "I2C_VIRT6": 49,
    "I2C_VIRT5": 50,
    "I2C_VIRT4": 51,
    "I2C_VIRT3": 52,
    "I2C_VIRT2": 53,
    "I2C_VIRT1": 54,
    "I2C_VIRT0": 55,
    "ACMP0H_OUT": 56,
    "ACMP1H_OUT": 57,
    "ACMP2L_OUT": 58,
    "ACMP3L_OUT": 59,
    "OSC1_OUT2": 60,
    "OSC0_OUT2": 61,
    "POR": 62,
    "VDD": 63,
}

# Table 22: Matrix Output Table (each output k occupies bits [6*k + 5 : 6*k] in bytes 0x00..0x47)
MATRIX_OUTPUTS: Dict[str, int] = {
    "LUT2_0_IN0": 0, "DFF0_CLK": 0,
    "LUT2_0_IN1": 1, "DFF0_D": 1,
    "LUT2_3_IN0": 2, "PGEN_CLK": 2,
    "LUT2_3_IN1": 3, "PGEN_NRST": 3,
    "LUT2_1_IN0": 4, "DFF1_CLK": 4,
    "LUT2_1_IN1": 5, "DFF1_D": 5,
    "LUT2_2_IN0": 6, "DFF2_CLK": 6,
    "LUT2_2_IN1": 7, "DFF2_D": 7,
    "LUT3_0_IN0": 8, "DFF3_CLK": 8,
    "LUT3_0_IN1": 9, "DFF3_D": 9,
    "LUT3_0_IN2": 10, "DFF3_NRST": 10,
    "LUT3_1_IN0": 11, "DFF4_CLK": 11,
    "LUT3_1_IN1": 12, "DFF4_D": 12,
    "LUT3_1_IN2": 13, "DFF4_NRST": 13,
    "LUT3_2_IN0": 14, "DFF5_CLK": 14,
    "LUT3_2_IN1": 15, "DFF5_D": 15,
    "LUT3_2_IN2": 16, "DFF5_NRST": 16,
    "LUT3_3_IN0": 17, "DFF6_CLK": 17,
    "LUT3_3_IN1": 18, "DFF6_D": 18,
    "LUT3_3_IN2": 19, "DFF6_NRST": 19,
    "LUT3_4_IN0": 20, "DFF7_CLK": 20,
    "LUT3_4_IN1": 21, "DFF7_D": 21,
    "LUT3_4_IN2": 22, "DFF7_NRST": 22,
    "LUT3_5_IN0": 23, "DFF8_CLK": 23,
    "LUT3_5_IN1": 24, "DFF8_D": 24,
    "LUT3_5_IN2": 25, "DFF8_NRST": 25,
    "LUT3_6_IN0": 26, "PIPE_IN": 26, "RIPP_UP": 26,
    "LUT3_6_IN1": 27, "PIPE_NRST": 27, "RIPP_STB": 27,
    "LUT3_6_IN2": 28, "PIPE_CLK": 28, "RIPP_CLK": 28,
    # MF0 (16-bit CNT0 / 4-bit LUT0 / DFF9): D=30, C=31, B=32, A=33
    "MF0_D": 30, "LUT4_0_IN0": 30, "DFF9_CLK": 30, "CNT0_DLY_IN": 30,
    "MF0_C": 31, "LUT4_0_IN1": 31, "DFF9_NRST": 31, "CNT0_EXT_CLK": 31,
    "MF0_B": 32, "LUT4_0_IN2": 32, "DFF9_NSET": 32, "CNT0_KEEP": 32,
    "MF0_A": 33, "LUT4_0_IN3": 33, "DFF9_D": 33, "CNT0_UP": 33,
    # MF1..MF7 (8-bit CNTn / 3-bit LUT(6+n) / DFF(9+n)): C=lowest, B=mid, A=highest
    "MF1_C": 34, "MF1_B": 35, "MF1_A": 36,
    "MF2_C": 37, "MF2_B": 38, "MF2_A": 39,
    "MF3_C": 40, "MF3_B": 41, "MF3_A": 42,
    "MF4_C": 43, "MF4_B": 44, "MF4_A": 45,
    "MF5_C": 46, "MF5_B": 47, "MF5_A": 48,
    "MF6_C": 49, "MF6_B": 50, "MF6_A": 51,
    "MF7_C": 52, "MF7_B": 53, "MF7_A": 54,
    "FILTER_IN": 55,
    "PROG_DLY_IN": 56,
    "OSC2_EN": 57,
    "OSC0_EN": 58,
    "OSC1_EN": 59,
    "VREF_PD": 60,
    "BG_PD": 61,
    "ACMP0H_PWRUP": 62,
    "ACMP1H_PWRUP": 63,
    "ACMP2L_PWRUP": 64,
    "ACMP3L_PWRUP": 65,
    "IO0_OUT": 67,
    "IO1_OUT": 68, "IO1_OE": 69,
    "IO2_OUT": 70,
    "IO3_OUT": 71,
    "IO4_OUT": 72, "IO4_OE": 73,
    "IO5_OUT": 74, "IO5_OE": 75,
    "IO6_OUT": 76,
    "IO7_OUT": 77,
    "IO8_OUT": 78, "IO8_OE": 79,
    "IO9_OUT": 80, "IO9_OE": 81,
    "IO10_OUT": 82, "IO10_OE": 83,
    "IO11_OUT": 84, "IO11_OE": 85,
    "IO12_OUT": 86, "IO12_OE": 87,
    "IO13_OUT": 88, "IO13_OE": 89,
    "IO14_OUT": 90, "IO14_OE": 91,
}

# Friendly aliases for MF1..MF7 inputs
for _idx in range(1, 8):
    _base = 34 + (_idx - 1) * 3
    MATRIX_OUTPUTS[f"LUT3_{6 + _idx}_IN0"] = _base
    MATRIX_OUTPUTS[f"LUT3_{6 + _idx}_IN1"] = _base + 1
    MATRIX_OUTPUTS[f"LUT3_{6 + _idx}_IN2"] = _base + 2
    MATRIX_OUTPUTS[f"DFF{9 + _idx}_CLK"] = _base
    MATRIX_OUTPUTS[f"DFF{9 + _idx}_NRST"] = _base + 1
    MATRIX_OUTPUTS[f"DFF{9 + _idx}_D"] = _base + 2
    MATRIX_OUTPUTS[f"CNT{_idx}_EXT_CLK"] = _base + 1
    MATRIX_OUTPUTS[f"CNT{_idx}_DLY_IN"] = _base + 2

# Counter clock source codes (4-bit SEL[3:0] in datasheet Table 59)
CNT_CLK_SOURCES: Dict[str, int] = {
    "OSC2_25M": 0b0000,
    "OSC2_25M_DIV4": 0b0001,
    "OSC1_2M": 0b0010,
    "OSC1_2M_DIV8": 0b0011,
    "OSC1_2M_DIV64": 0b0100,
    "OSC1_2M_DIV512": 0b0101,
    "OSC0_2K": 0b0110,
    "OSC0_2K_DIV8": 0b0111,
    "OSC0_2K_DIV64": 0b1000,
    "OSC0_2K_DIV512": 0b1001,
    "OSC0_2K_DIV4096": 0b1010,
    "OSC0_2K_DIV32768": 0b1011,
    "OSC0_2K_DIV262144": 0b1100,
    "CNT_END": 0b1101,
    "EXT": 0b1110,
}

# 8-bit CNT1..7 function & edge mode codes (4-bit in datasheet Table 59)
CNT8_MODES: Dict[str, int] = {
    "dly_both": 0b0000,
    "dly_fall": 0b0001,
    "dly_rise": 0b0010,
    "oneshot_both": 0b0011,
    "oneshot_fall": 0b0100,
    "oneshot_rise": 0b0101,
    "freq_both": 0b0110,
    "freq_fall": 0b0111,
    "freq_rise": 0b1000,
    "edet_both": 0b1001,
    "edet_fall": 0b1010,
    "edet_rise": 0b1011,
    "cnt_both": 0b1100,
    "cnt_fall": 0b1101,
    "cnt_rise": 0b1110,
    "cnt_high": 0b1111,
}

# 16-bit CNT0 mode (bits 1305:1304) & edge mode (bits 1307:1306)
CNT0_MODE_SEL = {"dly": 0b00, "oneshot": 0b01, "freq": 0b10, "cnt": 0b11}
CNT0_EDGE_SEL = {"both": 0b00, "fall": 0b01, "rise": 0b10, "high": 0b11}

# Oscillator matrix divider codes
OSC_MATRIX_DIV = {1: 0, 2: 1, 4: 2, 3: 3, 8: 4, 12: 5, 24: 6, 64: 7}
OSC_POST_DIV = {1: 0, 2: 1, 4: 2, 8: 3}

# IO register byte addresses (Table 59)
IO_REG_ADDR: Dict[str, Tuple[int, bool]] = {
    # pin_name: (byte_addr, has_reg_oe_bit7)
    "IO0": (0x61, True),
    "IO1": (0x62, False),
    "IO2": (0x64, True),
    "IO3": (0x65, True),
    "IO4": (0x66, False),
    "IO5": (0x67, False),
    "IO6": (0x6A, True),
    "IO7": (0x6B, True),
    "IO8": (0x6C, False),
    "IO9": (0x6E, False),
    "IO10": (0x6F, False),
    "IO11": (0x70, False),
    "IO12": (0x71, False),
    "IO13": (0x72, False),
    "IO14": (0x73, False),
}

# 8-bit Multi-Function macrocell exact bit locations from Datasheet Rev 3.25 Table 59
@dataclass(frozen=True)
class MF8Spec:
    index: int
    lut_name: str
    dff_name: str
    cnt_name: str
    cmo_c: int
    cmo_b: int
    cmo_a: int
    lut_out_mi: int
    cnt_out_mi: int
    lut_dff_sel_bit: int
    mode_bits: Tuple[int, int, int, int]  # [m3, m2, m1, m0] (MSB -> LSB)
    lut_byte: int
    clk_nibble_byte: int   # low nibble = clk_sel, high nibble = func/edge mode
    data_byte: int
    init_bits: Tuple[int, int]  # (msb, lsb)
    pol_bit: int
    sync_bit: int
    edet_bit: int


MF8_SPECS: Dict[int, MF8Spec] = {
    1: MF8Spec(1, "LUT3_7", "DFF10", "CNT1", 34, 35, 36, 40, 29, 1339, (1341, 1340, 1338, 1337), 0xA8, 0xA9, 0xAA, (1343, 1342), 1368, 1370, 1371),
    2: MF8Spec(2, "LUT3_8", "DFF11", "CNT2", 37, 38, 39, 41, 33, 1394, (1375, 1374, 1373, 1372), 0xAC, 0xAD, 0xAF, (1393, 1392), 1395, 1397, 1398),
    3: MF8Spec(3, "LUT3_9", "DFF12", "CNT3", 40, 41, 42, 42, 34, 1411, (1413, 1412, 1410, 1409), 0xB1, 0xB2, 0xB3, (1415, 1414), 1440, 1442, 1443),
    4: MF8Spec(4, "LUT3_10", "DFF13", "CNT4", 43, 44, 45, 43, 35, 1466, (1447, 1446, 1445, 1444), 0xB5, 0xB6, 0xB8, (1465, 1464), 1467, 1469, 1470),
    5: MF8Spec(5, "LUT3_11", "DFF14", "CNT5", 46, 47, 48, 44, 36, 1483, (1485, 1484, 1482, 1481), 0xBA, 0xBB, 0xBC, (1487, 1486), 1512, 1514, 1515),
    6: MF8Spec(6, "LUT3_12", "DFF15", "CNT6", 49, 50, 51, 45, 37, 1538, (1519, 1518, 1517, 1516), 0xBE, 0xBF, 0xC1, (1537, 1536), 1539, 1541, 1542),
    7: MF8Spec(7, "LUT3_13", "DFF16", "CNT7", 52, 53, 54, 46, 38, 1556, (1555, 1554, 1553, 1552), 0xC3, 0xC4, 0xC6, (1577, 1576), 1557, 1559, 1578),
}

# Combination LUT2 / DFF0..2 + PGen
COMBO_LUT2_SPECS = {
    0: {"sel_bit": 1232, "val_bits": (1155, 1152), "in0": 0, "in1": 1, "mi": 14},
    1: {"sel_bit": 1233, "val_bits": (1159, 1156), "in0": 4, "in1": 5, "mi": 15},
    2: {"sel_bit": 1234, "val_bits": (1163, 1160), "in0": 6, "in1": 7, "mi": 16},
    3: {"sel_bit": 1235, "val_bits": (1167, 1164), "in0": 2, "in1": 3, "mi": 17},
}

# Combination LUT3_0..5 / DFF3..8
COMBO_LUT3_SPECS = {
    0: {"sel_bit": 1236, "byte": 0x94, "in0": 8, "in1": 9, "in2": 10, "mi": 18},
    1: {"sel_bit": 1238, "byte": 0x95, "in0": 11, "in1": 12, "in2": 13, "mi": 19},
    2: {"sel_bit": 1239, "byte": 0x96, "in0": 14, "in1": 15, "in2": 16, "mi": 20},
    3: {"sel_bit": 1240, "byte": 0x97, "in0": 17, "in1": 18, "in2": 19, "mi": 21},
    4: {"sel_bit": 1241, "byte": 0x98, "in0": 20, "in1": 21, "in2": 22, "mi": 22},
    5: {"sel_bit": 1242, "byte": 0x99, "in0": 23, "in1": 24, "in2": 25, "mi": 23},
}


def lut_truth_table(num_inputs: int, fn: Callable[..., int]) -> int:
    """Compute LUT truth table bitmask where bit i = fn(in0, in1, ...) for index i."""
    val = 0
    for idx in range(1 << num_inputs):
        args = [(idx >> b) & 1 for b in range(num_inputs)]
        if fn(*args):
            val |= 1 << idx
    return val


def to_intel_hex(data: bytes) -> str:
    """Encode 256-byte GreenPAK bitstream to Intel HEX format (16 bytes/record)."""
    lines: List[str] = []
    for addr in range(0, len(data), 16):
        chunk = data[addr : addr + 16]
        rec_len = len(chunk)
        rec = [rec_len, (addr >> 8) & 0xFF, addr & 0xFF, 0x00] + list(chunk)
        checksum = (-sum(rec)) & 0xFF
        hex_body = "".join(f"{b:02X}" for b in rec + [checksum])
        lines.append(f":{hex_body}")
    lines.append(":00000001FF")
    return "\n".join(lines) + "\n"


def from_intel_hex(text: str) -> bytes:
    """Decode a 256-byte Intel HEX configuration file."""
    buf = bytearray(256)
    for raw in text.splitlines():
        line = raw.strip()
        if not line or not line.startswith(":"):
            continue
        rec = bytes.fromhex(line[1:])
        if (sum(rec) & 0xFF) != 0:
            raise ValueError(f"Intel HEX checksum mismatch: {line}")
        length = rec[0]
        addr = (rec[1] << 8) | rec[2]
        rtype = rec[3]
        if rtype == 0x00:
            buf[addr : addr + length] = rec[4 : 4 + length]
        elif rtype == 0x01:
            break
    return bytes(buf)


class SLG46826Design:
    """Declarative SLG46826V circuit builder and 256-byte bitstream compiler."""

    def __init__(self, name: str = "untitled", control_code: int = 0b0001, pattern_id: int = 0x01):
        self.name = name
        self.mem = bytearray(DEFAULT_NVM)
        self.used_resources: Dict[str, str] = {}
        self._claimed_slots: Dict[str, str] = {}
        self.routes: Dict[str, str] = {}
        self.set_i2c_control_code(control_code)
        self.mem[0xCB] = pattern_id & 0xFF

    def _claim(self, slot: str, owner: str) -> None:
        if slot in self._claimed_slots:
            raise ValueError(
                f"SLG46826 macrocell conflict on {slot}: already claimed by {self._claimed_slots[slot]}, cannot assign {owner}"
            )
        self._claimed_slots[slot] = owner

    # ---- Low-level bit helpers ----
    def set_bit(self, bit_index: int, value: int) -> None:
        if not (0 <= bit_index < 2048):
            raise ValueError(f"Bit index out of range: {bit_index}")
        byte_idx = bit_index >> 3
        bit_off = bit_index & 7
        if value:
            self.mem[byte_idx] |= 1 << bit_off
        else:
            self.mem[byte_idx] &= ~(1 << bit_off)

    def get_bit(self, bit_index: int) -> int:
        return (self.mem[bit_index >> 3] >> (bit_index & 7)) & 1

    def set_bits(self, lsb: int, width: int, value: int) -> None:
        for i in range(width):
            self.set_bit(lsb + i, (value >> i) & 1)

    def get_bits(self, lsb: int, width: int) -> int:
        val = 0
        for i in range(width):
            val |= self.get_bit(lsb + i) << i
        return val

    # ---- I2C & System configuration ----
    def set_i2c_control_code(self, code: int) -> None:
        if not (0 <= code <= 15):
            raise ValueError("I2C control code must be 0..15")
        self.mem[0xCA] = code & 0x0F

    def set_virtual_inputs_init(self, byte_val: int) -> None:
        """Set initial NVM/RAM value of Virtual Inputs (0x7A: bit7=VIRT0 .. bit0=VIRT7)."""
        self.mem[0x7A] = byte_val & 0xFF

    # ---- Connection Matrix ----
    def connect(self, dest: str, src: str) -> None:
        if dest not in MATRIX_OUTPUTS:
            raise KeyError(f"Unknown matrix destination '{dest}'")
        if src not in MATRIX_INPUTS:
            raise KeyError(f"Unknown matrix source '{src}'")
        out_idx = MATRIX_OUTPUTS[dest]
        in_idx = MATRIX_INPUTS[src]
        self.set_bits(out_idx * 6, 6, in_idx)
        self.routes[dest] = src

    # ---- GPIO configuration ----
    def config_io_output(
        self,
        pin: str,
        src: str,
        mode: str = "pp1x",
        oe_src: Optional[str] = None,
    ) -> None:
        """Configure a GPIO pin as digital output driven by matrix signal `src`."""
        if pin not in IO_REG_ADDR:
            raise KeyError(f"Unknown pin '{pin}'")
        byte_addr, has_reg_oe = IO_REG_ADDR[pin]
        mode_map = {"pp1x": 0b00, "pp2x": 0b01, "od1x": 0b10, "od2x": 0b11}
        if mode not in mode_map:
            raise ValueError(f"Unknown output mode '{mode}'")
        # Digital input w/o Schmitt (00), output mode in [3:2], floating pull (00)
        val = (mode_map[mode] << 2)
        if has_reg_oe:
            val |= 0x80  # reg bit 7 = output enable
        else:
            self.connect(f"{pin}_OE", oe_src or "VDD")
        self.mem[byte_addr] = val
        self.connect(f"{pin}_OUT", src)
        self.used_resources[pin] = f"OUT <- {src} ({mode})"

    def config_io_input(self, pin: str, pull: str = "down_1m", schmitt: bool = False) -> None:
        if pin not in IO_REG_ADDR:
            raise KeyError(f"Unknown pin '{pin}'")
        byte_addr, has_reg_oe = IO_REG_ADDR[pin]
        pull_map = {
            "float": (0b00, 0),
            "down_10k": (0b01, 0),
            "down_100k": (0b10, 0),
            "down_1m": (0b11, 0),
            "up_10k": (0b01, 1),
            "up_100k": (0b10, 1),
            "up_1m": (0b11, 1),
        }
        res_sel, up_sel = pull_map[pull]
        val = (1 if schmitt else 0) | (res_sel << 4) | (up_sel << 6)
        self.mem[byte_addr] = val
        if not has_reg_oe:
            self.connect(f"{pin}_OE", "GND")
        self.used_resources[pin] = f"IN ({pull})"

    # ---- Oscillators ----
    def config_osc(
        self,
        osc: str,
        always_on: bool = True,
        post_div: int = 1,
        matrix_div: int = 1,
        matrix_out: bool = True,
        enable_src: Optional[str] = None,
        matrix_pd: bool = False,
    ) -> None:
        """Configure OSC0 (2.048 kHz), OSC1 (2.048 MHz), or OSC2 (25 MHz).

        When `matrix_pd=True`, bit[1]=0 selects Matrix Power-Down mode (Datasheet Table 59):
        `enable_src` acts as active-high Force Power-Down (1=STOP oscillator even when counters
        use it; 0=run according to `always_on`/auto-on).
        """
        osc = osc.upper()
        reg_map = {"OSC1": (0x80, 1050, "OSC1_EN"), "OSC2": (0x81, 1051, "OSC2_EN"), "OSC0": (0x82, 1049, "OSC0_EN")}
        if osc not in reg_map:
            raise KeyError(f"Unknown oscillator '{osc}'")
        addr, out_en_bit, en_dest = reg_map[osc]
        val = (1 if always_on else 0)
        if enable_src is not None:
            if not matrix_pd:
                val |= 1 << 1  # bit[1]=1: matrix force-on select
            self.connect(en_dest, enable_src)
        val |= (OSC_POST_DIV[post_div] & 0x3) << 3
        val |= (OSC_MATRIX_DIV[matrix_div] & 0x7) << 5
        self.mem[addr] = val
        self.set_bit(out_en_bit, 1 if matrix_out else 0)
        mode_s = "matrix_pd" if matrix_pd else f"always_on={always_on}"
        self.used_resources[osc] = f"post=/{post_div} mat=/{matrix_div} {mode_s}"

    # ---- Combination 2-bit LUT / DFF0..2 ----
    def config_lut2(self, idx: int, in0: str, in1: str, fn: Callable[[int, int], int], desc: str = "") -> str:
        name = f"LUT2_{idx}"
        self._claim(f"COMBO2_{idx}", name)
        spec = COMBO_LUT2_SPECS[idx]
        self.set_bit(spec["sel_bit"], 0)
        tt = lut_truth_table(2, fn)
        self.set_bits(spec["val_bits"][1], 4, tt)
        self.connect(f"LUT2_{idx}_IN0", in0)
        self.connect(f"LUT2_{idx}_IN1", in1)
        self.used_resources[name] = desc or f"2-LUT(tt=0x{tt:X}, {in0}, {in1})"
        return name

    def config_dff2(self, idx: int, clk: str, d: str, init: int = 0, invert_q: bool = False, latch: bool = False, desc: str = "") -> str:
        if idx not in (0, 1, 2):
            raise ValueError("2-bit combo DFF index must be 0..2")
        name = f"DFF{idx}"
        self._claim(f"COMBO2_{idx}", name)
        spec = COMBO_LUT2_SPECS[idx]
        self.set_bit(spec["sel_bit"], 1)
        val = ((1 if latch else 0) << 3) | ((1 if invert_q else 0) << 2) | ((init & 1) << 1)
        self.set_bits(spec["val_bits"][1], 4, val)
        self.connect(f"DFF{idx}_CLK", clk)
        self.connect(f"DFF{idx}_D", d)
        self.used_resources[name] = desc or f"DFF(clk={clk}, d={d}, init={init})"
        return name

    # ---- Combination 3-bit LUT0..5 / DFF3..8 + LUT3_6 (Pipe/Ripp macrocell) ----
    def config_lut3(self, idx: int, in0: str, in1: str, in2: str, fn: Callable[[int, int, int], int], desc: str = "") -> str:
        name = f"LUT3_{idx}"
        if idx == 6:
            self._claim("COMBO3_PIPE", name)
            self.set_bit(1257, 0)  # 0: 3-bit LUT6
            tt = lut_truth_table(3, fn)
            self.mem[0x9C] = tt & 0xFF
            self.connect("LUT3_6_IN0", in0)
            self.connect("LUT3_6_IN1", in1)
            self.connect("LUT3_6_IN2", in2)
            self.used_resources[name] = desc or f"3-LUT(tt=0x{tt:02X}, {in0}, {in1}, {in2})"
            return name
        self._claim(f"COMBO3_{idx}", name)
        spec = COMBO_LUT3_SPECS[idx]
        self.set_bit(spec["sel_bit"], 0)
        tt = lut_truth_table(3, fn)
        self.mem[spec["byte"]] = tt & 0xFF
        self.connect(f"LUT3_{idx}_IN0", in0)
        self.connect(f"LUT3_{idx}_IN1", in1)
        self.connect(f"LUT3_{idx}_IN2", in2)
        self.used_resources[name] = desc or f"3-LUT(tt=0x{tt:02X}, {in0}, {in1}, {in2})"
        return name

    def config_dff3(
        self,
        dff_idx: int,
        clk: str,
        d: str,
        nrst_or_nset: str = "VDD",
        is_nset: bool = False,
        init: int = 0,
        invert_q: bool = False,
        latch: bool = False,
        desc: str = "",
    ) -> str:
        """Configure combination DFF3..DFF8 (corresponding to 3-bit LUT0..5)."""
        combo_idx = dff_idx - 3
        if combo_idx not in COMBO_LUT3_SPECS:
            raise ValueError("Combination 3-input DFF index must be 3..8")
        name = f"DFF{dff_idx}"
        self._claim(f"COMBO3_{combo_idx}", name)
        spec = COMBO_LUT3_SPECS[combo_idx]
        self.set_bit(spec["sel_bit"], 1)
        val = (
            ((1 if latch else 0) << 7)
            | ((1 if invert_q else 0) << 6)
            | ((1 if is_nset else 0) << 5)
            | ((init & 1) << 4)
        )
        self.mem[spec["byte"]] = val
        self.connect(f"DFF{dff_idx}_CLK", clk)
        self.connect(f"DFF{dff_idx}_D", d)
        self.connect(f"DFF{dff_idx}_NRST", nrst_or_nset)
        self.used_resources[name] = desc or f"DFF(clk={clk}, d={d}, {'nSET' if is_nset else 'nRST'}={nrst_or_nset})"
        return name

    # ---- Multi-Function 16-bit CNT0 / FSM0 / 4-bit LUT0 / DFF9 ----
    def config_cnt0_fsm(
        self,
        data: int,
        clk_src: str = "EXT",
        ext_clk: Optional[str] = None,
        dly_in: str = "GND",
        keep: str = "GND",
        up: str = "GND",
        mode: str = "cnt",
        edge: str = "rise",
        set_to_data: bool = False,
        init: str = "bypass",
        invert_out: bool = False,
        sync: bool = False,
        desc: str = "",
    ) -> str:
        """Configure MF0 as Single 16-bit CNT0 / FSM0 (I2C-readable at 0x7C..0x7D)."""
        if not (0 <= data <= 0xFFFF):
            raise ValueError("CNT0 data must be 0..65535")
        self._claim("MF0", "CNT0")
        # Single CNT/DLY mode code = 0000001 on bits [1286,1285,1282,1284,1283,1281,1280]
        # -> bit 1280 = 1, others = 0.
        self.mem[0xA0] = (0x01) | ((1 if set_to_data else 0) << 7)
        self.connect("MF0_A", up)
        self.connect("MF0_B", keep)
        self.connect("MF0_C", ext_clk or "GND")
        self.connect("MF0_D", dly_in)
        self.mem[0xA3] = (
            (CNT0_MODE_SEL[mode] & 0x3)
            | ((CNT0_EDGE_SEL[edge] & 0x3) << 2)
            | ((CNT_CLK_SOURCES[clk_src] & 0xF) << 4)
        )
        init_map = {"bypass": 0b00, "0": 0b01, "1": 0b10}
        self.mem[0xA4] = (1 if invert_out else 0) | ((init_map[init] & 0x3) << 1)
        self.mem[0xA5] = data & 0xFF
        self.mem[0xA6] = (data >> 8) & 0xFF
        self.set_bit(1336, 1 if sync else 0)
        self.used_resources["CNT0"] = desc or f"16b {mode}(data={data}, clk={clk_src}, up={up})"
        return "CNT0_OUT"

    def config_lut4_0(self, in0: str, in1: str, in2: str, in3: str, fn: Callable[[int, int, int, int], int], desc: str = "") -> str:
        """Configure MF0 as Single 4-bit LUT0."""
        self._claim("MF0", "LUT4_0")
        self.mem[0xA0] = 0x00
        tt = lut_truth_table(4, fn)
        self.mem[0xA1] = tt & 0xFF
        self.mem[0xA2] = (tt >> 8) & 0xFF
        self.connect("MF0_D", in0)
        self.connect("MF0_C", in1)
        self.connect("MF0_B", in2)
        self.connect("MF0_A", in3)
        self.used_resources["LUT4_0"] = desc or f"4-LUT(tt=0x{tt:04X})"
        return "LUT4_0"

    # ---- Multi-Function 8-bit CNT1..7 / LUT3_7..13 / DFF10..16 ----
    def _set_mf8_mode(self, idx: int, lut_dff_sel: int, mode4: int) -> None:
        spec = MF8_SPECS[idx]
        self.set_bit(spec.lut_dff_sel_bit, lut_dff_sel & 1)
        for bit_pos, shift in zip(spec.mode_bits, (3, 2, 1, 0)):
            self.set_bit(bit_pos, (mode4 >> shift) & 1)

    def config_cnt8(
        self,
        idx: int,
        data: int,
        clk_src: str = "EXT",
        ext_clk: Optional[str] = None,
        dly_in: str = "GND",
        mode: str = "cnt_rise",
        init: str = "bypass",
        invert_out: bool = False,
        sync: bool = False,
        desc: str = "",
    ) -> str:
        """Configure MF1..MF7 as Single 8-bit CNT/DLY (CNT2 at 0x7E & CNT4 at 0x7F are I2C-readable)."""
        if idx not in MF8_SPECS:
            raise ValueError("8-bit counter index must be 1..7")
        if not (0 <= data <= 255):
            raise ValueError("8-bit counter data must be 0..255")
        spec = MF8_SPECS[idx]
        self._claim(f"MF{idx}", spec.cnt_name)
        # Single CNT/DLY: lut_dff_sel=0, mode4=0001 -> Matrix A = DLY_IN, Matrix B = EXT_CLK
        self._set_mf8_mode(idx, 0, 0b0001)
        self.connect(f"MF{idx}_A", dly_in)
        self.connect(f"MF{idx}_B", ext_clk or "GND")
        self.mem[spec.clk_nibble_byte] = (CNT_CLK_SOURCES[clk_src] & 0xF) | ((CNT8_MODES[mode] & 0xF) << 4)
        self.mem[spec.data_byte] = data & 0xFF
        init_map = {"bypass": 0b00, "0": 0b01, "1": 0b10}
        init_val = init_map[init]
        self.set_bit(spec.init_bits[0], (init_val >> 1) & 1)
        self.set_bit(spec.init_bits[1], init_val & 1)
        self.set_bit(spec.pol_bit, 1 if invert_out else 0)
        self.set_bit(spec.sync_bit, 1 if sync else 0)
        self.used_resources[spec.cnt_name] = desc or f"8b {mode}(data={data}, clk={clk_src})"
        return f"{spec.cnt_name}_OUT"

    def config_cnt8_to_lut3(
        self,
        idx: int,
        data: int,
        clk_src: str,
        dly_in: str,
        lut_in0: str,
        lut_in1: str,
        fn: Callable[[int, int, int], int],
        mode: str = "cnt_high",
        init: str = "bypass",
        invert_out: bool = False,
        sync: bool = False,
        cnt_desc: str = "",
        lut_desc: str = "",
    ) -> Tuple[str, str]:
        """Configure MF1..MF7 as simultaneous CNT/DLY -> 3-bit LUT (mode 00010).

        Matrix A = DLY_IN, Matrix B = LUT In1, Matrix C = LUT In0, CNT_OUT -> LUT In2.
        Requires internal clock source or CNT_END (EXT_CLK is unavailable in 00010 mode).
        """
        if clk_src == "EXT":
            raise ValueError("CNT/DLY -> LUT mode (00010) cannot use EXT_CLK; use OSC* or CNT_END")
        spec = MF8_SPECS[idx]
        self._claim(f"MF{idx}", f"{spec.cnt_name}+{spec.lut_name}")
        self._set_mf8_mode(idx, 0, 0b0010)
        self.connect(f"MF{idx}_A", dly_in)
        self.connect(f"MF{idx}_B", lut_in1)
        self.connect(f"MF{idx}_C", lut_in0)
        tt = lut_truth_table(3, fn)
        self.mem[spec.lut_byte] = tt & 0xFF
        self.mem[spec.clk_nibble_byte] = (CNT_CLK_SOURCES[clk_src] & 0xF) | ((CNT8_MODES[mode] & 0xF) << 4)
        self.mem[spec.data_byte] = data & 0xFF
        init_map = {"bypass": 0b00, "0": 0b01, "1": 0b10}
        init_val = init_map[init]
        self.set_bit(spec.init_bits[0], (init_val >> 1) & 1)
        self.set_bit(spec.init_bits[1], init_val & 1)
        self.set_bit(spec.pol_bit, 1 if invert_out else 0)
        self.set_bit(spec.sync_bit, 1 if sync else 0)
        self.used_resources[spec.cnt_name] = cnt_desc or f"8b {mode}(data={data}, clk={clk_src})"
        self.used_resources[spec.lut_name] = lut_desc or f"3-LUT(tt=0x{tt:02X}, {lut_in0}, {lut_in1}, {spec.cnt_name}_OUT)"
        return f"{spec.cnt_name}_OUT", spec.lut_name

    def config_mf8_lut3(self, idx: int, in0: str, in1: str, in2: str, fn: Callable[[int, int, int], int], desc: str = "") -> str:
        """Configure MF1..MF7 as Single 3-bit LUT (LUT3_7..LUT3_13)."""
        spec = MF8_SPECS[idx]
        self._claim(f"MF{idx}", spec.lut_name)
        self._set_mf8_mode(idx, 0, 0b0000)
        tt = lut_truth_table(3, fn)
        self.mem[spec.lut_byte] = tt & 0xFF
        self.connect(f"MF{idx}_C", in0)
        self.connect(f"MF{idx}_B", in1)
        self.connect(f"MF{idx}_A", in2)
        self.used_resources[spec.lut_name] = desc or f"3-LUT(tt=0x{tt:02X}, {in0}, {in1}, {in2})"
        return spec.lut_name

    def config_mf8_dff(
        self,
        idx: int,
        clk: str,
        d: str,
        nrst_or_nset: str = "VDD",
        is_nset: bool = False,
        init: int = 0,
        invert_q: bool = False,
        latch: bool = False,
        desc: str = "",
    ) -> str:
        """Configure MF1..MF7 as Single DFF (DFF10..DFF16)."""
        spec = MF8_SPECS[idx]
        self._set_mf8_mode(idx, 1, 0b0000)
        val = (
            ((1 if latch else 0) << 7)
            | ((1 if invert_q else 0) << 6)
            | ((1 if is_nset else 0) << 5)
            | ((init & 1) << 4)
        )
        self.mem[spec.lut_byte] = val
        self.connect(f"MF{idx}_C", clk)
        self.connect(f"MF{idx}_B", nrst_or_nset)
        self.connect(f"MF{idx}_A", d)
        self.used_resources[spec.dff_name] = desc or f"DFF(clk={clk}, d={d})"
        return spec.dff_name

    # ---- Programmable Pattern Generator (COMBO2_3) ----
    def config_pgen(
        self,
        pattern: int,
        size: int,
        clk: str,
        nrst: str = "VDD",
        desc: str = "",
    ) -> str:
        """Configure COMBO2_3 as 2..16-bit Programmable Pattern Generator (Datasheet Fig. 18-19)."""
        if not (2 <= size <= 16):
            raise ValueError(f"PGen size must be 2..16, got {size}")
        self._claim("COMBO2_3", "PGEN")
        self.set_bit(1235, 1)  # Select PGen over 2-bit LUT3
        self.set_bits(1164, 4, (size - 1) & 0xF)
        self.mem[0x92] = pattern & 0xFF
        self.mem[0x93] = (pattern >> 8) & 0xFF
        self.connect("PGEN_CLK", clk)
        self.connect("PGEN_NRST", nrst)
        self.used_resources["PGEN"] = desc or f"PGen(size={size}, pat=0x{pattern:04X})"
        return "PGEN"

    # ---- 3-bit Ripple Counter (COMBO3_6) ----
    def config_ripp_cnt(
        self,
        sv: int,
        ev: int,
        clk: str,
        nset: str = "VDD",
        up: str = "VDD",
        ranged: bool = False,
        desc: str = "",
    ) -> Tuple[str, str, str]:
        """Configure COMBO3_6 as 3-bit Ripple Counter (Datasheet Section 7.4, Fig. 28-29)."""
        if not (0 <= sv <= 7 and 0 <= ev <= 7):
            raise ValueError(f"Ripple Counter SV/EV must be 0..7, got sv={sv}, ev={ev}")
        self._claim("COMBO3_6", "RIPP_CNT")
        self.set_bit(1257, 1)  # Select Pipe Delay / Ripple Counter over 3-bit LUT6
        self.set_bit(1258, 1)  # Select Ripple Counter over Pipe Delay
        self.mem[0x9C] = (sv & 7) | ((ev & 7) << 3) | ((1 if ranged else 0) << 6)
        self.connect("RIPP_UP", up)
        self.connect("RIPP_STB", nset)
        self.connect("RIPP_CLK", clk)
        self.used_resources["RIPP_CNT"] = desc or f"RippCnt(sv={sv}, ev={ev}, {'ranged' if ranged else 'full'})"
        return "RIPP_OUT0", "RIPP_OUT1", "RIPP_OUT2"

    # ---- Programmable Delay / Edge Detector (Standalone Macrocell) ----
    def config_prog_dly(
        self,
        src: str,
        mode: str = "both_delay",
        delay_ns: int = 125,
        desc: str = "",
    ) -> str:
        """Configure standalone Programmable Delay / Edge Detector (Datasheet Section 10)."""
        mode_map = {"rise": 0b00, "fall": 0b01, "both": 0b10, "both_delay": 0b11}
        dly_map = {125: 0b00, 250: 0b01, 375: 0b10, 500: 0b11}
        if mode not in mode_map:
            raise ValueError(f"Unknown prog_dly mode {mode}")
        if delay_ns not in dly_map:
            raise ValueError(f"delay_ns must be one of {list(dly_map)}")
        self._claim("PROG_DLY", "PROG_DLY")
        self.set_bits(1259, 2, mode_map[mode])
        self.set_bits(1261, 2, dly_map[delay_ns])
        self.connect("PROG_DLY_IN", src)
        self.used_resources["PROG_DLY"] = desc or f"ProgDly({mode}, {delay_ns}ns, in={src})"
        return "PROG_DLY_OUT"

    # ---- Deglitch Filter / Edge Detector (Standalone Macrocell) ----
    def config_filter(self, src: str, invert: bool = False, desc: str = "") -> str:
        """Configure standalone Deglitch Filter (~52 ns spike rejection @ 3.3 V, Datasheet Section 11)."""
        self._claim("FILTER", "FILTER")
        self.set_bit(1243, 0)  # 0: Deglitch Filter, 1: Edge Detector
        self.set_bit(1244, 1 if invert else 0)
        self.connect("FILTER_IN", src)
        self.used_resources["FILTER"] = desc or f"DeglitchFilter(in={src})"
        return "FILTER_OUT"

    # ---- Compilation & Reporting ----
    def to_bytes(self) -> bytes:
        return bytes(self.mem)

    def to_hex(self) -> str:
        return to_intel_hex(self.to_bytes())

    def resource_report(self) -> str:
        lut_cnt = sum(1 for k in self.used_resources if k.startswith("LUT"))
        dff_cnt = sum(1 for k in self.used_resources if k.startswith("DFF"))
        cnt_cnt = sum(1 for k in self.used_resources if k.startswith("CNT"))
        osc_cnt = sum(1 for k in self.used_resources if k.startswith("OSC"))
        io_cnt = sum(1 for k in self.used_resources if k.startswith("IO"))
        lines = [
            f"Design: {self.name} (SLG46826V)",
            f"  LUTs used:     {lut_cnt:2d} / 19",
            f"  DFFs used:     {dff_cnt:2d} / 17",
            f"  CNT/DLYs used: {cnt_cnt:2d} / 8",
            f"  Oscillators:   {osc_cnt:2d} / 3",
            f"  GPIOs used:    {io_cnt:2d} / 15",
            f"  Matrix routes: {len(self.routes):2d} / 96",
            "  Blocks:",
        ]
        for k, v in sorted(self.used_resources.items()):
            lines.append(f"    - {k:<10s}: {v}")
        return "\n".join(lines)


class SLG46826Simulator:
    """Cycle-accurate digital simulator directly executing a compiled 256-byte SLG46826V bitstream!

    Decodes the actual 256-byte NVM/RAM configuration (Connection Matrix, LUTs, DFFs,
    CNT0..7, Oscillators, Virtual Inputs) so testbenches validate the exact compiled bits.
    """

    def __init__(self, image: bytes):
        if len(image) != 256:
            raise ValueError("SLG46826 image must be 256 bytes")
        self.mem = bytearray(image)
        self.sig: List[int] = [0] * 64
        self.sig[0] = 0   # GND
        self.sig[63] = 1  # VDD
        self.sig[62] = 1  # POR active high after startup

        # Internal state
        self.dff_q: Dict[int, int] = {}
        self.dff_prev_clk: Dict[int, int] = {}
        self.cnt_val: Dict[int, int] = {}
        self.cnt_out: Dict[int, int] = {}
        self.cnt_prev_clk: Dict[int, int] = {}
        self.cnt_prev_rst: Dict[int, int] = {}
        self.osc2_rise_count = 0
        self.tick_count = 0

        # Decode matrix routes (96 6-bit fields)
        self.matrix_route: List[int] = [self._get_bits(k * 6, 6) for k in range(96)]

        # Initialize virtual inputs from 0x7A
        self.set_virtual_inputs(self.mem[0x7A])

        # Pre-decode active combinational & sequential blocks into flat tuples for fast simulation
        mr = self.matrix_route
        self._lut2_list: List[Tuple[int, int, int, int]] = []
        self._lut3_list: List[Tuple[int, int, int, int, int]] = []
        self._lut4_item: Optional[Tuple[int, int, int, int, int, int]] = None
        self._cnt_to_lut3_list: List[Tuple[int, int, int, int, int, int]] = []
        self._dff2_list: List[Tuple[int, int, int, int, int]] = []
        self._dff3_list: List[Tuple[int, int, int, int, int, int, int]] = []
        self._active_cnt8: List[Tuple[int, int, int, int, int, int, int, int]] = []

        # Combo 2-bit LUT / DFF0..2 / PGen
        self._pgen_cfg: Optional[Tuple[int, int, int, int]] = None  # (pattern, size_m1, r_clk, r_nrst)
        self.pgen_idx = 0
        self.pgen_prev_clk = 0
        for idx, spec in COMBO_LUT2_SPECS.items():
            if self._get_bit(spec["sel_bit"]):
                if idx <= 2:
                    val = self._get_bits(spec["val_bits"][1], 4)
                    init = (val >> 1) & 1
                    inv = (val >> 2) & 1
                    self.dff_q[idx] = init
                    self.dff_prev_clk[idx] = 0
                    self._dff2_list.append((idx, spec["mi"], mr[spec["in0"]], mr[spec["in1"]], inv))
                elif idx == 3:
                    size_m1 = self._get_bits(1164, 4)
                    pat = self.mem[0x92] | (self.mem[0x93] << 8)
                    self._pgen_cfg = (pat, size_m1, mr[2], mr[3])
                    self.pgen_idx = 0
                    self.pgen_prev_clk = 0
            else:
                tt = self._get_bits(spec["val_bits"][1], 4)
                if tt != 0 or mr[spec["in0"]] or mr[spec["in1"]]:
                    self._lut2_list.append((spec["mi"], tt, mr[spec["in0"]], mr[spec["in1"]]))

        # Combo 3-bit LUT0..5 / DFF3..8
        for idx, spec in COMBO_LUT3_SPECS.items():
            if self._get_bit(spec["sel_bit"]):
                b = self.mem[spec["byte"]]
                init = (b >> 4) & 1
                is_nset = (b >> 5) & 1
                inv = (b >> 6) & 1
                dff_id = 3 + idx
                self.dff_q[dff_id] = init
                self.dff_prev_clk[dff_id] = 0
                self._dff3_list.append((dff_id, spec["mi"], mr[spec["in0"]], mr[spec["in1"]], mr[spec["in2"]], is_nset, inv))
            else:
                tt = self.mem[spec["byte"]]
                if tt != 0 or mr[spec["in0"]] or mr[spec["in1"]] or mr[spec["in2"]]:
                    self._lut3_list.append((spec["mi"], tt, mr[spec["in0"]], mr[spec["in1"]], mr[spec["in2"]]))

        # Combo 3-bit LUT6 / Pipe Delay / Ripple Counter
        self._ripp_cfg: Optional[Tuple[int, int, int, int, int, int]] = None  # (sv, ev, ranged, r_up, r_nset, r_clk)
        self.ripp_val = 0
        self.ripp_prev_clk = 0
        if not self._get_bit(1257):
            tt = self.mem[0x9C]
            if tt != 0 or mr[26] or mr[27] or mr[28]:
                self._lut3_list.append((24, tt, mr[26], mr[27], mr[28]))
        elif self._get_bit(1258):
            b = self.mem[0x9C]
            sv = b & 7
            ev = (b >> 3) & 7
            ranged = (b >> 6) & 1
            self._ripp_cfg = (sv, ev, ranged, mr[26], mr[27], mr[28])
            self.ripp_val = sv
            self.ripp_prev_clk = 0

        # Standalone Programmable Delay / Edge Detector (MI 28, MO 56)
        self._prog_dly_cfg: Optional[Tuple[int, int]] = None  # (mode, r_in)
        self.prog_dly_out = 0
        if mr[56] != 0:
            self._prog_dly_cfg = (self._get_bits(1259, 2), mr[56])
            self.prog_dly_out = 0

        # Standalone Deglitch Filter (MI 27, MO 55)
        self._filter_cfg: Optional[Tuple[int, int]] = None  # (invert, r_in)
        if mr[55] != 0 and not self._get_bit(1243):
            self._filter_cfg = (self._get_bit(1244), mr[55])

        # MF0 (16-bit CNT0 / 4-bit LUT0)
        if (self.mem[0xA0] & 0x7F) == 0x00:
            tt = self.mem[0xA1] | (self.mem[0xA2] << 8)
            if tt != 0:
                self._lut4_item = (39, tt, mr[30], mr[31], mr[32], mr[33])

        self.cnt0_data = self.mem[0xA5] | (self.mem[0xA6] << 8)
        self.cnt0_up_mode = (self.mem[0xA0] & 0x7F) == 0x01
        self.cnt0_set_to_data = bool(self.mem[0xA0] & 0x80)
        self.cnt0_clk_sel = (self.mem[0xA3] >> 4) & 0xF
        self.cnt0_edge = (self.mem[0xA3] >> 2) & 0x3
        self.cnt0_mode = self.mem[0xA3] & 0x3
        self.cnt0_pol = self.mem[0xA4] & 1
        self.cnt0_active = self.cnt0_up_mode and self.cnt0_mode == 0b11
        self.cnt0_routes = (mr[30], mr[31], mr[32], mr[33])
        self.cnt_val[0] = self.cnt0_data if self.cnt0_set_to_data else 0
        self.cnt_out[0] = 0
        self.cnt_prev_clk[0] = 0
        self.cnt_prev_rst[0] = 0

        # MF1..MF7 (8-bit CNT1..7 / LUT3_7..13 / DFF10..16)
        self.cnt8_cfg: Dict[int, Tuple[int, int, int, int, int]] = {}
        for idx, spec in MF8_SPECS.items():
            mode4 = 0
            for b in spec.mode_bits:
                mode4 = (mode4 << 1) | self._get_bit(b)
            clk_sel = self.mem[spec.clk_nibble_byte] & 0xF
            func = (self.mem[spec.clk_nibble_byte] >> 4) & 0xF
            data = self.mem[spec.data_byte]
            pol = self._get_bit(spec.pol_bit)
            self.cnt8_cfg[idx] = (mode4, clk_sel, func, data, pol)
            # Verified on live SLG46826V-DIP silicon: 8-bit counters initialize/reset to 0 (OUT=1)
            self.cnt_val[idx] = 0
            self.cnt_out[idx] = 1
            self.cnt_prev_clk[idx] = 0
            self.cnt_prev_rst[idx] = 0
            if self._get_bit(spec.lut_dff_sel_bit):
                bval = self.mem[spec.lut_byte]
                init = (bval >> 4) & 1
                is_nset = (bval >> 5) & 1
                inv = (bval >> 6) & 1
                dff_id = 9 + idx
                self.dff_q[dff_id] = init
                self.dff_prev_clk[dff_id] = 0
                self._dff3_list.append((dff_id, spec.lut_out_mi, mr[spec.cmo_c], mr[spec.cmo_a], mr[spec.cmo_b], is_nset, inv))
            elif mode4 == 0b0000:
                tt = self.mem[spec.lut_byte]
                if tt != 0:
                    self._lut3_list.append((spec.lut_out_mi, tt, mr[spec.cmo_c], mr[spec.cmo_b], mr[spec.cmo_a]))
            elif mode4 == 0b0010:
                tt = self.mem[spec.lut_byte]
                self._cnt_to_lut3_list.append((spec.lut_out_mi, tt, mr[spec.cmo_c], mr[spec.cmo_b], idx, pol))
            if mode4 in (0b0001, 0b0010) and (func & 0xC) == 0xC:
                self._active_cnt8.append((idx, spec.cnt_out_mi, clk_sel, func & 0x3, data, pol, mr[spec.cmo_a], mr[spec.cmo_b]))

        # Pre-decode oscillator enable configs
        self._osc_cfg = {
            "OSC1": (bool(self.mem[0x80] & 1), bool(self.mem[0x80] & 2), mr[59], 30, 0b0010),
            "OSC2": (bool(self.mem[0x81] & 1), bool(self.mem[0x81] & 2), mr[57], 32, 0b0000),
            "OSC0": (bool(self.mem[0x82] & 1), bool(self.mem[0x82] & 2), mr[58], 31, 0b0110),
        }

        self._eval_combinational()

    def _get_bit(self, bit_index: int) -> int:
        return (self.mem[bit_index >> 3] >> (bit_index & 7)) & 1

    def _get_bits(self, lsb: int, width: int) -> int:
        v = 0
        for i in range(width):
            v |= self._get_bit(lsb + i) << i
        return v

    def set_virtual_inputs(self, byte_val: int) -> None:
        self.mem[0x7A] = byte_val & 0xFF
        # Datasheet Table 23: bit 0 ([976]) = VIRT7 (MI 48) .. bit 7 ([983]) = VIRT0 (MI 55)
        for bit in range(8):
            self.sig[48 + bit] = (byte_val >> bit) & 1

    def set_virtual_input(self, idx: int, val: int) -> None:
        """Set Virtual Input VIRT0..VIRT7 (where VIRT0=bit7 of 0x7A, VIRT7=bit0)."""
        bit = 7 - idx
        if val:
            self.mem[0x7A] |= 1 << bit
        else:
            self.mem[0x7A] &= ~(1 << bit)
        self.set_virtual_inputs(self.mem[0x7A])

    def get_signal(self, name: str) -> int:
        return self.sig[MATRIX_INPUTS[name]]

    def read_cnt0(self) -> int:
        return self.cnt_val[0] & 0xFFFF

    def read_cnt2(self) -> int:
        return self.cnt_val[2] & 0xFF

    def read_cnt4(self) -> int:
        return self.cnt_val[4] & 0xFF

    def _mo(self, out_idx: int) -> int:
        return self.sig[self.matrix_route[out_idx]]

    def _eval_combinational(self) -> None:
        """Propagate active combinational LUTs and registered outputs until fixed point."""
        sig = self.sig
        cnt_out = self.cnt_out
        dff_q = self.dff_q

        # Update registered outputs (counters + DFFs + PGen + Ripple Counter + ProgDly)
        sig[47] = cnt_out[0] ^ self.cnt0_pol
        for idx, mi, _, _, _, pol, _, _ in self._active_cnt8:
            sig[mi] = cnt_out[idx] ^ pol
        for dff_id, mi, _, _, inv in self._dff2_list:
            sig[mi] = dff_q[dff_id] ^ inv
        for dff_id, mi, _, _, _, _, inv in self._dff3_list:
            sig[mi] = dff_q[dff_id] ^ inv
        if self._pgen_cfg is not None:
            sig[17] = (self._pgen_cfg[0] >> self.pgen_idx) & 1
        if self._ripp_cfg is not None:
            rv = self.ripp_val
            sig[24] = rv & 1
            sig[25] = (rv >> 1) & 1
            sig[26] = (rv >> 2) & 1
        if self._prog_dly_cfg is not None:
            sig[28] = self.prog_dly_out

        lut2 = self._lut2_list
        lut3 = self._lut3_list
        c2l3 = self._cnt_to_lut3_list
        lut4 = self._lut4_item

        for _ in range(16):
            changed = False
            for mi, tt, r0, r1 in lut2:
                v = (tt >> ((sig[r1] << 1) | sig[r0])) & 1
                if sig[mi] != v:
                    sig[mi] = v
                    changed = True
            for mi, tt, r0, r1, r2 in lut3:
                v = (tt >> ((sig[r2] << 2) | (sig[r1] << 1) | sig[r0])) & 1
                if sig[mi] != v:
                    sig[mi] = v
                    changed = True
            for mi, tt, r0, r1, cidx, pol in c2l3:
                i2 = cnt_out[cidx] ^ pol
                v = (tt >> ((i2 << 2) | (sig[r1] << 1) | sig[r0])) & 1
                if sig[mi] != v:
                    sig[mi] = v
                    changed = True
            if lut4 is not None:
                mi, tt, r0, r1, r2, r3 = lut4
                v = (tt >> ((sig[r3] << 3) | (sig[r2] << 2) | (sig[r1] << 1) | sig[r0])) & 1
                if sig[mi] != v:
                    sig[mi] = v
                    changed = True
            if self._filter_cfg is not None:
                f_inv, r_fin = self._filter_cfg
                v = sig[r_fin] ^ f_inv
                if sig[27] != v:
                    sig[27] = v
                    changed = True
            if not changed:
                break

    def step_clock(self, osc_name: str = "OSC2", half_cycles: int = 2) -> None:
        """Advance an oscillator clock (`OSC0`, `OSC1`, or `OSC2`) by `half_cycles` edges."""
        always_on, mat_on, en_src, osc_mi, osc_clk_code = self._osc_cfg[osc_name.upper()]
        sig = self.sig
        dff_q = self.dff_q
        dff_prev = self.dff_prev_clk
        cnt_val = self.cnt_val
        cnt_out = self.cnt_out
        cnt_prev_clk = self.cnt_prev_clk
        cnt_prev_rst = self.cnt_prev_rst

        dff2_list = self._dff2_list
        dff3_list = self._dff3_list
        active_cnt8 = self._active_cnt8
        cnt0_active = self.cnt0_active
        cnt0_r_rst, cnt0_r_clk, cnt0_r_keep, cnt0_r_up = self.cnt0_routes
        cnt0_clk_sel = self.cnt0_clk_sel
        cnt0_edge = self.cnt0_edge
        cnt0_data = self.cnt0_data
        cnt0_set_to_data = self.cnt0_set_to_data
        eval_comb = self._eval_combinational

        for _ in range(half_cycles):
            # Datasheet Table 59: bit[1]=1 -> matrix force-on (en_src=1 forces on);
            # bit[1]=0 -> matrix power-down (en_src=1 forces OFF, en_src=0 runs if always_on/auto).
            if mat_on:
                osc_running = always_on or bool(sig[en_src])
            else:
                osc_running = (not sig[en_src]) if en_src != 0 else always_on
            if osc_running:
                osc_level = sig[osc_mi] ^ 1
                sig[osc_mi] = osc_level
                if osc_clk_code == 0b0000 and osc_level == 1:
                    self.osc2_rise_count += 1
            else:
                osc_level = 0
                sig[osc_mi] = 0
            osc2_div4_edge = (osc_clk_code == 0b0000) and (osc_level == 1) and ((self.osc2_rise_count & 3) == 0)
            self.tick_count += 1
            eval_comb()

            # Propagate synchronous + cascaded sequential updates (up to 8 cascade hops per edge)
            for hop in range(8):
                any_seq = False
                new_dff_q = dff_q.copy()
                for dff_id, _, r_clk, r_d, _ in dff2_list:
                    clk = sig[r_clk]
                    if dff_prev[dff_id] == 0 and clk == 1:
                        new_dff_q[dff_id] = sig[r_d]
                        any_seq = True
                    dff_prev[dff_id] = clk

                for dff_id, _, r_clk, r_d, r_ctrl, is_nset, _ in dff3_list:
                    clk = sig[r_clk]
                    if sig[r_ctrl] == 0:
                        nv = 1 if is_nset else 0
                        if new_dff_q[dff_id] != nv:
                            new_dff_q[dff_id] = nv
                            any_seq = True
                    elif dff_prev[dff_id] == 0 and clk == 1:
                        new_dff_q[dff_id] = sig[r_d]
                        any_seq = True
                    dff_prev[dff_id] = clk

                new_cnt_val = cnt_val.copy()
                new_cnt_out = cnt_out.copy()

                if cnt0_active:
                    rst_sig = sig[cnt0_r_rst]
                    prev_rst = cnt_prev_rst[0]
                    cnt_prev_rst[0] = rst_sig
                    if cnt0_edge == 3:
                        rst_trig = rst_sig == 1
                    elif cnt0_edge == 2:
                        rst_trig = prev_rst == 0 and rst_sig == 1
                    elif cnt0_edge == 1:
                        rst_trig = prev_rst == 1 and rst_sig == 0
                    else:
                        rst_trig = prev_rst != rst_sig

                    if cnt0_clk_sel == 0b1110:
                        c_sig = sig[cnt0_r_clk]
                        clk_edge = cnt_prev_clk[0] == 0 and c_sig == 1
                        cnt_prev_clk[0] = c_sig
                    else:
                        clk_edge = (hop == 0) and (cnt0_clk_sel == osc_clk_code) and (osc_level == 1)

                    if rst_trig:
                        nv = cnt0_data if cnt0_set_to_data else 0
                        if new_cnt_val[0] != nv or new_cnt_out[0] != 0:
                            new_cnt_val[0] = nv
                            new_cnt_out[0] = 0
                            any_seq = True
                    elif clk_edge and not sig[cnt0_r_keep]:
                        cur = cnt_val[0]
                        if sig[cnt0_r_up]:
                            # Datasheet Fig. 48: in UP=1 mode, CNT0 counts up to 65535,
                            # asserts COUNT_END on wrap, and reloads CNT0_Data (use data=0 for mod-65536!).
                            if cur >= 0xFFFF:
                                new_cnt_val[0] = cnt0_data
                                new_cnt_out[0] = 1
                            else:
                                new_cnt_val[0] = cur + 1
                                new_cnt_out[0] = 0
                        else:
                            if cur == 0:
                                new_cnt_val[0] = cnt0_data
                                new_cnt_out[0] = 1
                            else:
                                nv = cur - 1
                                new_cnt_val[0] = nv
                                new_cnt_out[0] = 1 if nv == 0 else 0
                        any_seq = True

                for idx, _, clk_sel, edge_m, data, _, r_rst, r_clk in active_cnt8:
                    rst_sig = sig[r_rst]
                    prev_rst = cnt_prev_rst[idx]
                    cnt_prev_rst[idx] = rst_sig
                    if edge_m == 3:
                        rst_trig = rst_sig == 1
                    elif edge_m == 2:
                        rst_trig = prev_rst == 0 and rst_sig == 1
                    elif edge_m == 1:
                        rst_trig = prev_rst == 1 and rst_sig == 0
                    else:
                        rst_trig = prev_rst != rst_sig

                    if clk_sel == 0b1110:
                        c_sig = sig[r_clk]
                        clk_edge = cnt_prev_clk[idx] == 0 and c_sig == 1
                        cnt_prev_clk[idx] = c_sig
                    elif clk_sel == 0b1101:
                        p_out = cnt_out[idx - 1]
                        clk_edge = cnt_prev_clk[idx] == 0 and p_out == 1
                        cnt_prev_clk[idx] = p_out
                    elif clk_sel == 0b0001:
                        clk_edge = (hop == 0) and osc2_div4_edge
                    else:
                        clk_edge = (hop == 0) and (clk_sel == osc_clk_code) and (osc_level == 1)

                    if rst_trig:
                        # Verified on live SLG46826V-DIP silicon: cnt_high resets Q=0, OUT=1
                        if new_cnt_val[idx] != 0 or new_cnt_out[idx] != 1:
                            new_cnt_val[idx] = 0
                            new_cnt_out[idx] = 1
                            any_seq = True
                    elif clk_edge:
                        cur = cnt_val[idx]
                        if cur == 0:
                            new_cnt_val[idx] = data
                            new_cnt_out[idx] = 0
                        else:
                            nv = cur - 1
                            new_cnt_val[idx] = nv
                            new_cnt_out[idx] = 1 if nv == 0 else 0
                        any_seq = True

                new_pgen_idx = self.pgen_idx
                if self._pgen_cfg is not None:
                    _, size_m1, r_pclk, r_pnrst = self._pgen_cfg
                    pclk = sig[r_pclk]
                    if sig[r_pnrst] == 0:
                        if new_pgen_idx != 0:
                            new_pgen_idx = 0
                            any_seq = True
                    elif self.pgen_prev_clk == 0 and pclk == 1:
                        new_pgen_idx = size_m1 if self.pgen_idx == 0 else self.pgen_idx - 1
                        any_seq = True
                    self.pgen_prev_clk = pclk

                new_ripp_val = self.ripp_val
                if self._ripp_cfg is not None:
                    sv, ev, ranged, r_up, r_nset, r_rclk = self._ripp_cfg
                    rclk = sig[r_rclk]
                    if sig[r_nset] == 0:
                        if new_ripp_val != sv:
                            new_ripp_val = sv
                            any_seq = True
                    elif self.ripp_prev_clk == 0 and rclk == 1:
                        cur = self.ripp_val
                        if sig[r_up]:
                            if cur == ev:
                                new_ripp_val = sv if ranged else 0
                            else:
                                new_ripp_val = (cur + 1) & 7
                        else:
                            if cur == ev:
                                new_ripp_val = sv if ranged else 7
                            elif not ranged and cur == 0:
                                new_ripp_val = ev
                            else:
                                new_ripp_val = (cur - 1) & 7
                        any_seq = True
                    self.ripp_prev_clk = rclk

                new_prog_dly_out = self.prog_dly_out
                if self._prog_dly_cfg is not None:
                    pd_mode, r_pd_in = self._prog_dly_cfg
                    if pd_mode == 0b11:  # Both Edge Delay (propagates 1 hop after input)
                        in_v = sig[r_pd_in]
                        if new_prog_dly_out != in_v:
                            new_prog_dly_out = in_v
                            any_seq = True

                dff_q.clear()
                dff_q.update(new_dff_q)
                cnt_val.clear()
                cnt_val.update(new_cnt_val)
                cnt_out.clear()
                cnt_out.update(new_cnt_out)
                self.pgen_idx = new_pgen_idx
                self.ripp_val = new_ripp_val
                self.prog_dly_out = new_prog_dly_out
                eval_comb()
                if not any_seq:
                    break
