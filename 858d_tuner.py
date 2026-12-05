#!/usr/bin/env python3
"""
Quick 858D (APM32F103CBT6) Firmware Parameter Tuner — V1.0 (Config Table @ 0x00002700)
Reads and edits the 13-entry uint16_t configuration table at file offset 0x2700,
and writes updated .bin and optional Intel .hex images.

Usage:
  Interactive mode:
    python3 858d_tuner.py 858d_apm32f103cbt6_v1.0.bin

  Command-line mode:
    python3 858d_tuner.py 858d_apm32f103cbt6_v1.0.bin --kp 11 --kd 42 --ext-fan-sec 20 -o custom.bin --hex
"""

import argparse
import os
import struct
import sys

CFG_OFFSET = 0x2700
FLASH_BASE = 0x08000000
EXPECTED_SIZE = 131072  # 128 KB

# (key, offset, default_raw, min_raw, max_raw, unit_desc, fmt_human)
PARAMS = [
    ("kp",               0x2700, 13,    1,   100,   "PID Proportional gain ((err_x10 * Kp) >> 7)",
     lambda v: f"{v}"),
    ("ki",               0x2702, 4,     0,   100,   "PID Integral gain ((integral * Ki) >> 11)",
     lambda v: f"{v}"),
    ("kd",               0x2704, 32,    0,   200,   "PID Derivative braking ((dT_x10 * Kd) >> 7)",
     lambda v: f"{v}"),
    ("full_pwr_err_x10", 0x2706, 300,   50,  1000,  "Full-power threshold below setpoint (0.1 C)",
     lambda v: f"{v / 10:.1f} C"),
    ("boot_fan_ticks",   0x2708, 300,   100, 6000,  "Power-on fan check duration (10 ms ticks)",
     lambda v: f"{v / 100:.2f} s"),
    ("ext_fan_ticks",    0x270A, 1500,  0,   12000, "Idle fan cooldown extension after <=100C (10 ms ticks)",
     lambda v: f"{v / 100:.2f} s"),
    ("disp_upd_ticks",   0x270C, 35,    5,   200,   "7-segment temperature refresh interval (10 ms ticks)",
     lambda v: f"{v * 10} ms"),
    ("blink_on_ticks",   0x270E, 70,    10,  500,   "Reserved blink ON ticks (unused in breathing mode)",
     lambda v: f"{v * 10} ms"),
    ("breath_per_ticks", 0x2710, 240,   40,  400,   "Idle breathing fade cycle period (10 ms ticks)",
     lambda v: f"{v / 100:.2f} s"),
    ("fan_oc_adc",       0x2712, 2500,  500, 4090,  "Fan short/overcurrent trip (ADC counts, ~2482/A @ 2 ohm)",
     lambda v: f"{v} (~{v / 2482:.2f} A)"),
    ("fan_open_adc",     0x2714, 5,     0,   200,   "Fan open-circuit trip (ADC counts, <= threshold)",
     lambda v: f"{v} (~{v * 1000 / 2482:.1f} mA)"),
    ("screensaver_ticks",0x2716, 60000, 500, 65535, "Idle time before 24-segment screensaver (10 ms ticks)",
     lambda v: f"{v / 100:.1f} s ({v / 6000:.2f} min)"),
    ("fan_restart_temp", 0x2718, 120,   101, 200,   "Idle fan restart hysteresis temp after stop (deg C)",
     lambda v: f"{v} C"),
]

PARAM_BY_KEY = {p[0]: p for p in PARAMS}


def read_config(data: bytes) -> dict:
    cfg = {}
    for key, off, *_ in PARAMS:
        cfg[key] = struct.unpack_from("<H", data, off)[0]
    return cfg


def write_config(data: bytearray, cfg: dict) -> None:
    for key, off, default, vmin, vmax, *_ in PARAMS:
        val = int(cfg[key])
        if not (vmin <= val <= vmax):
            raise ValueError(f"{key}={val} out of safe range [{vmin}..{vmax}]")
        struct.pack_into("<H", data, off, val)


