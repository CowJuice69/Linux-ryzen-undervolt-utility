"""
Config persistence - ~/.config/ryzen-undervolt.conf
"""

import os
from pathlib import Path

from ruv import MAX_CORES, OFFSET_MAX, OFFSET_MIN

CONFIG_FILE = Path.home() / ".config" / "ryzen-undervolt.conf"


class ConfigError(Exception):
    """Raised when the saved configuration is missing or invalid."""


def _resolve(path):
    return Path(path) if path is not None else CONFIG_FILE


def validate(offset, cores):
    if isinstance(offset, bool) or not isinstance(offset, int) or not OFFSET_MIN <= offset < OFFSET_MAX:
        raise ConfigError(f"offset must be between {OFFSET_MIN} and {OFFSET_MAX - 1} mV (got {offset!r})")
    if isinstance(cores, bool) or not isinstance(cores, int) or not 1 <= cores <= MAX_CORES:
        raise ConfigError(f"cores must be between 1 and {MAX_CORES} (got {cores!r})")


def load(path=None):
    """Load and validate the saved config. Raises ConfigError if missing/invalid."""
    path = _resolve(path)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(f"no saved config at {path}") from None
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc

    data = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ConfigError(f"invalid line in {path}: {line!r}")
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()

    try:
        offset = int(data["offset"])
        cores = int(data["cores"])
    except (KeyError, ValueError) as exc:
        raise ConfigError(f"invalid config in {path}: {exc}") from None

    validate(offset, cores)
    return offset, cores


def save(offset, cores, path=None):
    """Atomically write the config with owner-only permissions."""
    validate(offset, cores)
    path = _resolve(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"offset={offset}\ncores={cores}\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def remove(path=None):
    _resolve(path).unlink(missing_ok=True)
