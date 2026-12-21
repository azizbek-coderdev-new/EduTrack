"""Small, dependency-free helpers for secure EduTrack backup archives."""
from __future__ import annotations

import hashlib
import json
import tarfile
from pathlib import PurePosixPath

BACKUP_FORMAT_VERSION = 1
MANIFEST_NAME = "manifest.json"


class BackupFormatError(ValueError):
    """Raised when a backup archive is malformed or unsafe to extract."""


def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def safe_member_name(name):
    """Validate a POSIX archive path; reject traversal, absolute and Windows paths."""
    if not isinstance(name, str) or not name or "\\" in name or "\x00" in name:
        raise BackupFormatError("Backup archive contains an unsafe path.")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise BackupFormatError("Backup archive contains an unsafe path.")
    if any(":" in part for part in path.parts):
        raise BackupFormatError("Backup archive contains an unsafe path.")
    return path


def validate_tar_members(archive: tarfile.TarFile, *, allowed_prefixes=None, max_total_size=None, max_members=10000):
    total = 0
    members = {}
    archive_members = archive.getmembers()
    if len(archive_members) > max_members:
        raise BackupFormatError("Backup archive contains too many entries.")
    for member in archive_members:
        path = safe_member_name(member.name)
        if member.issym() or member.islnk() or member.isdev() or member.isfifo():
            raise BackupFormatError("Backup archive contains a link or special file.")
        if not (member.isfile() or member.isdir()):
            raise BackupFormatError("Backup archive contains an unsupported entry.")
        if allowed_prefixes and not any(path.parts[0] == prefix for prefix in allowed_prefixes):
            raise BackupFormatError("Backup archive contains an unexpected top-level entry.")
        total += max(0, member.size)
        if max_total_size is not None and total > max_total_size:
            raise BackupFormatError("Backup archive exceeds the configured uncompressed size limit.")
        if member.name in members:
            raise BackupFormatError("Backup archive contains duplicate paths.")
        members[member.name] = member
    return members


def load_manifest(archive: tarfile.TarFile, *, max_total_size=None):
    members = validate_tar_members(archive, allowed_prefixes={"manifest.json", "database", "media"}, max_total_size=max_total_size)
    manifest_member = members.get(MANIFEST_NAME)
    if not manifest_member or not manifest_member.isfile() or manifest_member.size > 1024 * 1024:
        raise BackupFormatError("Backup manifest is missing or invalid.")
    stream = archive.extractfile(manifest_member)
    if stream is None:
        raise BackupFormatError("Backup manifest cannot be read.")
    try:
        manifest = json.loads(stream.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupFormatError("Backup manifest is not valid JSON.") from exc
    if not isinstance(manifest, dict) or manifest.get("format_version") != BACKUP_FORMAT_VERSION:
        raise BackupFormatError("Unsupported backup format version.")
    if manifest.get("application") != "EduTrack":
        raise BackupFormatError("Backup application identity is invalid.")
    if not isinstance(manifest.get("application_version"), str) or not isinstance(manifest.get("created_at"), str):
        raise BackupFormatError("Backup manifest version or timestamp is invalid.")
    database = manifest.get("database")
    if not isinstance(database, dict):
        raise BackupFormatError("Backup database metadata is invalid.")
    expected_database = {
        "sqlite": "database/database.sqlite3",
        "postgresql": "database/database.dump",
    }.get(database.get("vendor"))
    if not expected_database or database.get("file") != expected_database:
        raise BackupFormatError("Backup database vendor or path is invalid.")
    _validate_file_metadata(database, minimum_bytes=1)
    media = manifest.get("media")
    if not isinstance(media, dict) or not isinstance(media.get("included"), bool):
        raise BackupFormatError("Backup media metadata is invalid.")
    if media["included"]:
        if media.get("file") != "media/media.tar.gz":
            raise BackupFormatError("Backup media path is invalid.")
        _validate_file_metadata(media, minimum_bytes=1)
    elif media.get("bytes") != 0 or media.get("sha256") not in ("", None):
        raise BackupFormatError("Excluded media must not declare an archive payload.")
    return manifest, members


def _validate_file_metadata(metadata, *, minimum_bytes):
    size = metadata.get("bytes")
    digest = metadata.get("sha256")
    if isinstance(size, bool) or not isinstance(size, int) or size < minimum_bytes:
        raise BackupFormatError("Backup file size metadata is invalid.")
    if not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdefABCDEF" for char in digest):
        raise BackupFormatError("Backup SHA-256 metadata is invalid.")


def verify_member(archive: tarfile.TarFile, members, metadata):
    if not isinstance(metadata, dict):
        raise BackupFormatError("Backup manifest entry is invalid.")
    name = metadata.get("file")
    path = safe_member_name(name)
    member = members.get(path.as_posix())
    if not member or not member.isfile():
        raise BackupFormatError("A file referenced by the manifest is missing.")
    expected_size = metadata.get("bytes")
    expected_hash = metadata.get("sha256")
    if isinstance(expected_size, bool) or not isinstance(expected_size, int) or expected_size < 0 or member.size != expected_size:
        raise BackupFormatError("Backup file size does not match the manifest.")
    if not isinstance(expected_hash, str) or len(expected_hash) != 64:
        raise BackupFormatError("Backup checksum is missing or invalid.")
    import hashlib
    stream = archive.extractfile(member)
    digest = hashlib.sha256()
    if stream is None:
        raise BackupFormatError("Backup member cannot be read.")
    with stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    if digest.hexdigest() != expected_hash.lower():
        raise BackupFormatError("Backup checksum verification failed.")
    return member


def select_retention_candidates(paths, *, now_timestamp, keep_days, keep_last):
    """Return old backup files outside the newest keep_last safety window."""
    if keep_days < 1 or keep_last < 1:
        raise ValueError("Retention values must be positive.")
    ordered = sorted(paths, key=lambda item: item.stat().st_mtime, reverse=True)
    protected = {item for item in ordered[:keep_last]}
    cutoff = now_timestamp - (keep_days * 86400)
    return [item for item in ordered if item not in protected and item.stat().st_mtime < cutoff]
