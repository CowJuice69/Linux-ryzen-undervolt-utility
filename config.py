"""
Config persistence — ~/.config/ryzen-undervolt.conf
"""

import os
from pathlib import Path

CONFIG_FILE = Path.home() / ".config" / "ryzen-undervolt.conf"
DEFAULT_OFFSET = -30
DEFAULT_CORES = 8


def load():
    if not CONFIG_FILE.exists():
        return DEFAULT_OFFSET, DEFAULT_CORES
    data = {}
    for line in CONFIG_FILE.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()
    try:
        offset = int(data.get("offset", DEFAULT_OFFSET))
        cores = int(data.get("cores", DEFAULT_CORES))
    except ValueError:
        return DEFAULT_OFFSET, DEFAULT_CORES
    return offset, cores


def save(offset, cores):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(f"offset={offset}\ncores={cores}\n")
    CONFIG_FILE.chmod(0o600)
