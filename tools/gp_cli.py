#!/usr/bin/env python3
"""Command-line interface for the GreenPAK SLG46826V native ARM64 toolchain."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from tools.gp_devboard import (
    LinuxI2CAdapter,
    SLG46826Programmer,
    SLG4DVKBoard,
    SLG4DVKI2CAdapter,
    find_greenpak_hidraw,
)
from tools.slg46826 import SLG46826Design, from_intel_hex


def _load_module(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load Python module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _open_programmer(args: argparse.Namespace):
    if args.i2c_bus is not None:
        adapter = LinuxI2CAdapter(args.i2c_bus)
        prog = SLG46826Programmer(adapter, control_code=args.control_code)
        return None, adapter, prog
    board = SLG4DVKBoard()
    board.power_up_slg46826(vdd=args.vdd)
    adapter = SLG4DVKI2CAdapter(board)
    prog = SLG46826Programmer(adapter, control_code=args.control_code)
    return board, adapter, prog


def cmd_check(args: argparse.Namespace) -> int:
    print(f"Python:    {sys.version.split()[0]} ({sys.executable})")
    print(f"Workspace: {WORKSPACE_ROOT}")
    devs = find_greenpak_hidraw()
    if not devs:
        print("USB HID:   [NOT FOUND] No Silego/Renesas GreenPAK board (VID 0x0f0f) detected")
        return 1
    rc = 0
    for d in devs:
        mode = "Reset/Bootloader" if d.pid == 0x8006 else ("Active" if d.pid == 0x0006 else "Unknown")
        perm = "OK (rw)" if (d.readable and d.writable) else "PERMISSION DENIED (install 99-greenpak.rules)"
        if not (d.readable and d.writable):
            rc = 1
        print(f"USB HID:   {d.hidraw_path}  {d.vid:04x}:{d.pid:04x} ({mode})  '{d.name}'  [{perm}]")
    return rc


def cmd_probe(args: argparse.Namespace) -> int:
    board, adapter, prog = _open_programmer(args)
    try:
        if board is not None:
            st = board.get_status()
            print(f"SLG4DVKADV connected at {board.hidraw_path}")
            print(f"  Voltage A: {st['voltage_a']:.3f} V  Voltage B: {st['voltage_b']:.3f} V  Flags: 0x{st['flags']:02x}")
            print(f"  TP8 (SCL): {board.read_adc(8):.3f} V  TP9 (SDA): {board.read_adc(9):.3f} V  TP14 (VDD2): {board.read_adc(14):.3f} V")
            board.select_adc(9)
        codes = prog.scan_control_codes()
        print(f"I2C SLG46826 scan (control codes 0..15): {codes if codes else 'NONE'}")
        if codes:
            prog.control_code = codes[0]
            ca = prog.read_ram(0xCA, 2)
            cnts = prog.read_counters()
            f9 = prog.read_ram(0xF9, 1)[0]
            print(f"  Active control code: 0b{prog.control_code:04b} (0x{prog.control_code:X})")
            print(f"  Reg 0xCA (I2C addr): 0x{ca[0]:02X}   Reg 0xCB (Pattern ID): 0x{ca[1]:02X}   Reg 0xF9 (Silicon ID): 0x{f9:02X}")
            print(f"  Live Counters:       CNT0={cnts['CNT0']} (0x{cnts['CNT0']:04X}), CNT2={cnts['CNT2']}, CNT4={cnts['CNT4']}")
        return 0 if codes else 1
    finally:
        if board is not None:
            board.close()
        elif isinstance(adapter, LinuxI2CAdapter):
            adapter.close()


def cmd_build(args: argparse.Namespace) -> int:
    proj_dir = Path(args.project).resolve()
    design_py = proj_dir / "design.py"
    if not design_py.exists():
        print(f"ERROR: {design_py} not found", file=sys.stderr)
        return 1
    mod = _load_module(design_py)
    design: SLG46826Design = mod.build_design()
    build_dir = proj_dir / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    raw = design.to_bytes()
    hex_str = design.to_hex()
    (build_dir / "design.bin").write_bytes(raw)
    (build_dir / "design.hex").write_text(hex_str, encoding="utf-8")
    report = design.resource_report()
    (build_dir / "resources.txt").write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"\nBuilt: {build_dir / 'design.hex'} (256 bytes / 2048 bits)")
    return 0


def cmd_sim(args: argparse.Namespace) -> int:
    proj_dir = Path(args.project).resolve()
    test_py = proj_dir / "test_sim.py"
    if not test_py.exists():
        print(f"ERROR: {test_py} not found", file=sys.stderr)
        return 1
    mod = _load_module(test_py)
    rc = mod.run_test()
    return 0 if (rc is None or rc == 0 or rc is True) else 1


def cmd_load(args: argparse.Namespace) -> int:
    proj_dir = Path(args.project).resolve()
    hex_path = Path(args.hex) if args.hex else (proj_dir / "build" / "design.hex")
    if not hex_path.exists():
        print(f"ERROR: {hex_path} not found — run 'build' first.", file=sys.stderr)
        return 1
    image = from_intel_hex(hex_path.read_text(encoding="utf-8"))
    board, adapter, prog = _open_programmer(args)
    try:
        prog.load_ram_image(image)
        print(f"Loaded {hex_path.name} into SLG46826V volatile RAM (0 NVM wear).")
        if args.keep_powered:
            print("Leaving VDD enabled (Ctrl+C to power down).")
            try:
                while True:
                    import time
                    time.sleep(1)
            except KeyboardInterrupt:
                pass
        return 0
    finally:
        if board is not None:
            board.close()
        elif isinstance(adapter, LinuxI2CAdapter):
            adapter.close()


def cmd_flash(args: argparse.Namespace) -> int:
    proj_dir = Path(args.project).resolve()
    hex_path = Path(args.hex) if args.hex else (proj_dir / "build" / "design.hex")
    if not hex_path.exists():
        print(f"ERROR: {hex_path} not found — run 'build' first.", file=sys.stderr)
        return 1
    image = from_intel_hex(hex_path.read_text(encoding="utf-8"))
    board, adapter, prog = _open_programmer(args)
    try:
        prog.program_nvm(image, allow_protection_page=False)
        prog.soft_reset()
        print(f"Programmed and verified {hex_path.name} into SLG46826V MTP NVM (pages 0..13) + soft-reset.")
        return 0
    finally:
        if board is not None:
            board.close()
        elif isinstance(adapter, LinuxI2CAdapter):
            adapter.close()


def cmd_reset(args: argparse.Namespace) -> int:
    board, adapter, prog = _open_programmer(args)
    try:
        prog.soft_reset()
        print("Issued SLG46826V I2C soft-reset (0xC8 <- 0x02).")
        if board is not None and args.power_off:
            board.reset_board()
            print("Powered down SLG4DVKADV rails.")
        return 0
    finally:
        if board is not None:
            board.close()
        elif isinstance(adapter, LinuxI2CAdapter):
            adapter.close()


def main() -> int:
    p = argparse.ArgumentParser(prog="gp_cli", description="Native ARM64 GreenPAK SLG46826V toolchain CLI")
    p.add_argument("--project", default=str(WORKSPACE_ROOT / "designs" / "starter"), help="Target design directory")
    p.add_argument("--control-code", type=lambda x: int(x, 0), default=0x1, help="SLG46826 I2C 4-bit control code (default 0x1)")
    p.add_argument("--vdd", type=float, default=3.3, help="SLG4DVKADV VDD voltage (default 3.3 V)")
    p.add_argument("--i2c-bus", type=int, default=None, help="Use native /dev/i2c-N instead of SLG4DVKADV HID")

    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="Check Python environment and SLG4DVKINTRO USB HID permissions")
    sub.add_parser("probe", help="Power up SLG46826V, scan I2C, dump ID & live counters")
    sub.add_parser("build", help="Compile design.py -> build/design.hex & build/design.bin")
    sub.add_parser("sim", help="Run self-checking cycle-accurate simulation (test_sim.py)")

    p_load = sub.add_parser("load", help="Load bitstream into volatile RAM (Block 0b000, zero NVM wear)")
    p_load.add_argument("--hex", default=None, help="Optional explicit .hex path")
    p_load.add_argument("--keep-powered", action="store_true", help="Keep VDD on until Ctrl+C")

    p_flash = sub.add_parser("flash", help="Erase & program MTP NVM (pages 0..13) and verify")
    p_flash.add_argument("--hex", default=None, help="Optional explicit .hex path")

    p_rst = sub.add_parser("reset", help="Soft-reset SLG46826V from NVM")
    p_rst.add_argument("--power-off", action="store_true", help="Also reset SLG4DVKADV power rails")

    args = p.parse_args()
    handlers = {
        "check": cmd_check,
        "probe": cmd_probe,
        "build": cmd_build,
        "sim": cmd_sim,
        "load": cmd_load,
        "flash": cmd_flash,
        "reset": cmd_reset,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
