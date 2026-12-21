from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_dependency_policy import (
    EXACT_NPM_VERSION,
    EXACT_REQUIREMENT,
    read_requirement_lines,
    validate_hashed_python_lock,
    validate_npm_manifest,
)


class DependencyPolicyTests(unittest.TestCase):
    def test_python_exact_pin_accepts_extras(self):
        self.assertRegex("psycopg[binary]==3.3.10", EXACT_REQUIREMENT)
        self.assertRegex("Django==5.2.20", EXACT_REQUIREMENT)

    def test_python_range_is_not_a_lock(self):
        self.assertNotRegex("Django>=5.2,<5.3", EXACT_REQUIREMENT)

    def test_npm_exact_semver_is_accepted(self):
        self.assertRegex("19.3.1", EXACT_NPM_VERSION)
        self.assertNotRegex("^19.3.1", EXACT_NPM_VERSION)
        self.assertNotRegex("~19.3.1", EXACT_NPM_VERSION)
        self.assertNotRegex("latest", EXACT_NPM_VERSION)

    def test_requirement_comments_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "requirements.txt"
            path.write_text("# header\nDjango==5.2.20\n\nPillow==13.0.0  # image processing\n", encoding="utf-8")
            self.assertEqual(
                read_requirement_lines(path),
                ["Django==5.2.20", "Pillow==13.0.0"],
            )

    def test_package_manifest_shape_is_json_serializable(self):
        sample = {"dependencies": {"react": "19.3.1"}}
        self.assertEqual(json.loads(json.dumps(sample)), sample)


    def test_npm_lockfile_must_match_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frontend = root / "frontend"
            frontend.mkdir()
            package = {
                "name": "edutrack-frontend",
                "version": "0.9.7",
                "dependencies": {"react": "19.3.1"},
                "devDependencies": {"vite": "8.4.2"},
            }
            (frontend / "package.json").write_text(json.dumps(package), encoding="utf-8")
            lock = {
                "name": package["name"],
                "version": package["version"],
                "lockfileVersion": 3,
                "packages": {
                    "": {
                        "name": package["name"],
                        "version": package["version"],
                        "dependencies": package["dependencies"],
                        "devDependencies": package["devDependencies"],
                    },
                    "node_modules/react": {"version": "19.3.1", "integrity": "sha512-test"},
                },
            }
            (frontend / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
            with patch("scripts.check_dependency_policy.ROOT", root):
                errors, warnings = validate_npm_manifest(require_lock=True)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_npm_lockfile_detects_direct_dependency_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frontend = root / "frontend"
            frontend.mkdir()
            package = {"name": "demo", "version": "1.0.0", "dependencies": {"react": "19.3.1"}}
            (frontend / "package.json").write_text(json.dumps(package), encoding="utf-8")
            lock = {
                "lockfileVersion": 3,
                "packages": {
                    "": {"name": "demo", "version": "1.0.0", "dependencies": {"react": "19.3.0"}},
                    "node_modules/react": {"version": "19.3.0"},
                },
            }
            (frontend / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
            with patch("scripts.check_dependency_policy.ROOT", root):
                errors, _ = validate_npm_manifest(require_lock=True)
            self.assertTrue(any("do not match" in error for error in errors))

    def test_hash_lock_requires_hash_for_every_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements-hashed.lock.txt").write_text(
                """Django==5.2.20 \
    --hash=sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Pillow==13.0.0 \
    --hash=sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
""",
                encoding="utf-8",
            )
            with patch("scripts.check_dependency_policy.ROOT", root):
                errors, warnings = validate_hashed_python_lock(require_lock=True)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_hash_lock_accepts_pip_compile_hash_continuation_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hash_one = "a" * 64
            hash_two = "b" * 64
            lock_text = (
                "Django==5.2.20 \\\n"
                f"    --hash=sha256:{hash_one} \\\n"
                f"    --hash=sha256:{hash_two}\n"
            )
            (root / "requirements-hashed.lock.txt").write_text(
                lock_text, encoding="utf-8"
            )
            with patch("scripts.check_dependency_policy.ROOT", root):
                errors, warnings = validate_hashed_python_lock(require_lock=True)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_hash_lock_rejects_package_without_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements-hashed.lock.txt").write_text(
                """Django==5.2.20 \
    --hash=sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Pillow==13.0.0
""",
                encoding="utf-8",
            )
            with patch("scripts.check_dependency_policy.ROOT", root):
                errors, _ = validate_hashed_python_lock(require_lock=True)
            self.assertTrue(any("pillow==13.0.0" in error.lower() for error in errors))

    def test_hash_lock_preserves_runtime_dependency_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.lock.txt").write_text(
                "Django==5.2.20\nPillow==13.0.0\n", encoding="utf-8"
            )
            (root / "requirements-hashed.lock.txt").write_text(
                """Django==5.2.20 \
    --hash=sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Pillow==12.0.0 \
    --hash=sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
""",
                encoding="utf-8",
            )
            with patch("scripts.check_dependency_policy.ROOT", root):
                errors, _ = validate_hashed_python_lock(require_lock=True)
            self.assertTrue(any("pillow==13.0.0" in error.lower() for error in errors))


if __name__ == "__main__":
    unittest.main()
