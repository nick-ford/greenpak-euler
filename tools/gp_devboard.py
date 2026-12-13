"""Pure-Python Linux driver for Renesas SLG4DVKINTRO / SLG4DVKADV (0f0f:8006 / 0f0f:0006)
and SLG46826V I2C In-System Programming (RAM, NVM, EEPROM, live counters & virtual I/O).

Zero native extensions required: uses Linux /dev/hidraw* directly (and optionally /dev/i2c-*).
USB HID framing matches the Silego GreenPAK Universal Development Board protocol.
"""

from __future__ import annotations

import ctypes
import fcntl
import glob
import os
import select
import struct
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


SILEGO_VID = 0x0F0F
SILEGO_PID_RESET = 0x8006
SILEGO_PID_ACTIVE = 0x0006

# Test Point driver configurations (SLG4DVKADV protocol)
TP_FLOAT = 0x0200
TP_VDD = 0x0C01       # Strong push-pull 1
TP_GND = 0x0C00       # Strong push-pull 0
TP_PULLUP = 0x0E01    # Weak push-pull 1 (ideal for open-drain I2C release)
TP_PULLDOWN = 0x0E00  # Weak push-pull 0
TP_SIGGEN = 0x0C03    # Strong signal generator

# Packet opcodes (SLG4DVKADV HID protocol)
PKT_CONFIG_IO = 0x04
PKT_RESET = 0x05
PKT_CONFIG_SIGGEN = 0x08
PKT_ENABLE_SIGGEN = 0x09
PKT_GET_STATUS = 0x0A
PKT_SET_STATUS_LED = 0x21
PKT_CONFIG_ADC_MUX = 0x33
PKT_READ_ADC = 0x47

SIGGEN_PAUSE = 0x00
SIGGEN_START = 0x01
SIGGEN_STOP = 0x02
SIGGEN_NOP = 0x03
SIGGEN_RESET = 0x07

VOLTAGE_FACTOR = 0.001362  # V / LSB for SLG4DVKADV DAC/ADC


@dataclass
class HidDeviceInfo:
    hidraw_path: str
    vid: int
    pid: int
    name: str
    uniq: str
    readable: bool
    writable: bool


