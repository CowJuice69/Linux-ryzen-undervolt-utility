#!/usr/bin/env python3
"""
ryzen-undervolt - CLI
Commands: set, apply, list, reset, show, check-update
"""

import argparse
import os
import sys

import update
from config import CONFIG_FILE, ConfigError, load, remove, save
from cpu import detect_cpu
from ruv import (
    MAX_CORES,
    OFFSET_MIN,
    apply_offset,
    discover_core_ids,
    driver_loaded,
    get_core_offset,
    is_root,
    reset_all_offsets,
)

VERSION = "1.3.0"
AGGRESSIVE_THRESHOLD = -25

_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
R = "\033[91m" if _COLOR else ""
G = "\033[92m" if _COLOR else ""
Y = "\033[93m" if _COLOR else ""
B = "\033[94m" if _COLOR else ""
W = "\033[1m" if _COLOR else ""
E = "\033[0m" if _COLOR else ""


def _fail(message):
    print(f"{R}Error: {message}{E}", file=sys.stderr)
    sys.exit(1)


def _warn(message):
    print(f"{Y}Warning: {message}{E}", file=sys.stderr)


def _check(force=False):
    """Validate privileges, driver and CPU support; returns detected CpuInfo."""
    if not is_root():
        _fail("run as root (sudo)")
    if not driver_loaded():
        _fail("ryzen_smu driver not loaded - install it first: https://github.com/amkillam/ryzen_smu")

    info = detect_cpu()
    if info.support != "supported":
        reason = "has not been tested with this tool" if info.support == "untested" else "is not supported by this tool"
        message = f"CPU {info.description} {reason}; Vermeer (Ryzen 5000 desktop) is the only confirmed family"
        if not force:
            _fail(message + ". Re-run with --force to override (at your own risk)")
        _warn(message + " - continuing because --force was given")
    return info


def _print_results(results):
    for r in results:
        mark = f"{G}✓{E}" if r["ok"] else f"{R}✗{E}"
        actual = f"{r['actual']} mV" if r["actual"] is not None else "N/A"
        line = f"  {mark} Core {r['core']}: {r['requested']} mV → {actual}"
        if r["error"]:
            line += f" ({r['error']})"
        elif not r["ok"] and r["actual"] is not None:
            line += " (readback differs from requested)"
        print(line)
    ok = sum(r["ok"] for r in results)
    total = len(results)
    color = G if ok == total else Y if ok > 0 else R
    print(f"\n{color}[{ok}/{total} cores OK]{E}")


def cmd_set(args):
    if not OFFSET_MIN <= args.offset <= -1:
        _fail(f"offset must be between {OFFSET_MIN} and -1 mV (e.g. -30)")

    info = _check(args.force)
    max_cores = min(info.cores, MAX_CORES)
    cores = args.cores if args.cores is not None else max_cores
    if not 1 <= cores <= max_cores:
        _fail(f"cores must be between 1 and {max_cores} (detected {info.cores} physical cores)")

    if args.offset < AGGRESSIVE_THRESHOLD:
        _warn(f"{args.offset} mV is aggressive, typical range is -10 to {AGGRESSIVE_THRESHOLD} mV")
        if not args.force:
            if not sys.stdin.isatty():
                _fail("refusing to continue without --force in non-interactive mode")
            try:
                answer = input("Continue? [y/N]: ").strip().lower()
            except EOFError:
                answer = ""
            if answer not in ("y", "yes"):
                sys.exit(0)

    print(f"{B}Applying {args.offset} mV to {cores} cores...{E}")
    results = apply_offset(args.offset, cores, max_cores)
    _print_results(results)
    if not any(r["ok"] for r in results):
        _fail("no core accepted the offset; config was not saved")
    try:
        save(args.offset, cores, CONFIG_FILE)
    except (ConfigError, OSError) as exc:
        _fail(f"failed to save config: {exc}")
    print(f"{B}Saved to {CONFIG_FILE}{E}")
    if not all(r["ok"] for r in results):
        sys.exit(1)


