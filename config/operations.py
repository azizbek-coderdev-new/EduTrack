"""Operational probes shared by the admin dashboard and scheduled alert command."""
import os
import secrets
import time
import shutil
import socket
from pathlib import Path

from django.conf import settings


def scanner_probe(timeout=None):
    if not bool(getattr(settings, "CLAMAV_ENABLED", False)):
        return {"status": "disabled", "ok": False}
    host = str(getattr(settings, "CLAMAV_HOST", "127.0.0.1"))
    port = int(getattr(settings, "CLAMAV_PORT", 3310))
    timeout = float(timeout or getattr(settings, "CLAMAV_TIMEOUT", 3.0))
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(b"zPING\0")
            data = bytearray()
            while len(data) < 128:
                chunk = sock.recv(128)
                if not chunk:
                    break
                data.extend(chunk)
                if b"\0" in chunk or b"\n" in chunk:
                    break
        response = bytes(data).decode("ascii", errors="replace").strip("\x00\r\n ")
        if response == "PONG":
            return {"status": "ok", "ok": True}
    except (OSError, socket.timeout, ValueError):
        pass
    return {"status": "unavailable", "ok": False}


def media_probe():
    root = Path(settings.MEDIA_ROOT)
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / (".edutrack-health-" + secrets.token_hex(8))
        descriptor = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        probe.unlink()
        usage = shutil.disk_usage(root)
        return {
            "status": "ok", "ok": True,
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "free_percent": round((usage.free / usage.total) * 100, 1) if usage.total else 0,
        }
    except OSError:
        return {"status": "unavailable", "ok": False}


def backup_probe():
    """Check backup-volume write access, capacity and latest archive age."""
    root = Path(settings.BACKUP_ROOT)
    try:
        media_root = Path(settings.MEDIA_ROOT).resolve()
        if root == media_root or media_root in root.parents:
            return {"status": "unavailable", "ok": False, "free_bytes": None, "total_bytes": None, "latest_backup_age_hours": None}
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        probe = root / (".edutrack-backup-health-" + secrets.token_hex(8))
        descriptor = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        probe.unlink()
        usage = shutil.disk_usage(root)
        candidates = [
            item for item in root.glob("edutrack-backup-*.tar.gz")
            if item.is_file() and not item.is_symlink()
        ]
        latest = max(candidates, key=lambda item: item.stat().st_mtime) if candidates else None
        age_hours = max(0.0, (time.time() - latest.stat().st_mtime) / 3600.0) if latest else None
        minimum_free = int(getattr(settings, "OPS_DISK_FREE_MIN_MB", 1024)) * 1024 * 1024
        status = "missing" if latest is None else ("low_space" if usage.free < minimum_free else "ok")
        return {
            "status": status,
            "ok": status == "ok",
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "latest_backup_age_hours": round(age_hours, 2) if age_hours is not None else None,
        }
    except OSError:
        return {"status": "unavailable", "ok": False, "free_bytes": None, "total_bytes": None, "latest_backup_age_hours": None}
