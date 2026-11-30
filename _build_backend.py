"""Zero-dependency PEP 517 build backend using Python's standard library."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import zipfile
from pathlib import Path

NAME = "license_guard"
DIST_NAME = "license-guard"
VERSION = "0.1.0"
SRC_DIR = Path(__file__).resolve().parent / "src"


def _dist_info_name() -> str:
    return f"{NAME}-{VERSION}.dist-info"


def _metadata_text() -> str:
    return (
        "Metadata-Version: 2.1\n"
        f"Name: {DIST_NAME}\n"
        f"Version: {VERSION}\n"
        "Summary: Client license key verification and protection package for Python projects.\n"
        "Requires-Python: >=3.10\n"
    )


def _wheel_text() -> str:
    return (
        "Wheel-Version: 1.0\n"
        "Generator: _build_backend (0.1.0)\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    )


def _entry_points_text() -> str:
    return "[console_scripts]\nlicense-guard = license_guard.__main__:main\n"


def _record_entry(path: str, data: bytes) -> list[str]:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
    return [path, f"sha256={digest}", str(len(data))]


def _write_dist_info(target_dir: Path) -> Path:
    dist_info = target_dir / _dist_info_name()
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(_metadata_text(), encoding="utf-8")
    (dist_info / "WHEEL").write_text(_wheel_text(), encoding="utf-8")
    (dist_info / "entry_points.txt").write_text(_entry_points_text(), encoding="utf-8")
    return dist_info


def get_requires_for_build_wheel(config_settings=None):
    return []


def get_requires_for_build_editable(config_settings=None):
    return []


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    return _write_dist_info(Path(metadata_directory)).name


def prepare_metadata_for_build_editable(metadata_directory, config_settings=None):
    return _write_dist_info(Path(metadata_directory)).name


def _build_wheel_impl(wheel_directory: str, editable: bool) -> str:
    wheel_name = f"{NAME}-{VERSION}-py3-none-any.whl"
    wheel_path = Path(wheel_directory) / wheel_name
    dist_info = _dist_info_name()
    records: list[list[str]] = []

    with zipfile.ZipFile(wheel_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        def add_bytes(arcname: str, data: bytes) -> None:
            zf.writestr(arcname, data)
            records.append(_record_entry(arcname, data))

        if editable:
            add_bytes(f"{NAME}.pth", f"{SRC_DIR}\n".encode("utf-8"))
        else:
            for file_path in SRC_DIR.rglob("*"):
                if file_path.is_file() and "__pycache__" not in file_path.parts:
                    rel = file_path.relative_to(SRC_DIR).as_posix()
                    add_bytes(rel, file_path.read_bytes())

        add_bytes(f"{dist_info}/METADATA", _metadata_text().encode("utf-8"))
        add_bytes(f"{dist_info}/WHEEL", _wheel_text().encode("utf-8"))
        add_bytes(f"{dist_info}/entry_points.txt", _entry_points_text().encode("utf-8"))

        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        for row in records:
            writer.writerow(row)
        writer.writerow([f"{dist_info}/RECORD", "", ""])
        zf.writestr(f"{dist_info}/RECORD", buf.getvalue().encode("utf-8"))

    return wheel_name


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    return _build_wheel_impl(wheel_directory, editable=False)


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    return _build_wheel_impl(wheel_directory, editable=True)