def write_ihex(data: bytes, hex_path: str) -> None:
    lines = []
    base_hi = -1
    for off in range(0, len(data), 16):
        chunk = data[off : off + 16]
        if all(b == 0xFF for b in chunk):
            continue
        addr = FLASH_BASE + off
        hi = addr >> 16
        if hi != base_hi:
            base_hi = hi
            rec = [2, 0, 0, 4, (hi >> 8) & 0xFF, hi & 0xFF]
            ck = (-sum(rec)) & 0xFF
            lines.append(":" + "".join(f"{b:02X}" for b in rec) + f"{ck:02X}")
        lo = addr & 0xFFFF
        rec = [len(chunk), (lo >> 8) & 0xFF, lo & 0xFF, 0] + list(chunk)
        ck = (-sum(rec)) & 0xFF
        lines.append(":" + "".join(f"{b:02X}" for b in rec) + f"{ck:02X}")
    lines.append(":00000001FF")
    with open(hex_path, "w", encoding="ascii") as f:
        f.write("\n".join(lines) + "\n")


def print_table(cfg: dict) -> None:
    print("\nQuick 858D Firmware Parameters (Table @ 0x00002700):")
    print(f"{'#':>2}  {'Offset':<8} {'Name':<18} {'Raw':>6}  {'Human Value':<22}  Description")
    print("-" * 108)
    for idx, (key, off, default, vmin, vmax, desc, fmt) in enumerate(PARAMS, 1):
        val = cfg[key]
        mark = "*" if val != default else " "
        print(f"{idx:>2}{mark} 0x{off:04X}   {key:<18} {val:>6}  {fmt(val):<22}  {desc}")
    print("-" * 108)


