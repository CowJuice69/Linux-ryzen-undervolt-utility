#!/usr/bin/env python3
"""
Ryzen SMU communication — Vermeer (Ryzen 5000 desktop)
Confirmed: Ryzen 7 5700X3D, Ryzen 7 5800X3D
Should work: all Vermeer (5600X, 5700X, 5800X, 5900X, 5950X)
Untested: Cezanne (5000G APU)
Not supported: Matisse (3000), Renoir (4000G), Raphael (7000), Granite Ridge (9000)
"""

import os
import struct
from time import sleep

FS_PATH = "/sys/kernel/ryzen_smu_drv/"
VER_PATH = FS_PATH + "version"
SMU_ARGS = FS_PATH + "smu_args"
MP1_CMD  = FS_PATH + "mp1_smu_cmd"

OP_SET_CORE_OFFSET   = 0x35
OP_RESET_ALL_OFFSETS = 0x36
OP_GET_CORE_OFFSET   = 0x48

OFFSET_MIN = -200
OFFSET_MAX = 50


def is_root():
    return os.getenv("SUDO_USER") is not None or os.geteuid() == 0


def driver_loaded():
    return os.path.isfile(VER_PATH)


def _read32(path):
    with open(path, "rb") as f:
        return struct.unpack("<I", f.read(4))[0]


def _write32(path, value):
    with open(path, "wb") as f:
        return f.write(struct.pack("<I", value)) == 4


def _read192(path):
    with open(path, "rb") as f:
        return struct.unpack("<IIIIII", f.read(24))


def _write192(path, *values):
    with open(path, "wb") as f:
        return f.write(struct.pack("<IIIIII", *values)) == 24


def _smu_command(op, arg1, arg2=0, arg3=0, arg4=0, arg5=0, arg6=0):
    value = _read32(MP1_CMD)
    while value == 0:
        sleep(0.1)
        value = _read32(MP1_CMD)

    if not _write192(SMU_ARGS, arg1, arg2, arg3, arg4, arg5, arg6):
        raise IOError("Failed to write SMU args")

    if not _write32(MP1_CMD, op):
        raise IOError("Failed to write SMU command")

    value = _read32(MP1_CMD)
    while value == 0:
        sleep(0.1)
        value = _read32(MP1_CMD)

    if value != 1:
        raise RuntimeError(f"SMU command 0x{op:02X} failed with status 0x{value:02X}")

    return _read192(SMU_ARGS)


def _core_mask(core_id):
    return ((core_id & 8) << 5 | core_id & 7) << 20


def get_core_offset(core_id):
    result = _smu_command(OP_GET_CORE_OFFSET, _core_mask(core_id))
    value = result[0]
    if value > 2**31:
        value -= 2**32
    return value


def set_core_offset(core_id, value):
    _smu_command(OP_SET_CORE_OFFSET, _core_mask(core_id) | value & 0xFFFF)


def reset_all_offsets():
    _smu_command(OP_RESET_ALL_OFFSETS, 0)


def apply_offset(offset, cores):
    results = []
    for c in range(cores):
        try:
            set_core_offset(c, offset)
            readback = get_core_offset(c)
            ok = readback == offset
        except Exception as e:
            readback = None
            ok = False
        results.append({"core": c, "requested": offset, "actual": readback, "ok": ok})
        sleep(0.05)
    return results
