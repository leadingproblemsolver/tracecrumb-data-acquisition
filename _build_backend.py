"""Minimal dependency-free PEP 517 backend for this pure-Python CLI package."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import os
import tarfile
import time
import zipfile
from pathlib import Path

NAME = "tracecrumb-data-acquisition"
DIST = "tracecrumb_data_acquisition"
VERSION = "1.0.0"
DIST_INFO = f"{DIST}-{VERSION}.dist-info"
WHEEL_NAME = f"{DIST}-{VERSION}-py3-none-any.whl"
ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = ROOT / "src" / "tracecrumb_acquisition"


def _metadata() -> str:
    return (
        "Metadata-Version: 2.3\n"
        f"Name: {NAME}\n"
        f"Version: {VERSION}\n"
        "Summary: Reproducible Apollo and Apify acquisition pipeline with provenance and quality gates.\n"
        "Requires-Python: >=3.11\n"
    )


def _wheel() -> str:
    return (
        "Wheel-Version: 1.0\n"
        "Generator: tracecrumb-self-contained-backend 1.0\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    )


def _entry_points() -> str:
    return "[console_scripts]\ntracecrumb-acquire = tracecrumb_acquisition.cli:main\n"


def _hash(data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
    return f"sha256={digest}"


def _wheel_files() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for path in sorted(PACKAGE_ROOT.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            relative = path.relative_to(PACKAGE_ROOT)
            files[str(Path("tracecrumb_acquisition") / relative).replace(os.sep, "/")] = path.read_bytes()
    files[f"{DIST_INFO}/METADATA"] = _metadata().encode()
    files[f"{DIST_INFO}/WHEEL"] = _wheel().encode()
    files[f"{DIST_INFO}/entry_points.txt"] = _entry_points().encode()
    return files


def _record(files: dict[str, bytes]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    for name, data in sorted(files.items()):
        writer.writerow([name, _hash(data), len(data)])
    writer.writerow([f"{DIST_INFO}/RECORD", "", ""])
    return stream.getvalue().encode()


def get_requires_for_build_wheel(config_settings=None):
    return []


def get_requires_for_build_editable(config_settings=None):
    return []


def get_requires_for_build_sdist(config_settings=None):
    return []


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    target = Path(metadata_directory) / DIST_INFO
    target.mkdir(parents=True, exist_ok=True)
    (target / "METADATA").write_text(_metadata(), encoding="utf-8")
    (target / "WHEEL").write_text(_wheel(), encoding="utf-8")
    (target / "entry_points.txt").write_text(_entry_points(), encoding="utf-8")
    return DIST_INFO


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    target = Path(wheel_directory) / WHEEL_NAME
    files = _wheel_files()
    files[f"{DIST_INFO}/RECORD"] = _record(files)
    epoch = max(315532800, int(os.environ.get("SOURCE_DATE_EPOCH", "315532800")))
    timestamp = time.gmtime(epoch)[:6]
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=timestamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return WHEEL_NAME


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    # A deterministic regular wheel is preferable to an environment-specific .pth file.
    return build_wheel(wheel_directory, config_settings, metadata_directory)


def build_sdist(sdist_directory, config_settings=None):
    filename = f"{DIST}-{VERSION}.tar.gz"
    target = Path(sdist_directory) / filename
    include = [
        "_build_backend.py", "pyproject.toml", "README.md", "CHANGELOG.md",
        "src", "configs", "docs", "tests", "scripts", ".github", "Dockerfile",
        "compose.yaml", "Makefile", ".env.example", ".gitignore", "SECURITY.md",
        "CONTRIBUTING.md", "reference",
    ]
    with tarfile.open(target, "w:gz") as archive:
        for relative in include:
            path = ROOT / relative
            if path.exists():
                archive.add(path, arcname=f"{DIST}-{VERSION}/{relative}")
    return filename
