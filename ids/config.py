"""Load ids/config.yaml once and expose it as a plain dict.

Both the IDS and the attack scripts import this so there is exactly one place
the PLC address, allowlist and serial ports are defined.
"""
from __future__ import annotations

import pathlib
import yaml

_CONFIG_PATH = pathlib.Path(__file__).with_name("config.yaml")


def load(path: str | pathlib.Path | None = None) -> dict:
    p = pathlib.Path(path) if path else _CONFIG_PATH
    with p.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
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
            "config.yaml still has placeholder values: " + ", ".join(sorted(hits)),
            stacklevel=2,
        )


CONFIG = load()