def interactive_loop(data: bytearray, in_path: str) -> None:
    cfg = read_config(data)
    while True:
        print_table(cfg)
        print("Enter parameter # (1-13) to edit, 'r' to reset defaults, 's' to save & exit, 'q' to quit:")
        choice = input("> ").strip().lower()
        if choice == "q":
            print("Exited without saving.")
            return
        if choice == "r":
            for key, _, default, *_ in PARAMS:
                cfg[key] = default
            print("Reset all parameters to V1.0 defaults.")
            continue
        if choice == "s":
            base, _ = os.path.splitext(in_path)
            default_out = base + "_tuned.bin"
            out_bin = input(f"Output .bin path [{default_out}]: ").strip() or default_out
            write_config(data, cfg)
            with open(out_bin, "wb") as f:
                f.write(data)
            out_hex = os.path.splitext(out_bin)[0] + ".hex"
            write_ihex(data, out_hex)
            print(f"Saved: {out_bin}")
            print(f"Saved: {out_hex}")
            return
        if choice.isdigit() and 1 <= int(choice) <= len(PARAMS):
            key, off, default, vmin, vmax, desc, fmt = PARAMS[int(choice) - 1]
            print(f"\nEditing {key} (0x{off:04X}): {desc}")
            print(f"  Current: {cfg[key]} ({fmt(cfg[key])}) | Default: {default} | Safe range: [{vmin}..{vmax}]")
            raw_in = input("  New raw uint16 value (blank to cancel): ").strip()
            if not raw_in:
                continue
            try:
                val = int(raw_in, 0)
                if not (vmin <= val <= vmax):
                    print(f"  Error: value must be in [{vmin}..{vmax}].")
                    continue
                cfg[key] = val
                print(f"  Updated {key} = {val} ({fmt(val)})")
            except ValueError:
                print("  Error: please enter an integer (decimal or 0x hex).")
        else:
            print("Invalid selection.")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Inspect and tune Quick 858D (APM32F103CBT6) V1.0 firmware parameters.")
    p.add_argument("input", help="Path to repaired V1.0 firmware .bin file (131072 bytes)")
    p.add_argument("-o", "--output", help="Output .bin path (default: <input>_tuned.bin)")
    p.add_argument("--hex", action="store_true", help="Also generate matching Intel .hex file")
    p.add_argument("--show", action="store_true", help="Print current parameter table and exit")
    p.add_argument("--reset", action="store_true", help="Reset all parameters to V1.0 defaults before applying flags")

    # Direct raw parameter flags
    p.add_argument("--kp", type=int, help="PID Kp (default 13)")
    p.add_argument("--ki", type=int, help="PID Ki (default 4)")
    p.add_argument("--kd", type=int, help="PID Kd (default 32)")
    p.add_argument("--full-pwr-err", type=float, help="Full-power threshold in deg C (e.g. 30.0)")
    p.add_argument("--boot-fan-sec", type=float, help="Power-on fan check duration in seconds (default 3.0)")
    p.add_argument("--ext-fan-sec", type=float, help="Idle fan extension after <=100C in seconds (default 15.0)")
    p.add_argument("--disp-upd-ms", type=int, help="7-segment display update interval in ms (default 350)")
    p.add_argument("--breath-sec", type=float, help="Idle breathing cycle period in seconds (default 2.4)")
    p.add_argument("--fan-oc-amps", type=float, help="Fan short/overcurrent trip in Amps @ 2 ohm (default 1.01)")
    p.add_argument("--fan-open-adc", type=int, help="Fan open-circuit ADC threshold (default 5)")
    p.add_argument("--screensaver-min", type=float, help="Idle minutes before screensaver (default 10.0, max 10.9)")
    p.add_argument("--fan-restart-temp", type=int, help="Idle fan restart temp in deg C (default 120)")
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    with open(args.input, "rb") as f:
        data = bytearray(f.read())

    if len(data) != EXPECTED_SIZE:
        sys.exit(f"Error: expected {EXPECTED_SIZE}-byte firmware .bin, got {len(data)} bytes.")

    cfg = read_config(data)
    if args.show:
        print_table(cfg)
        return

    cli_changes = False
    if args.reset:
        for key, _, default, *_ in PARAMS:
            cfg[key] = default
        cli_changes = True

    flag_map = [
        (args.kp, "kp", lambda x: x),
        (args.ki, "ki", lambda x: x),
        (args.kd, "kd", lambda x: x),
        (args.full_pwr_err, "full_pwr_err_x10", lambda x: round(x * 10)),
        (args.boot_fan_sec, "boot_fan_ticks", lambda x: round(x * 100)),
        (args.ext_fan_sec, "ext_fan_ticks", lambda x: round(x * 100)),
        (args.disp_upd_ms, "disp_upd_ticks", lambda x: round(x / 10)),
        (args.breath_sec, "breath_per_ticks", lambda x: round(x * 100)),
        (args.fan_oc_amps, "fan_oc_adc", lambda x: round(x * 2482)),
        (args.fan_open_adc, "fan_open_adc", lambda x: x),
        (args.screensaver_min, "screensaver_ticks", lambda x: round(x * 6000)),
        (args.fan_restart_temp, "fan_restart_temp", lambda x: x),
    ]
    for val, key, conv in flag_map:
        if val is not None:
            cfg[key] = conv(val)
            cli_changes = True

    if not cli_changes:
        interactive_loop(data, args.input)
        return

    try:
        write_config(data, cfg)
    except ValueError as e:
        sys.exit(f"Validation error: {e}")

    base, _ = os.path.splitext(args.input)
    out_bin = args.output or (base + "_tuned.bin")
    with open(out_bin, "wb") as f:
        f.write(data)
    print_table(cfg)
    print(f"Wrote: {out_bin}")
    if args.hex:
        out_hex = os.path.splitext(out_bin)[0] + ".hex"
        write_ihex(data, out_hex)
        print(f"Wrote: {out_hex}")


if __name__ == "__main__":
    main()
