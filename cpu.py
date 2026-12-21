"""CPU detection helpers.

Reads topology and family/model information from /proc/cpuinfo so the CLI can
pick sensible defaults and refuse to run on CPUs where the Vermeer SMU
opcodes are not safe to use.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CPUINFO_PATH = Path("/proc/cpuinfo")

# (family, model) -> (codename, support level)
# "supported" = confirmed working, "untested" and "unsupported" require --force.
KNOWN_CPUS: Dict[Tuple[int, int], Tuple[str, str]] = {
    (25, 33): ("Vermeer", "supported"),          # Ryzen 5000 desktop (5700X3D, 5800X3D, ...)
    (25, 80): ("Cezanne", "untested"),           # Ryzen 5000G APUs
    (23, 113): ("Matisse", "unsupported"),       # Ryzen 3000 desktop
    (23, 96): ("Renoir", "unsupported"),         # Ryzen 4000G APUs
    (25, 97): ("Raphael", "unsupported"),        # Ryzen 7000 desktop
    (26, 68): ("Granite Ridge", "unsupported"),  # Ryzen 9000 desktop
}


@dataclass(frozen=True)
class CpuInfo:
    family: int
    model: int
    cores: int
    codename: str
    support: str  # "supported" | "untested" | "unsupported"
    vendor: str = "AuthenticAMD"

    @property
    def description(self) -> str:
        return f"{self.codename} (family {self.family:#x}, model {self.model:#x})"


def _read_cpuinfo(path: Path) -> List[Dict[str, str]]:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    blocks: List[Dict[str, str]] = []
    current: Dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            if current:
                blocks.append(current)
                current = {}
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            current[key.strip()] = value.strip()
    if current:
        blocks.append(current)
    return blocks


def _physical_cores(blocks: List[Dict[str, str]], fallback_count: Optional[int]) -> int:
    pairs = set()
    for block in blocks:
        physical_id = block.get("physical id")
        core_id = block.get("core id")
        if physical_id is not None and core_id is not None:
            pairs.add((physical_id, core_id))
    if pairs:
        return len(pairs)

    # Some kernels/containers hide the topology ids; fall back to "cpu cores"
    # (cores per socket) multiplied by the number of sockets.
    cpu_cores = None
    sockets = set()
    for block in blocks:
        if cpu_cores is None and block.get("cpu cores", "").isdigit():
            cpu_cores = int(block["cpu cores"])
        if "physical id" in block:
            sockets.add(block["physical id"])
    if cpu_cores is not None:
        return cpu_cores * max(1, len(sockets))

    if fallback_count is not None:
        return fallback_count
    return os.cpu_count() or 1


def detect_cpu(
    cpuinfo_path: Path = CPUINFO_PATH,
    fallback_count: Optional[int] = None,
) -> CpuInfo:
    """Detect CPU family/model/codename and physical core count."""
    blocks = _read_cpuinfo(cpuinfo_path)
    if not blocks:
        cores = fallback_count if fallback_count is not None else (os.cpu_count() or 1)
        return CpuInfo(0, 0, max(1, cores), "Unknown", "unsupported", "unknown")

    vendor = blocks[0].get("vendor_id", "unknown")
    if vendor != "AuthenticAMD":
        cores = _physical_cores(blocks, fallback_count)
        return CpuInfo(0, 0, max(1, cores), "Non-AMD", "unsupported", vendor)

    try:
        family = int(blocks[0]["cpu family"])
        model = int(blocks[0]["model"])
    except (KeyError, ValueError):
        family = model = 0

    cores = max(1, _physical_cores(blocks, fallback_count))
    codename, support = KNOWN_CPUS.get((family, model), ("Unknown", "unsupported"))
    if family == 0:
        support = "unsupported"
    return CpuInfo(family, model, cores, codename, support, vendor)
