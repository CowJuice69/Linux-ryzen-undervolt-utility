# AGENTS.md — ryzen-undervolt (Linux)

Guidance for AI coding agents working in this repository.

## Project

**ryzen-undervolt** sets PBO Curve Optimizer offsets on AMD Ryzen 5000 desktop CPUs (Vermeer) on Linux through the [`ryzen_smu`](https://github.com/amkillam/ryzen_smu) kernel driver, and re-applies the saved offset at boot/resume through a systemd service. Repository: `https://github.com/CowJuice69/Linux-ryzen-undervolt-utility` (owner `CowJuice69`, default branch `main`). License: MIT. Version: `1.3.0` (`VERSION` in `cli.py`).

- **Pure Python 3.8+, standard library only.** No third-party packages, no build step, no packaging metadata. Keep it that way.
- Companion Windows tool: `https://github.com/CowJuice69/ryzen-undervolt-windows` (same config file format and SMU commands, different driver path).

## Layout (repo root is the package)

- `ruv.py` — low-level SMU communication through `/sys/kernel/ryzen_smu_drv/` (`smu_args`, `mp1_smu_cmd`, `version`): mailbox commands `OP_SET_CORE_OFFSET = 0x35`, `OP_RESET_ALL_OFFSETS = 0x36`, `OP_GET_CORE_OFFSET = 0x48`; core masks `_core_mask`; `OFFSET_MIN = -30`, `OFFSET_MAX = 0`, `MAX_CORES = 16`; poll timeouts and status-code names. Verified on Ryzen 7 5700X3D / 5800X3D (Vermeer); Cezanne untested; Matisse/Renoir/Raphael/Granite Ridge unsupported.
- `cpu.py` — `/proc/cpuinfo` parsing, `CpuInfo`, `KNOWN_CPUS` mapping `(family, model)` → codename + support level (`supported` / `untested` / `unsupported`), physical-core detection.
- `config.py` — `~/.config/ryzen-undervolt.conf` persistence: `validate(offset, cores)`, `load`, `save` (atomic, `0600`), `remove`; `ConfigError` on bad/missing config. Config lines are `offset=<mV>` and `cores=<n>` (same format as the Windows tool).
- `cli.py` — argparse CLI `ryzen-undervolt`: commands `set`, `apply`, `list`, `reset`, `show`; `VERSION`, `AGGRESSIVE_THRESHOLD = -25` (offsets below -25 mV need confirmation or `--force`), `_check()` enforces root + driver + CPU support (untested/unsupported need `--force`). `install.sh` wraps `/opt/ryzen-undervolt/cli.py`.
- `install.sh` — root-only installer: copies the four `.py` files to `/opt/ryzen-undervolt`, writes `/usr/local/bin/ryzen-undervolt` wrapper (invokes the detected `python3`), installs and enables `/etc/systemd/system/ryzen-undervolt.service` (`ExecStartPre=-/sbin/modprobe ryzen_smu`, `ExecStart=<python> /opt/ryzen-undervolt/cli.py apply`, no `RemainAfterExit` so it runs again on resume, wanted by `multi-user.target` and suspend/hibernate targets); `--uninstall` removes all of it.
- `tests/` — `unittest` suites: `test_cli.py`, `test_config.py`, `test_cpu.py`, `test_ruv.py` (44 tests, no hardware/root required; hardware and files are mocked).
- `README.md` — English user docs (install, commands, recommended offsets, compatibility, requirements, config, tests, FAQ).

## Commands

```bash
python3 -m unittest discover -v        # run all tests from the repo root (no root/hardware needed)
python3 cli.py --help                  # CLI help
# install on a real Linux machine (root, ryzen_smu loaded):
sudo ./install.sh
sudo ryzen-undervolt set -20 && sudo ryzen-undervolt list
sudo ./install.sh --uninstall
```

- There is no CI workflow; run `python3 -m unittest discover -v` (and `python3 -m py_compile cli.py config.py cpu.py ruv.py`) before finishing.

## Safety and behaviour contracts

- Never bypass `config.validate()` or the `_check()` guards: `set` refuses untested/unsupported CPUs without `--force`, asks for confirmation (or `--force`) below `-25 mV`, and validates `-30 <= offset < 0` mV and `1 <= cores <= 16`. Read-back mismatches (CPU clamping) must exit non-zero. Keep `--force` warnings on stderr.
- `apply_offset`/`reset_all_offsets`/`get_core_offset` must stay thin wrappers around the sysfs files with bounded polling (never hang on a wedged SMU) and must restore/clear state cleanly; tests mock `open`/`os` so they run on Windows dev machines too.
- Config writes are atomic with `0600` permissions; never leave a partial/insecure config. `reset` zeroes offsets and removes the saved config.
- Colours are disabled when stdout is not a TTY or `NO_COLOR` is set (`_COLOR` in `cli.py`); user messages are English.
- Tests import the modules as top-level (`import cli`, `import config`, …) — keep files at repo root importable without package-relative imports.
- README is English, with badges, quick start, command table, recommended offsets, compatibility table, FAQ; update it when commands, defaults, version or compatibility change. Commit messages are English and imperative.
- License MIT; no proprietary code or copied GPL code.