def find_greenpak_hidraw() -> List[HidDeviceInfo]:
    """Scan /sys/class/hidraw/ for attached Silego/Renesas GreenPAK dev boards."""
    found: List[HidDeviceInfo] = []
    for sys_path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        uevent_path = os.path.join(sys_path, "device", "uevent")
        if not os.path.exists(uevent_path):
            continue
        kv: Dict[str, str] = {}
        try:
            with open(uevent_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        kv[k] = v
        except OSError:
            continue
        hid_id = kv.get("HID_ID", "")
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        vid = int(parts[1], 16)
        pid = int(parts[2], 16)
        if vid != SILEGO_VID:
            continue
        dev_path = f"/dev/{os.path.basename(sys_path)}"
        found.append(
            HidDeviceInfo(
                hidraw_path=dev_path,
                vid=vid,
                pid=pid,
                name=kv.get("HID_NAME", ""),
                uniq=kv.get("HID_UNIQ", ""),
                readable=os.access(dev_path, os.R_OK),
                writable=os.access(dev_path, os.W_OK),
            )
        )
    return found


class SLG4DVKBoard:
    """Pure-Python /dev/hidraw* interface to SLG4DVKINTRO / SLG4DVKADV."""

    EXPANSION_BITMAP = [
        (0, 0x00),  # 0 unused
        (1, 0x01),  # 1 VDD
        (2, 0x04),  # 2 TP2
        (2, 0x01),  # 3 TP3
        (2, 0x10),  # 4 TP4
        (2, 0x40),  # 5 TP5
        (0, 0x01),  # 6 TP6
        (0, 0x04),  # 7 TP7
        (0, 0x10),  # 8 TP8
        (0, 0x40),  # 9 TP9
        (0, 0x80),  # 10 TP10
        (0, 0x00),  # 11 GND
        (0, 0x20),  # 12 TP12
        (2, 0x08),  # 13 TP13
        (2, 0x02),  # 14 TP14
        (1, 0x80),  # 15 TP15
        (2, 0x20),  # 16 TP16
        (0, 0x02),  # 17 TP17
        (1, 0x20),  # 18 TP18
        (1, 0x08),  # 19 TP19
        (0, 0x08),  # 20 TP20
    ]

    def __init__(self, hidraw_path: Optional[str] = None, auto_switch_active: bool = True):
        self.fd: Optional[int] = None
        self.hidraw_path: Optional[str] = hidraw_path
        self.driver_configs: List[int] = [TP_FLOAT] * 21
        self.led_enabled: List[bool] = [False] * 21
        self.led_inverted: List[bool] = [False] * 21
        self.expansion_enabled: List[bool] = [False] * 21
        self._open(auto_switch_active=auto_switch_active)

    def _open(self, auto_switch_active: bool = True) -> None:
        devs = find_greenpak_hidraw()
        if not devs:
            raise RuntimeError(
                "No Silego/Renesas GreenPAK dev board (VID 0x0f0f) detected on /dev/hidraw*."
            )

        # If any board is in Reset Mode (0x8006) and auto_switch_active is enabled, switch it to Active Mode (0x0006)
        active = [d for d in devs if d.pid == SILEGO_PID_ACTIVE]
        if not active and auto_switch_active:
            reset_devs = [d for d in devs if d.pid == SILEGO_PID_RESET]
            if reset_devs:
                target = reset_devs[0]
                self._check_perms(target)
                fd = os.open(target.hidraw_path, os.O_RDWR)
                try:
                    pkt = bytearray(64)
                    pkt[60] = 0x09  # SwitchMode: Reset (0x8006) -> Active (0x0006)
                    os.write(fd, b"\x00" + bytes(pkt))
                finally:
                    os.close(fd)
                # Wait up to 6s for re-enumeration as 0f0f:0006
                deadline = time.monotonic() + 6.0
                while time.monotonic() < deadline:
                    time.sleep(0.25)
                    active = [d for d in find_greenpak_hidraw() if d.pid == SILEGO_PID_ACTIVE]
                    if active:
                        break
                if not active:
                    raise RuntimeError(
                        "Sent SwitchMode to 0f0f:8006, but board did not re-enumerate as 0f0f:0006 within 6s."
                    )

        target = active[0] if active else devs[0]
        if self.hidraw_path is None:
            self.hidraw_path = target.hidraw_path
        self._check_perms(target)
        self.fd = os.open(self.hidraw_path, os.O_RDWR)

    @staticmethod
    def _check_perms(dev: HidDeviceInfo) -> None:
        if not (dev.readable and dev.writable):
            raise PermissionError(
                f"Cannot open {dev.hidraw_path} (VID:PID {dev.vid:04x}:{dev.pid:04x}): permission denied.\n"
                "Install the one-time udev rule from README.md:\n"
                '  sudo tee /etc/udev/rules.d/99-greenpak.rules <<\'EOF\'\n'
                '  KERNEL=="hidraw*", ATTRS{idVendor}=="0f0f", ATTRS{idProduct}=="8006", MODE="0666", GROUP="plugdev"\n'
                '  KERNEL=="hidraw*", ATTRS{idVendor}=="0f0f", ATTRS{idProduct}=="0006", MODE="0666", GROUP="plugdev"\n'
                '  SUBSYSTEM=="usb", ATTR{idVendor}=="0f0f", ATTR{idProduct}=="8006", MODE="0666", GROUP="plugdev"\n'
                '  SUBSYSTEM=="usb", ATTR{idVendor}=="0f0f", ATTR{idProduct}=="0006", MODE="0666", GROUP="plugdev"\n'
                '  EOF\n'
                "  sudo udevadm control --reload-rules && sudo udevadm trigger"
            )

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self) -> "SLG4DVKBoard":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    # ---- Low-level HID framing ----
    def _send_frame(self, pkt_type: int, payload: bytes = b"", seq_a: int = 1, seq_b: int = 0) -> None:
        assert self.fd is not None
        if len(payload) > 60:
            raise ValueError("HID DataFrame payload max 60 bytes")
        buf = bytearray(64)
        buf[0] = seq_a & 0xFF
        buf[1] = pkt_type & 0xFF
        buf[2] = 0 if len(payload) == 0 else (3 + len(payload))
        buf[3] = seq_b & 0xFF
        buf[4 : 4 + len(payload)] = payload
        written = os.write(self.fd, b"\x00" + bytes(buf))
        if written < 0:
            raise OSError("hidraw write failed")

    def _recv_frame(self, timeout_s: float = 0.5) -> Tuple[int, int, int, bytes]:
        assert self.fd is not None
        r, _, _ = select.select([self.fd], [], [], timeout_s)
        if not r:
            raise TimeoutError("Timed out waiting for SLG4DVKADV HID response")
        raw = os.read(self.fd, 64)
        if len(raw) < 4:
            raise IOError(f"Short HID read ({len(raw)} bytes)")
        seq_a, pkt_type, size_byte, seq_b = raw[0], raw[1], raw[2], raw[3]
        plen = 0 if size_byte == 0 else max(0, size_byte - 3)
        return seq_a, pkt_type, seq_b, bytes(raw[4 : 4 + plen])

    def _roundtrip(self, pkt_type: int, payload: bytes = b"", expect_type: Optional[int] = None) -> bytes:
        self._send_frame(pkt_type, payload)
        seq_a, r_type, _, r_payload = self._recv_frame()
        want = pkt_type if expect_type is None else expect_type
        if seq_a != 1 or r_type != want:
            raise IOError(f"Unexpected HID ACK: seq={seq_a} type=0x{r_type:02x} (expected 0x{want:02x})")
        return r_payload

    # ---- Board controls ----
    def get_status(self) -> Dict[str, object]:
        self._send_frame(PKT_GET_STATUS)
        _, r_type, _, p = self._recv_frame()
        if r_type != PKT_GET_STATUS or len(p) < 7:
            raise IOError(f"Unexpected GET_STATUS reply: type=0x{r_type:02x}, len={len(p)}")
        # Based on openfpga gpdevboard/protocol.cpp
        flags = p[0]
        va_raw = (p[3] << 8) | p[4]
        vb_raw = (p[5] << 8) | p[6]
        return {
            "flags": flags,
            "internal_overcurrent": bool(flags & 0x01),
            "external_overcurrent": bool(flags & 0x02),
            "internal_undervoltage": bool(flags & 0x04),
            "voltage_a": va_raw * VOLTAGE_FACTOR,
            "voltage_b": vb_raw * VOLTAGE_FACTOR,
            "raw": p.hex(),
        }

    def set_status_led(self, on: bool) -> None:
        self._roundtrip(PKT_SET_STATUS_LED, bytes([1 if on else 0]))

    def reset_board(self) -> None:
        self._roundtrip(PKT_RESET)
        self.driver_configs = [TP_FLOAT] * 21
        self.led_enabled = [False] * 21
        self.led_inverted = [False] * 21
        self.expansion_enabled = [False] * 21

    def set_vdd(self, voltage: float) -> None:
        """Configure and enable VDD (TP1) DAC voltage (0.0 .. 5.5 V)."""
        if not (0.0 <= voltage <= 5.5):
            raise ValueError("VDD voltage must be 0.0 .. 5.5 V")
        raw_v = int(round(voltage / VOLTAGE_FACTOR))
        payload = bytes([2, 1, 1, 0, 0, (raw_v >> 8) & 0xFF, raw_v & 0xFF])
        self._roundtrip(PKT_CONFIG_SIGGEN, payload)
        cmd = bytes([SIGGEN_START] + [SIGGEN_NOP] * 18)
        self._send_frame(PKT_ENABLE_SIGGEN, cmd)

    def reset_siggens(self) -> None:
        self._send_frame(PKT_ENABLE_SIGGEN, bytes([SIGGEN_RESET] * 19))

    def apply_io_config(self) -> None:
        """Push current TP2..TP20 driver configs, LEDs, and expansion enables to SLG4DVKADV."""
        payload = bytearray()
        for i in range(2, 21):
            if i == 11:
                continue
            cfg = self.driver_configs[i]
            payload.append((cfg >> 8) & 0xFF)
            payload.append(cfg & 0xFF)
        payload.extend(b"\x00" * 7)

        exp = [0, 0, 0]
        for i in range(1, 21):
            if self.expansion_enabled[i]:
                bidx, mask = self.EXPANSION_BITMAP[i]
                exp[bidx] |= mask
        payload.extend(exp)

        tpbase = 3
        for i in range(3):
            ledcfg = 0
            for j in range(4):
                tpnum = tpbase + j
                mask = 1 << j
                if self.led_enabled[tpnum]:
                    ledcfg |= mask
                if self.led_inverted[tpnum]:
                    ledcfg |= mask << 4
            payload.append(ledcfg)
            tpbase += 4
            if i == 1:
                tpbase += 1

        leden = 0
        ledinv = 0
        for i in range(5):
            tpnum = 16 + i
            mask = 1 << i
            if self.led_enabled[tpnum]:
                leden |= mask
            if self.led_inverted[tpnum]:
                ledinv |= mask
        payload.append(leden)
        payload.append(ledinv)
        payload.extend(bytes([0x01, 0x00, 0x00]))
        self._send_frame(PKT_CONFIG_IO, bytes(payload))

    def select_adc(self, tp: int) -> None:
        if 2 <= tp <= 10:
            mux = tp - 1
        elif 12 <= tp <= 20:
            mux = tp - 2
        else:
            raise ValueError(f"Invalid ADC test point TP{tp} (expected 2..10 or 12..20)")
        self._send_frame(PKT_CONFIG_ADC_MUX, bytes([0x00, mux, 0x00]))

    def read_adc(self, tp: Optional[int] = None) -> float:
        if tp is not None:
            self.select_adc(tp)
        self._send_frame(PKT_READ_ADC, bytes([0x01]))
        _, r_type, _, p = self._recv_frame()
        if r_type != PKT_READ_ADC or len(p) < 2:
            raise IOError(f"Unexpected READ_ADC reply: type=0x{r_type:02x}, len={len(p)}")
        raw = (p[0] << 8) | p[1]
        return raw * VOLTAGE_FACTOR

    def power_up_slg46826(self, vdd: float = 3.3, enable_i2c_pullups: bool = True) -> None:
        """Safely power up an SLG46826V-DIP in the 20-pin socket (TP1=VDD, TP14=VDD2, TP8=SCL, TP9=SDA)."""
        self.reset_board()
        self.reset_siggens()
        # Power VDD1 first (datasheet requires VDD2 <= VDD1)
        self.set_vdd(vdd)
        time.sleep(0.05)
        # Power VDD2 (Pin 14) to VDD rail and release I2C lines (TP8=SCL, TP9=SDA) with weak pull-up
        self.driver_configs[14] = TP_VDD
        if enable_i2c_pullups:
            self.driver_configs[8] = TP_PULLUP
            self.driver_configs[9] = TP_PULLUP
        self.apply_io_config()
        time.sleep(0.05)


