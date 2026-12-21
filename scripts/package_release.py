#!/usr/bin/env python3
"""Build clean full and root-relative patch ZIPs from a v0.9.9 baseline."""
from __future__ import annotations

import argparse
import hashlib
import os
import stat
import tempfile
import zipfile
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_release_artifact import (
    validate_patch_archive,
    validate_source_tree,
    validate_zip_archive,
)

EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".tox", ".cache", "media", "backups",
    "pre-restore", "logs", "staticfiles", "playwright-report", "test-results", "dist", "react-build",
}
EXCLUDED_NAMES = {".env", ".DS_Store", "Thumbs.db", ".coverage", "coverage.xml"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".sqlite", ".sqlite3", ".db", ".sqlite3-wal", ".sqlite3-shm", ".sqlite3-journal", ".db-wal", ".db-shm", ".dump", ".pem", ".key", ".log"}


def files_for_release(root: Path) -> dict[str, Path]:
    root = root.resolve()
    result: dict[str, Path] = {}
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        kept_dirs = []
        for name in dirs:
            item = current_path / name
            if name in EXCLUDED_DIRS or name.startswith(".edutrack-media-restore-"):
                continue
            if item.is_symlink():
                raise ValueError(f"Symlink directory is not allowed in a release: {item.relative_to(root)}")
            kept_dirs.append(name)
        dirs[:] = kept_dirs
        for name in files:
            item = current_path / name
            relative = item.relative_to(root).as_posix()
            pure = PurePosixPath(relative)
            if name in EXCLUDED_NAMES or (name.startswith(".env.") and name not in {".env.example", ".env.production.example"}):
                continue
            if any(part in EXCLUDED_DIRS for part in pure.parts):
                continue
            lower_name = name.lower()
            if item.suffix.lower() in EXCLUDED_SUFFIXES or lower_name.endswith(".tar.gz") or ".pre-restore-" in lower_name:
                continue
            if item.is_symlink():
                raise ValueError(f"Symlink file is not allowed in a release: {relative}")
            if not item.is_file():
                continue
            result[relative] = item
    return dict(sorted(result.items()))


def write_zip(path: Path, files: dict[str, Path], *, prefix: str = "") -> None:
    """Write a byte-reproducible ZIP with stable timestamps and file modes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.comment = b""
        for relative, source in sorted(files.items()):
            name = f"{prefix}/{relative}" if prefix else relative
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | stat.S_IMODE(source.stat().st_mode)) << 16
            info.flag_bits |= 0x800  # UTF-8 filename encoding.
            archive.writestr(info, source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def safe_extract_base(archive_path: Path, destination: Path) -> Path:
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip():
            raise ValueError("Base ZIP CRC verification failed")
        roots = set()
        for info in archive.infolist():
            raw = info.filename
            normalized = raw[:-1] if raw.endswith("/") else raw
            pure = PurePosixPath(normalized)
            if pure.is_absolute() or "\\" in raw or any(part in {"", ".", ".."} for part in normalized.split("/")):
                raise ValueError(f"Unsafe base ZIP path: {raw}")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise ValueError(f"Symlink in base ZIP: {raw}")
            if pure.parts:
                roots.add(pure.parts[0])
        if len(roots) != 1:
            raise ValueError(f"Base archive must have one project root, found {sorted(roots)}")
        archive.extractall(destination)
    base_root = destination / next(iter(roots))
    if not (base_root / "VERSION").is_file():
        raise ValueError("Base archive does not contain VERSION")
    return base_root


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--base-zip", type=Path, required=True, help="Previous full source archive, e.g. v0.9.9")
    parser.add_argument("--output-dir", type=Path, default=Path("dist"))
    args = parser.parse_args()

    source = args.source.resolve()
    version = (source / "VERSION").read_text(encoding="utf-8").strip()
    errors, warnings = validate_source_tree(source)
    if errors:
        raise SystemExit("Source check failed:\n- " + "\n- ".join(errors))
    for warning in warnings:
        print("WARNING:", warning)

    source_files = files_for_release(source)
    root_name = f"edutrack-v{version}"
    full_zip = args.output_dir / f"{root_name}.zip"
    patch_zip = args.output_dir / f"{root_name}-patch-from-v0.9.9.zip"
    sums_file = args.output_dir / f"{root_name}-SHA256SUMS.txt"

    write_zip(full_zip, source_files, prefix=root_name)

    with tempfile.TemporaryDirectory(prefix="edutrack-base-") as tmp:
        base_root = safe_extract_base(args.base_zip.resolve(), Path(tmp))
        base_files = files_for_release(base_root)
        removed = sorted(set(base_files) - set(source_files))
        if removed:
            raise SystemExit("Patch contains source deletions that require a separate migration/removal plan:\n- " + "\n- ".join(removed))
        changed = {
            relative: path for relative, path in source_files.items()
            if relative not in base_files or path.read_bytes() != base_files[relative].read_bytes()
        }
        if "PATCH_INSTRUCTIONS.txt" not in changed:
            changed["PATCH_INSTRUCTIONS.txt"] = source_files["PATCH_INSTRUCTIONS.txt"]
        write_zip(patch_zip, changed)

    full_errors, full_warnings = validate_zip_archive(full_zip, expected_version=version)
    patch_errors, patch_warnings = validate_patch_archive(patch_zip, expected_version=version)
    if full_errors or patch_errors:
        raise SystemExit("Artifact validation failed:\n- " + "\n- ".join(full_errors + patch_errors))
    for warning in full_warnings + patch_warnings:
        print("WARNING:", warning)

    sums_file.write_text(
        f"{sha256(full_zip)}  {full_zip.name}\n{sha256(patch_zip)}  {patch_zip.name}\n",
        encoding="utf-8",
    )
    print(f"Full ZIP: {full_zip} ({full_zip.stat().st_size} bytes)")
    print(f"Patch ZIP: {patch_zip} ({patch_zip.stat().st_size} bytes; {len(changed)} changed files)")
    print(f"SHA-256 manifest: {sums_file}")
    print("Release packages: PASS (lockfile warnings remain until genuine lockfiles are added)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
