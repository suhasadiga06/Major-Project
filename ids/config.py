"""Load ids/config.yaml once and expose it as a plain dict.

Both the IDS and the attack scripts import this so there is exactly one place
the PLC address, allowlist and serial ports are defined.

Two layers, deep-merged (local wins):
  * ids/config.yaml        -- shared, committed: thresholds, register map, defaults.
                              NEVER put a real laptop IP / adapter / COM port here.
  * ids/config.local.yaml  -- per-machine, git-ignored: network.ids_host,
                              network.allowlist, network.sniff_interface,
                              serial.arduino.port, plc.ip if the Pi moved.
                              Written for you by `python -m ids.netfix`.

Every laptop's addresses drift between sessions (DHCP, Ethernet<->Wi-Fi, the
Arduino's COM port, which laptop runs the IDS), so those live in the local
file, which is regenerated in one command instead of hand-edited.
"""
from __future__ import annotations

import pathlib
import yaml

_CONFIG_PATH = pathlib.Path(__file__).with_name("config.yaml")
LOCAL_CONFIG_PATH = pathlib.Path(__file__).with_name("config.local.yaml")


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge `override` into a copy of `base`. Dicts merge key by
    key; anything else (scalars, lists such as network.allowlist) is replaced
    outright, so a local allowlist is THE allowlist, not appended to one."""
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load(path: str | pathlib.Path | None = None, merge_local: bool = True) -> dict:
    p = pathlib.Path(path) if path else _CONFIG_PATH
    with p.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    # Only the default shared config gets the per-machine overlay; an explicit
    # path (tests, tools) is loaded exactly as given.
    if merge_local and path is None and LOCAL_CONFIG_PATH.exists():
        with LOCAL_CONFIG_PATH.open("r", encoding="utf-8") as fh:
            local = yaml.safe_load(fh) or {}
        if not isinstance(local, dict):
            raise ValueError(f"{LOCAL_CONFIG_PATH} must be a YAML mapping (delete it and re-run `python -m ids.netfix`)")
        cfg = deep_merge(cfg, local)
    _warn_placeholders(cfg)
    return cfg


def _warn_placeholders(cfg: dict) -> None:
    stack = [("", cfg)]
    hits = []
    while stack:
        prefix, node = stack.pop()
        if isinstance(node, dict):
            for k, v in node.items():
                stack.append((f"{prefix}.{k}".lstrip("."), v))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                stack.append((f"{prefix}[{i}]", v))
        elif isinstance(node, str) and node == "REPLACE_ME":
            hits.append(prefix)
    if hits:
        import warnings

        warnings.warn(
            "config still has placeholder values: " + ", ".join(sorted(hits))
            + " -- run `python -m ids.netfix` to set this laptop's per-machine values",
            stacklevel=2,
        )


CONFIG = load()