class I2CInterface:
    """Abstract 7-bit I2C master interface."""

    def write(self, addr7: int, data: bytes, ignore_last_nack: bool = False) -> bool:
        raise NotImplementedError

    def read(self, addr7: int, reg: int, length: int) -> bytes:
        raise NotImplementedError

    def probe(self, addr7: int) -> bool:
        raise NotImplementedError


class SLG4DVKI2CAdapter(I2CInterface):
    """Bit-banged I2C master over SLG4DVKADV TP8 (SCL) and TP9 (SDA)."""

    SCL_TP = 8
    SDA_TP = 9

    def __init__(self, board: SLG4DVKBoard, logic_threshold_v: float = 1.4):
        self.board = board
        self.threshold = logic_threshold_v
        self._scl = 1
        self._sda = 1
        self.board.select_adc(self.SDA_TP)
        self._scl = -1
        self._sda = -1
        self._drive(1, 1)

    def _drive(self, scl: int, sda: int) -> None:
        nscl = 1 if scl else 0
        nsda = 1 if sda else 0
        if nscl == self._scl and nsda == self._sda:
            return
        self._scl = nscl
        self._sda = nsda
        self.board.driver_configs[self.SCL_TP] = TP_PULLUP if self._scl else TP_GND
        self.board.driver_configs[self.SDA_TP] = TP_PULLUP if self._sda else TP_GND
        self.board.apply_io_config()

    def _read_sda(self) -> int:
        v = self.board.read_adc(None)
        return 1 if v >= self.threshold else 0

    def _start(self) -> None:
        self._drive(1, 1)
        self._drive(1, 0)
        self._drive(0, 0)

    def _stop(self) -> None:
        self._drive(0, 0)
        self._drive(1, 0)
        self._drive(1, 1)

    def _write_byte(self, byte_val: int) -> bool:
        for shift in range(7, -1, -1):
            bit = (byte_val >> shift) & 1
            self._drive(0, bit)
            self._drive(1, bit)
            self._drive(0, bit)
        # Release SDA and sample ACK on 9th clock
        self._drive(0, 1)
        self._drive(1, 1)
        ack = (self._read_sda() == 0)
        self._drive(0, 1)
        return ack

    def _read_byte(self, send_ack: bool) -> int:
        val = 0
        self._drive(0, 1)
        for _ in range(8):
            self._drive(1, 1)
            val = (val << 1) | self._read_sda()
            self._drive(0, 1)
        ack_bit = 0 if send_ack else 1
        self._drive(0, ack_bit)
        self._drive(1, ack_bit)
        self._drive(0, ack_bit)
        return val

    def probe(self, addr7: int) -> bool:
        self._start()
        ack = self._write_byte((addr7 << 1) | 0)
        self._stop()
        return ack

    def write(self, addr7: int, data: bytes, ignore_last_nack: bool = False) -> bool:
        self._start()
        if not self._write_byte((addr7 << 1) | 0):
            self._stop()
            return False
        for i, b in enumerate(data):
            ack = self._write_byte(b)
            if not ack and not (ignore_last_nack and i == len(data) - 1):
                self._stop()
                return False
        self._stop()
        return True

    def read(self, addr7: int, reg: int, length: int) -> bytes:
        self._start()
        if not self._write_byte((addr7 << 1) | 0):
            self._stop()
            raise IOError(f"I2C NACK on write address 0x{addr7:02X}")
        if not self._write_byte(reg & 0xFF):
            self._stop()
            raise IOError(f"I2C NACK on register address 0x{reg:02X}")
        # Repeated START
        self._start()
        if not self._write_byte((addr7 << 1) | 1):
            self._stop()
            raise IOError(f"I2C NACK on read address 0x{addr7:02X}")
        out = bytearray()
        for i in range(length):
            out.append(self._read_byte(send_ack=(i < length - 1)))
        self._stop()
        return bytes(out)


