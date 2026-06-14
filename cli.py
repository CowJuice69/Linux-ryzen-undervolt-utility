#!/usr/bin/env python3
"""
ryzen-undervolt — CLI
Commands: set, apply, list, reset, show
"""

import argparse
import sys
from ruv import (
    is_root, driver_loaded,
    apply_offset, get_core_offset, reset_all_offsets,
    OFFSET_MIN, OFFSET_MAX,
)
from config import load, save, CONFIG_FILE

R = "\033[91m"
G = "\033[92m"
Y = "\033[93m"
B = "\033[94m"
W = "\033[1m"
E = "\033[0m"


def _check():
    if not is_root():
        print(f"{R}Error: run as root (sudo){E}")
        sys.exit(1)
    if not driver_loaded():
        print(f"{R}Error: ryzen_smu driver not loaded{E}")
        sys.exit(1)


def _print_results(results):
    for r in results:
        mark = f"{G}✓{E}" if r["ok"] else f"{R}✗{E}"
        actual = f"{r['actual']} mV" if r["actual"] is not None else "N/A"
        print(f"  {mark} Core {r['core']}: {r['requested']} mV → {actual}")
    ok = sum(r["ok"] for r in results)
    total = len(results)
    color = G if ok == total else Y if ok > 0 else R
    print(f"\n{color}[{ok}/{total} cores OK]{E}")


def cmd_set(args):
    _check()
    if not OFFSET_MIN <= args.offset <= -1:
        print(f"{R}Error: offset must be negative (e.g. -30){E}")
        sys.exit(1)
    if args.offset < -100:
        print(f"{Y}Warning: {args.offset} mV is aggressive, typical range is -10 to -50{E}")
        if not args.force:
            if input("Continue? [y/N]: ").strip().lower() not in ("y", "yes"):
                sys.exit(0)
    save(args.offset, args.cores)
    print(f"{B}Applying {args.offset} mV to {args.cores} cores...{E}")
    results = apply_offset(args.offset, args.cores)
    _print_results(results)
    print(f"{B}Saved to {CONFIG_FILE}{E}")


def cmd_apply(args):
    _check()
    offset, cores = load()
    print(f"{B}Applying saved config: {offset} mV to {cores} cores...{E}")
    results = apply_offset(offset, cores)
    _print_results(results)


def cmd_list(args):
    _check()
    offset, cores = load()
    print(f"{W}Core  Offset{E}")
    print("─" * 16)
    for c in range(cores):
        try:
            val = get_core_offset(c)
            color = G if val < 0 else Y if val > 0 else ""
            print(f"  #{c:<4} {color}{val} mV{E}")
        except Exception:
            print(f"  #{c:<4} {R}error{E}")


def cmd_reset(args):
    _check()
    reset_all_offsets()
    print(f"{G}All offsets reset to 0{E}")


def cmd_show(args):
    offset, cores = load()
    print(f"{W}Config:{E} {CONFIG_FILE}")
    print(f"  offset = {offset} mV")
    print(f"  cores  = {cores}")


def main():
    parser = argparse.ArgumentParser(
        prog="ryzen-undervolt",
        description="PBO curve offset — Zen 3 AM4"
    )
    sub = parser.add_subparsers(dest="cmd")

    p = sub.add_parser("set", help="Set and apply offset")
    p.add_argument("offset", type=int, help="Offset in mV (negative, e.g. -30)")
    p.add_argument("-c", "--cores", type=int, default=8, help="Core count (default 8)")
    p.add_argument("--force", action="store_true", help="Skip aggressive value warning")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("apply", help="Apply saved config")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("list", help="Read current offsets from SMU")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("reset", help="Reset all offsets to 0")
    p.set_defaults(func=cmd_reset)

    p = sub.add_parser("show", help="Show saved config")
    p.set_defaults(func=cmd_show)

    if len(sys.argv) == 1 or sys.argv[1] in ("-h", "--help"):
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