def cmd_apply(args):
    info = _check(args.force)
    if not CONFIG_FILE.exists():
        _fail(f"no saved config at {CONFIG_FILE} - run 'ryzen-undervolt set -30' first")
    try:
        offset, cores = load(CONFIG_FILE)
    except ConfigError as exc:
        _fail(str(exc))
    print(f"{B}Applying saved config: {offset} mV to {cores} cores...{E}")
    results = apply_offset(offset, cores, min(info.cores, MAX_CORES))
    _print_results(results)
    if not all(r["ok"] for r in results):
        sys.exit(1)


def cmd_list(args):
    info = _check(args.force)
    cores = min(info.cores, MAX_CORES)
    print(f"{W}Core  Offset{E}")
    print("─" * 16)
    for c, core_id in enumerate(discover_core_ids(cores)):
        try:
            val = get_core_offset(core_id)
            color = G if val < 0 else Y if val > 0 else ""
            print(f"  #{c:<4} {color}{val} mV{E}")
        except Exception as exc:
            print(f"  #{c:<4} {R}error: {exc}{E}")


def cmd_reset(args):
    _check(args.force)
    reset_all_offsets()
    print(f"{G}All offsets reset to 0{E}")
    if CONFIG_FILE.exists():
        try:
            remove(CONFIG_FILE)
        except OSError as exc:
            _fail(f"offsets were reset, but the saved config could not be removed: {exc}")
        print(f"{B}Removed saved config {CONFIG_FILE} (it will not be re-applied on boot){E}")


def cmd_show(args):
    print(f"{W}Config:{E} {CONFIG_FILE}")
    if not CONFIG_FILE.exists():
        print("  (no config saved yet - use 'ryzen-undervolt set -30' to create one)")
        return
    try:
        offset, cores = load(CONFIG_FILE)
    except ConfigError as exc:
        _fail(str(exc))
    print(f"  offset = {offset} mV")
    print(f"  cores  = {cores}")


def cmd_check_update(args):
    """Explicit, optional update notice. Never needs root or the SMU driver."""
    del args
    try:
        latest = update.check_for_update(VERSION)
    except update.UpdateCheckError as exc:
        _fail(f"could not check for updates: {exc}")
    if latest is None:
        print(f"ryzen-undervolt {VERSION} is up to date (no newer release found).")
        return
    print(f"New version available: {latest.label}")
    print(f"Release page: {latest.url}")
    print("Nothing was downloaded or installed; update by hand when convenient.")


def main():
    parser = argparse.ArgumentParser(
        prog="ryzen-undervolt",
        description="PBO curve offset - Zen 3 AM4",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    sub = parser.add_subparsers(dest="cmd")

    p = sub.add_parser("set", help="Set, apply and save offset")
    p.add_argument("offset", type=int, help="Offset in mV (negative, e.g. -30)")
    p.add_argument("-c", "--cores", type=int, default=None, help="Core count (default: detected physical cores)")
    p.add_argument("--force", action="store_true", help="Skip the aggressive value warning and CPU support check")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("apply", help="Apply saved config")
    p.add_argument("--force", action="store_true", help="Continue on untested/unsupported CPUs")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("list", help="Read current offsets from SMU")
    p.add_argument("--force", action="store_true", help="Continue on untested/unsupported CPUs")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("reset", help="Reset all offsets to 0 and remove the saved config")
    p.add_argument("--force", action="store_true", help="Continue on untested/unsupported CPUs")
    p.set_defaults(func=cmd_reset)

    p = sub.add_parser("show", help="Show saved config")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("check-update", help="Check GitHub Releases for a newer version (no root required)")
    p.set_defaults(func=cmd_check_update)

    args = parser.parse_args()
    if not getattr(args, "func", None):
        parser.print_help()
        sys.exit(0)
    args.func(args)


if __name__ == "__main__":
    main()