class _I2CMsg(ctypes.Structure):
    _fields_ = [
        ("addr", ctypes.c_uint16),
        ("flags", ctypes.c_uint16),
        ("len", ctypes.c_uint16),
        ("buf", ctypes.POINTER(ctypes.c_uint8)),
    ]


class _I2CRdwrIoctlData(ctypes.Structure):
    _fields_ = [
        ("msgs", ctypes.POINTER(_I2CMsg)),
        ("nmsgs", ctypes.c_uint32),
    ]


class LinuxI2CAdapter(I2CInterface):
    """Native Linux /dev/i2c-* adapter using kernel I2C_RDWR ioctl (zero third-party deps)."""

    I2C_M_RD = 0x0001
    I2C_RDWR = 0x0707

    def __init__(self, bus_num: int = 1):
        self.path = f"/dev/i2c-{bus_num}"
        self.fd = os.open(self.path, os.O_RDWR)

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def probe(self, addr7: int) -> bool:
        try:
            self.read(addr7, 0xCA, 1)
            return True
        except OSError:
            return False

    def write(self, addr7: int, data: bytes, ignore_last_nack: bool = False) -> bool:
        buf = (ctypes.c_uint8 * len(data))(*data)
        msg = _I2CMsg(addr=addr7, flags=0, len=len(data), buf=buf)
        ioctl_data = _I2CRdwrIoctlData(msgs=ctypes.pointer(msg), nmsgs=1)
        try:
            fcntl.ioctl(self.fd, self.I2C_RDWR, ioctl_data)
            return True
        except OSError:
            return ignore_last_nack

    def read(self, addr7: int, reg: int, length: int) -> bytes:
        wbuf = (ctypes.c_uint8 * 1)(reg & 0xFF)
        rbuf = (ctypes.c_uint8 * length)()
        msgs = (_I2CMsg * 2)(
            _I2CMsg(addr=addr7, flags=0, len=1, buf=wbuf),
            _I2CMsg(addr=addr7, flags=self.I2C_M_RD, len=length, buf=rbuf),
        )
        ioctl_data = _I2CRdwrIoctlData(msgs=msgs, nmsgs=2)
        fcntl.ioctl(self.fd, self.I2C_RDWR, ioctl_data)
        return bytes(rbuf)


