#!/usr/bin/env python3
"""Validate EduTrack dependency manifests without contacting package registries."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXACT_REQUIREMENT = re.compile(
    r"^[A-Za-z0-9_.-]+(?:\[[A-Za-z0-9_,.-]+\])?==[A-Za-z0-9][A-Za-z0-9_.!+~-]*$"
)
EXACT_NPM_VERSION = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
PINNED_PACKAGE = re.compile(r"^([A-Za-z0-9_.-]+)(?:\[[A-Za-z0-9_,.-]+\])?==([A-Za-z0-9][A-Za-z0-9_.!+~-]*)")


def read_requirement_lines(path: Path) -> list[str]:
    lines: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "  #" in line:
            line = line.split("  #", 1)[0].strip()
        lines.append(line)
    return lines


def validate_python_manifest(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"Missing Python manifest: {path.relative_to(ROOT)}"]
    lines = read_requirement_lines(path)
    if not lines:
        errors.append(f"Python manifest is empty: {path.relative_to(ROOT)}")
    for line in lines:
        # requirements-hashed.lock.txt contains hashes on continuation lines;
        # this checker validates the source/version lock, not pip's hash syntax.
        if line.startswith("--"):
            continue
        if not EXACT_REQUIREMENT.fullmatch(line):
            errors.append(
                f"Python dependency is not exactly pinned in {path.relative_to(ROOT)}: {line}"
            )
    return errors


def validate_npm_manifest(require_lock: bool) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    package_path = ROOT / "frontend" / "package.json"
    if not package_path.exists():
        return ["Missing frontend/package.json"], warnings
    try:
        package = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Cannot read frontend/package.json: {exc}"], warnings

    all_dependencies = {}
    all_dependencies.update(package.get("dependencies", {}))
    all_dependencies.update(package.get("devDependencies", {}))
    for name, version in sorted(all_dependencies.items()):
        if not isinstance(version, str) or not EXACT_NPM_VERSION.fullmatch(version):
            errors.append(f"npm dependency is not exactly pinned: {name}={version!r}")

    lock_path = ROOT / "frontend" / "package-lock.json"
    if not lock_path.exists():
        message = "frontend/package-lock.json is missing; npm install is not fully reproducible yet"
        if require_lock:
            errors.append(message)
        else:
            warnings.append(message)
        return errors, warnings

    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot read frontend/package-lock.json: {exc}")
        return errors, warnings

    if lock.get("lockfileVersion", 0) < 3:
        errors.append("frontend/package-lock.json must use lockfileVersion 3 or newer")
    root_package = lock.get("packages", {}).get("", {})
    if root_package.get("name") != package.get("name"):
        errors.append("package-lock root package name does not match frontend/package.json")
    if root_package.get("version") != package.get("version"):
        errors.append("package-lock root package version does not match frontend/package.json")
    for dependency_kind in ("dependencies", "devDependencies"):
        expected = package.get(dependency_kind, {})
        actual = root_package.get(dependency_kind, {})
        if expected != actual:
            errors.append(
                f"package-lock root {dependency_kind} do not match frontend/package.json"
            )
    packages = lock.get("packages", {})
    if not isinstance(packages, dict) or len(packages) <= 1:
        errors.append("frontend/package-lock.json contains no resolved dependency tree")
    elif isinstance(packages, dict):
        for package_path, metadata in packages.items():
            if not package_path.startswith("node_modules/") or not isinstance(metadata, dict):
                continue
            resolved = metadata.get("resolved", "")
            if "registry.npmjs.org" in resolved and not metadata.get("integrity"):
                errors.append(f"npm registry package is missing integrity metadata: {package_path}")
    return errors, warnings


def validate_hashed_python_lock(require_lock: bool) -> tuple[list[str], list[str]]:
    path = ROOT / "requirements-hashed.lock.txt"
    if not path.exists():
        message = "requirements-hashed.lock.txt is missing; Python versions are pinned but hashes are not enforced"
        return ([message] if require_lock else []), ([] if require_lock else [message])

    errors: list[str] = []
    package_blocks = 0
    active_requirement: str | None = None
    active_has_hash = False
    hashed_versions: dict[str, str] = {}

    def finish_block() -> None:
        nonlocal active_requirement, active_has_hash
        if active_requirement is not None:
            if not active_has_hash:
                errors.append(f"SHA-256 hash missing for Python dependency: {active_requirement}")
            active_requirement = None
            active_has_hash = False

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("--hash="):
            # pip-compile uses a trailing backslash to continue long requirement
            # blocks. It is line syntax, not part of the SHA-256 value.
            hash_entry = line.removesuffix("\\").strip()
            if not re.fullmatch(r"--hash=sha256:[a-fA-F0-9]{64}", hash_entry):
                errors.append(f"Invalid SHA-256 hash entry: {hash_entry}")
            if active_requirement is None:
                errors.append("Found a SHA-256 hash outside a dependency block")
            else:
                active_has_hash = True
            continue
        if "==" in line and not line.startswith("--"):
            finish_block()
            package_blocks += 1
            active_requirement = line.removesuffix("\\").strip()
            match = PINNED_PACKAGE.match(active_requirement)
            if not match:
                errors.append(f"Hash lock entry is not an exact package pin: {active_requirement}")
            else:
                name = re.sub(r"[-_.]+", "-", match.group(1)).lower()
                hashed_versions[name] = match.group(2)
            active_has_hash = "--hash=sha256:" in line
            continue
        if line.startswith("--"):
            # pip options (for example, index-url) are not dependencies.
            continue

    finish_block()
    if package_blocks == 0:
        errors.append("requirements-hashed.lock.txt contains no pinned packages")

    source_path = ROOT / "requirements.lock.txt"
    if source_path.exists():
        source_versions: dict[str, str] = {}
        for source_line in read_requirement_lines(source_path):
            match = PINNED_PACKAGE.match(source_line)
            if match:
                name = re.sub(r"[-_.]+", "-", match.group(1)).lower()
                source_versions[name] = match.group(2)
        for name, version in source_versions.items():
            if hashed_versions.get(name) != version:
                errors.append(
                    f"Hashed Python lock does not preserve requirements.lock pin: {name}=={version}"
                )
    return errors, []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail when either npm or hash-based Python lockfile is absent",
    )
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    errors.extend(validate_python_manifest(ROOT / "requirements.lock.txt"))
    errors.extend(validate_python_manifest(ROOT / "requirements.in"))
    errors.extend(validate_python_manifest(ROOT / "requirements-audit-tools.txt"))
    errors.extend(validate_python_manifest(ROOT / "requirements-lock-tools.txt"))
    npm_errors, npm_warnings = validate_npm_manifest(args.strict)
    errors.extend(npm_errors)
    warnings.extend(npm_warnings)
    hash_errors, hash_warnings = validate_hashed_python_lock(args.strict)
    errors.extend(hash_errors)
    warnings.extend(hash_warnings)

    if warnings:
        for warning in warnings:
            print(f"WARNING: {warning}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"Dependency policy: FAILED ({len(errors)} error(s))", file=sys.stderr)
        return 1

    print("Python dependency pins: PASS")
    print("npm direct dependency pins: PASS")
    if (ROOT / "frontend" / "package-lock.json").exists():
        print("npm lockfile: PASS")
    if (ROOT / "requirements-hashed.lock.txt").exists():
        print("Python hash lock: PASS")
    print("Dependency policy: PASS" if not warnings else "Dependency policy: PASS WITH WARNINGS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
