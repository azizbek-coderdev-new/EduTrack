"""Validate names, sizes and basic file structure for uploaded learning materials.

Pillow verifies image structure and Python standard-library modules inspect
text and Office ZIP containers. These checks are a first-line format check,
not malware scanning or content sanitization; public deployments should add
quarantine and antivirus scanning.
"""

from pathlib import Path
import warnings
import zipfile

from PIL import Image, UnidentifiedImageError

MAX_UPLOAD_SIZE = 10 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 2000
MAX_ARCHIVE_UNCOMPRESSED_SIZE = 100 * 1024 * 1024
MAX_ARCHIVE_COMPRESSION_RATIO = 200
ALLOWED_UPLOADS = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".txt", ".zip",
    ".png", ".jpg", ".jpeg",
}


def ensure_upload(upload):
    """Return a localized validation error, or ``None`` for an accepted file."""
    if not upload:
        return None

    try:
        size = int(upload.size)
        filename = str(upload.name)
    except (AttributeError, TypeError, ValueError):
        return "Fayl ma'lumotlarini tekshirib bo‘lmadi."

    if size <= 0:
        return "Bo‘sh fayl yuklab bo‘lmaydi."
    if size > MAX_UPLOAD_SIZE:
        return "Fayl hajmi 10 MB dan oshmasligi kerak."

    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_UPLOADS:
        return "Bu fayl turi qo‘llab-quvvatlanmaydi."

    try:
        upload.seek(0)
        header = upload.read(16)
        upload.seek(0)
    except (AttributeError, OSError):
        return "Fayl tarkibini tekshirib bo‘lmadi."

    if suffix == ".pdf":
        valid = header.startswith(b"%PDF-")
    elif suffix in {".doc", ".ppt"}:
        valid = header.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    elif suffix in {".zip", ".docx", ".pptx"}:
        try:
            with zipfile.ZipFile(upload) as archive:
                entries = archive.infolist()
                names = {entry.filename for entry in entries}
                total_uncompressed = sum(entry.file_size for entry in entries)
                archive_within_limits = (
                    len(entries) <= MAX_ARCHIVE_ENTRIES
                    and total_uncompressed <= MAX_ARCHIVE_UNCOMPRESSED_SIZE
                    and all(
                        entry.file_size == 0
                        or entry.file_size / max(entry.compress_size, 1) <= MAX_ARCHIVE_COMPRESSION_RATIO
                        for entry in entries
                    )
                )
            if suffix == ".docx":
                valid = archive_within_limits and "[Content_Types].xml" in names and "word/document.xml" in names
            elif suffix == ".pptx":
                valid = archive_within_limits and "[Content_Types].xml" in names and "ppt/presentation.xml" in names
            else:
                valid = archive_within_limits
        except (OSError, ValueError, EOFError, zipfile.BadZipFile, zipfile.LargeZipFile):
            valid = False
        finally:
            upload.seek(0)
    elif suffix in {".jpg", ".jpeg", ".png"}:
        expected_format = "PNG" if suffix == ".png" else "JPEG"
        expected_signature = b"\x89PNG\r\n\x1a\n" if expected_format == "PNG" else b"\xff\xd8\xff"
        try:
            upload.seek(0)
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(upload) as image:
                    valid = (
                        image.format == expected_format
                        and header.startswith(expected_signature)
                        and image.width > 0
                        and image.height > 0
                        and image.width * image.height <= 40_000_000
                    )
                    if valid:
                        image.verify()
        except (OSError, ValueError, SyntaxError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            valid = False
        finally:
            upload.seek(0)
    elif suffix == ".txt":
        # Decode common text encodings instead of rejecting all NUL bytes:
        # UTF-16 uses zero bytes as part of normal character encoding.
        try:
            upload.seek(0)
            raw_text = upload.read(MAX_UPLOAD_SIZE + 1)
            if raw_text.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
                text = raw_text.decode("utf-32", errors="strict")
            elif raw_text.startswith((b"\xff\xfe", b"\xfe\xff")):
                text = raw_text.decode("utf-16", errors="strict")
            elif raw_text.startswith(b"\xef\xbb\xbf"):
                text = raw_text.decode("utf-8-sig", errors="strict")
            else:
                try:
                    text = raw_text.decode("utf-8", errors="strict")
                except UnicodeDecodeError:
                    text = raw_text.decode("cp1251", errors="strict")
            disallowed_controls = any(
                ord(char) < 32 and char not in "\t\n\r\f"
                for char in text
            )
            valid = len(raw_text) <= MAX_UPLOAD_SIZE and not disallowed_controls
        except (UnicodeDecodeError, LookupError):
            valid = False
        finally:
            upload.seek(0)
    else:
        valid = False

    if not valid:
        return "Fayl kengaytmasi uning haqiqiy tarkibiga mos kelmaydi yoki fayl buzilgan."
    return None


def validate_learning_upload(upload):
    """Django model/form validator backed by the shared upload checks."""
    from django.core.exceptions import ValidationError

    message = ensure_upload(upload)
    if message:
        raise ValidationError(message, code="invalid_learning_file")