class SLG46826Programmer:
    """High-level SLG46826V I2C RAM / NVM / EEPROM programmer and live monitor."""

    BLOCK_RAM = 0b000
    BLOCK_NVM = 0b010
    BLOCK_EEPROM = 0b011

    def __init__(self, i2c: I2CInterface, control_code: int = 0b0001):
        self.i2c = i2c
        self.control_code = control_code & 0x0F

    def _addr(self, block: int, code: Optional[int] = None) -> int:
        c = self.control_code if code is None else (code & 0x0F)
        return (c << 3) | (block & 0x07)

    def scan_control_codes(self) -> List[int]:
        """Return all SLG46826 control codes (0..15) that ACK on Block 0b000 (RAM)."""
        found: List[int] = []
        for code in range(16):
            if self.i2c.probe(self._addr(self.BLOCK_RAM, code)):
                found.append(code)
        return found

    def read_ram(self, reg: int, length: int) -> bytes:
        return self.i2c.read(self._addr(self.BLOCK_RAM), reg, length)

    def write_ram(self, reg: int, data: bytes) -> None:
        if not self.i2c.write(self._addr(self.BLOCK_RAM), bytes([reg & 0xFF]) + data):
            raise IOError(f"Failed RAM write at 0x{reg:02X}")

    def load_ram_image(self, image: bytes, skip_zero: bool = True) -> None:
        """Load a 256-byte configuration into volatile RAM (Block 0b000) — zero NVM wear!

        Skips read-only live status/counter registers (0x74..0x79, 0x7B..0x7F),
        I2C reset/mask/protection bytes (0xC8..0xC9, 0xE0..0xFF) so I2C stays active.
        When `skip_zero=True` (valid right after power-up from blank NVM), skips long runs
        of 0x00 bytes to dramatically speed up bit-banged I2C loads.
        """
        if len(image) != 256:
            raise ValueError("Image must be 256 bytes")
        safe_ranges = [
            (0x00, 0x74),  # Matrix outputs + IOs
            (0x7A, 0x7B),  # Virtual inputs initial state
            (0x80, 0xC8),  # Oscillators, ACMP, LUTs, DFFs, CNT0..7, Expander
            (0xCB, 0xCC),  # Pattern ID
        ]
        for start, end in safe_ranges:
            if not skip_zero:
                addr = start
                while addr < end:
                    chunk_end = min(end, addr + 16)
                    self.write_ram(addr, image[addr:chunk_end])
                    addr = chunk_end
                continue
            # Coalesce non-zero bytes separated by <= 2 zero bytes into compact sequential writes
            addr = start
            while addr < end:
                while addr < end and image[addr] == 0:
                    addr += 1
                if addr >= end:
                    break
                run_end = addr + 1
                while run_end < end and (run_end - addr) < 16:
                    if image[run_end] != 0:
                        run_end += 1
                    elif run_end + 1 < end and image[run_end + 1] != 0 and (run_end + 2 - addr) <= 16:
                        run_end += 2
                    elif run_end + 2 < end and image[run_end + 2] != 0 and (run_end + 3 - addr) <= 16:
                        run_end += 3
                    else:
                        break
                self.write_ram(addr, image[addr:run_end])
                addr = run_end

    def soft_reset(self) -> None:
        """Reload volatile RAM registers from NVM (register 0xC8 bit 1 = 1)."""
        self.write_ram(0xC8, bytes([0x02]))
        time.sleep(0.05)

    def write_virtual_inputs(self, byte_val: int) -> None:
        self.write_ram(0x7A, bytes([byte_val & 0xFF]))

    def read_matrix_inputs(self) -> bytes:
        """Read all 64 live matrix input signal states (bytes 0x74..0x7B)."""
        return self.read_ram(0x74, 8)

    def read_counters(self) -> Dict[str, int]:
        """Read live hardware counter values: CNT0 (16-bit), CNT2 (8-bit), CNT4 (8-bit) at 0x7C..0x7F."""
        raw = self.read_ram(0x7C, 4)
        return {
            "CNT0": raw[0] | (raw[1] << 8),
            "CNT2": raw[2],
            "CNT4": raw[3],
        }

    def read_nvm(self, start: int = 0, length: int = 256) -> bytes:
        out = bytearray()
        addr = start
        end = start + length
        while addr < end:
            n = min(16, end - addr)
            out.extend(self.i2c.read(self._addr(self.BLOCK_NVM), addr, n))
            addr += n
        return bytes(out)

    def erase_nvm_page(self, page: int, eeprom: bool = False) -> None:
        if not (0 <= page <= 15):
            raise ValueError("Page must be 0..15")
        if not eeprom and page == 15:
            raise ValueError("Refusing to erase read-only Service Page 15")
        ersr = 0x80 | (0x10 if eeprom else 0x00) | (page & 0x0F)
        # Note: Renesas SLG46824/6 errata XC causes a non-compliant NACK on the ERSR data byte.
        self.i2c.write(self._addr(self.BLOCK_RAM), bytes([0xE3, ersr]), ignore_last_nack=True)
        time.sleep(0.025)

    def program_nvm(self, image: bytes, allow_protection_page: bool = False) -> None:
        """Erase and program MTP NVM pages 0..13 (never touches Service Page 15; guards Page 14)."""
        if len(image) != 256:
            raise ValueError("Image must be 256 bytes")
        if not allow_protection_page and any(image[0xE0:0xE5]):
            raise ValueError("Refusing to write non-zero protection/lock bits on Page 14")
        max_page = 15 if allow_protection_page else 14
        for page in range(max_page):
            addr = page * 16
            page_data = image[addr : addr + 16]
            self.erase_nvm_page(page, eeprom=False)
            if not self.i2c.write(self._addr(self.BLOCK_NVM), bytes([addr]) + page_data):
                raise IOError(f"Failed NVM page {page} write")
            time.sleep(0.025)
            readback = self.i2c.read(self._addr(self.BLOCK_NVM), addr, 16)
            if readback != page_data:
                raise IOError(
                    f"NVM verify mismatch on page {page}: wrote {page_data.hex()}, read {readback.hex()}"
                )
