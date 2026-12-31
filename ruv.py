#!/usr/bin/env python3
"""
Ryzen SMU communication - Vermeer (Ryzen 5000 desktop)
Confirmed: Ryzen 7 5700X3D, Ryzen 7 5800X3D
Should work: all Vermeer (5600X, 5700X, 5800X, 5900X, 5950X)
Untested: Cezanne (5000G APU)
Not supported: Matisse (3000), Renoir (4000G), Raphael (7000), Granite Ridge (9000)
"""

import os
import struct
import time

FS_PATH = "/sys/kernel/ryzen_smu_drv/"
VER_PATH = FS_PATH + "version"
SMU_ARGS = FS_PATH + "smu_args"
MP1_CMD = FS_PATH + "mp1_smu_cmd"

OP_SET_CORE_OFFSET = 0x35
OP_RESET_ALL_OFFSETS = 0x36
OP_GET_CORE_OFFSET = 0x48

# Curve Optimizer range of Zen 3 (same limit as the Windows tool).
OFFSET_MIN = -30
OFFSET_MAX = 0

# The SMU core mask supports core ids 0..15.
MAX_CORES = 16

# The ryzen_smu driver executes mailbox commands synchronously, but poll
# briefly anyway so a busy/wedged SMU results in an error instead of a hang.
POLL_INTERVAL_S = 0.01
POLL_TIMEOUT_S = 5.0

# Status codes returned by mp1_smu_cmd (see the ryzen_smu README).
STATUS_NAMES = {
    0x00: "WAITING",
    0x01: "OK",
    0xF6: "PCI PROGRAMMING ERROR",
    0xF7: "MEMORY MAP ERROR",
    0xF8: "INSUFFICIENT BUFFER SIZE",
    0xF9: "UNSUPPORTED PLATFORM",
    0xFA: "INVALID ARGUMENT",
    0xFB: "COMMAND TIMEOUT",
    0xFC: "REJECTED - BUSY",
    0xFD: "REJECTED - PREREQUISITE UNMET",
    0xFE: "UNKNOWN COMMAND",
    0xFF: "FAILED",
}

STATUS_BUSY = 0xFC


class SmuError(RuntimeError):
    """Raised when the SMU rejects a command."""

    def __init__(self, op, status):
        name = STATUS_NAMES.get(status, "UNKNOWN STATUS")
        super().__init__(f"SMU command 0x{op:02X} failed: {name} (0x{status:02X})")
        self.op = op
        self.status = status


class SmuTimeoutError(RuntimeError):
    """Raised when the SMU mailbox never reports a result."""


def is_root():
    return os.geteuid() == 0


def driver_loaded():
    return os.path.isfile(VER_PATH)


def _read_exact(path, size):
    with open(path, "rb") as f:
        data = f.read(size)
    if len(data) != size:
        raise IOError(f"Short read from {path}: expected {size} bytes, got {len(data)}")
    return data


def _read32(path):
    return struct.unpack("<I", _read_exact(path, 4))[0]


def _write32(path, value):
    with open(path, "wb") as f:
        return f.write(struct.pack("<I", value)) == 4


def _read192(path):
    return struct.unpack("<IIIIII", _read_exact(path, 24))


def _write192(path, *values):
    with open(path, "wb") as f:
        return f.write(struct.pack("<IIIIII", *values)) == 24


def _wait_for_status(op):
    deadline = time.monotonic() + POLL_TIMEOUT_S
    while True:
        status = _read32(MP1_CMD)
        if status != 0:
            return status
        if time.monotonic() >= deadline:
            raise SmuTimeoutError(f"Timed out waiting for SMU command 0x{op:02X}")
        time.sleep(POLL_INTERVAL_S)


def _smu_command(op, arg1, arg2=0, arg3=0, arg4=0, arg5=0, arg6=0):
    if not _write192(SMU_ARGS, arg1, arg2, arg3, arg4, arg5, arg6):
        raise IOError("Failed to write SMU arguments")

    if not _write32(MP1_CMD, op):
        raise IOError("Failed to send SMU command")

    status = _wait_for_status(op)
    if status != 0x01:
        raise SmuError(op, status)

    return _read192(SMU_ARGS)


def _core_mask(core_id):
    if not 0 <= core_id < MAX_CORES:
        raise ValueError(f"Core id out of range: {core_id}")
    return ((core_id & 8) << 5 | core_id & 7) << 20


def discover_core_ids(cores):
    """Return the SMU slot id of each physical core.

    CPUs with disabled cores (5600X, 5900X) leave gaps in the slot numbering,
    so probe with the read command and keep the slots the SMU accepts. Falls
    back to sequential ids when probing does not find every core.
    """
    if not 1 <= cores <= MAX_CORES:
        raise ValueError(f"Core count must be between 1 and {MAX_CORES}, got {cores}")

    found = []
    for core_id in range(MAX_CORES):
        try:
            get_core_offset(core_id)
        except SmuError as exc:
            if exc.status == STATUS_BUSY:
                break
            continue
        except (OSError, SmuTimeoutError):
            break
        found.append(core_id)
        if len(found) == cores:
            return found
    return list(range(cores))


def _to_signed_32(value):
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def get_core_offset(core_id):
    result = _smu_command(OP_GET_CORE_OFFSET, _core_mask(core_id))
    return _to_signed_32(result[0])


def set_core_offset(core_id, value):
    if not OFFSET_MIN <= value <= OFFSET_MAX:
        raise ValueError(f"Offset {value} mV is outside the supported range {OFFSET_MIN}..{OFFSET_MAX}")
    _smu_command(OP_SET_CORE_OFFSET, _core_mask(core_id) | (value & 0xFFFF))


def reset_all_offsets():
    _smu_command(OP_RESET_ALL_OFFSETS, 0)


def apply_offset(offset, cores, total_cores=None):
    """Apply offset to the first `cores` of the CPU's `total_cores` physical cores."""
    if not 1 <= cores <= MAX_CORES:
        raise ValueError(f"Core count must be between 1 and {MAX_CORES}, got {cores}")

    core_ids = discover_core_ids(max(cores, total_cores or cores))[:cores]
    results = []
    for core, core_id in enumerate(core_ids):
        entry = {
            "core": core,
            "requested": offset,
            "actual": None,
            "ok": False,
            "error": None,
        }
        try:
            set_core_offset(core_id, offset)
            readback = get_core_offset(core_id)
            entry["actual"] = readback
            entry["ok"] = readback == offset
        except Exception as exc:  # reported per core; keep applying the rest
            entry["error"] = str(exc)
        results.append(entry)
        time.sleep(0.05)
    return results
