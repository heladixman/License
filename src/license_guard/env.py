"""Minimal zero-dependency .env reader."""

from __future__ import annotations

from pathlib import Path


def find_env_file(start_dir: Path | None = None) -> Path | None:
    """Walk upward from start_dir (or cwd) to locate a .env file."""
    current = (start_dir or Path.cwd()).resolve()
    for directory in (current, *current.parents):
        candidate = directory / ".env"
        if candidate.is_file():
            return candidate
    return None


def load_env_file(env_path: Path | None = None) -> dict[str, str]:
    """Parse key=value pairs from .env without external dependencies."""
    target = env_path or find_env_file()
    if not target or not target.is_file():
        return {}

    values: dict[str, str] = {}
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        values[key] = val
    return values
