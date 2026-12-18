"""Pure-Python file upload, magic-byte, filename, and safe ZIP extraction validators."""

import hashlib
import io
import os
import re
import zipfile
from dataclasses import dataclass
from typing import List, Tuple

from app.core.exceptions import ValidationError

ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx", ".xlsx", ".csv", ".txt", ".zip"})

MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".docx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".xlsx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".zip": (b"PK\x03\x04", b"PK\x05\x06"),
}

MAX_ZIP_FILES = 50
MAX_ZIP_UNCOMPRESSED_BYTES = 250 * 1024 * 1024  # 250 MB


@dataclass(frozen=True)
class ExtractedUploadFile:
    filename: str
    extension: str
    data: bytes
    sha256_hash: str


def sanitize_filename(filename: str) -> str:
    """Strip path components and unsafe characters from an uploaded filename."""
    base = os.path.basename(filename.replace("\\", "/")).strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not cleaned or cleaned in {".", ".."}:
        raise ValidationError("Uploaded filename is empty or invalid.")
    return cleaned[:180]


def validate_magic_bytes(filename: str, data: bytes, max_bytes: int) -> Tuple[str, str]:
    """Validate extension, size, and binary magic header; return (sanitized_name, ext)."""
    safe_name = sanitize_filename(filename)
    _, ext = os.path.splitext(safe_name.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}"
        )
    if len(data) == 0:
        raise ValidationError(f"Uploaded file '{safe_name}' is empty.")
    if len(data) > max_bytes:
        raise ValidationError(
            f"Uploaded file '{safe_name}' exceeds max size limit ({max_bytes} bytes)."
        )

    expected_prefixes = MAGIC_SIGNATURES.get(ext)
    if expected_prefixes is not None:
        if not any(data.startswith(prefix) for prefix in expected_prefixes):
            raise ValidationError(
                f"File '{safe_name}' contents do not match expected '{ext}' binary signature."
            )
    elif ext in {".txt", ".csv"}:
        if b"\x00" in data[:4096]:
            raise ValidationError(f"Text file '{safe_name}' contains unexpected binary null bytes.")

    return safe_name, ext


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_unpack_upload(filename: str, data: bytes, max_bytes: int) -> List[ExtractedUploadFile]:
    """Validate an uploaded file; safely unpack ZIP archives defending against Zip-Slip & Zip-Bombs."""
    safe_name, ext = validate_magic_bytes(filename, data, max_bytes)
    if ext != ".zip":
        return [
            ExtractedUploadFile(
                filename=safe_name,
                extension=ext,
                data=data,
                sha256_hash=compute_sha256(data),
            )
        ]

    extracted: List[ExtractedUploadFile] = []
    total_uncompressed = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            members = [m for m in zf.infolist() if not m.is_dir()]
            if len(members) == 0:
                raise ValidationError("Uploaded ZIP archive contains no files.")
            if len(members) > MAX_ZIP_FILES:
                raise ValidationError(
                    f"ZIP archive exceeds maximum allowed file count ({MAX_ZIP_FILES})."
                )

            for member in members:
                normalized = member.filename.replace("\\", "/")
                if normalized.startswith("/") or ".." in normalized.split("/"):
                    raise ValidationError(
                        f"Unsafe path traversal entry detected in ZIP: '{member.filename}'."
                    )
                total_uncompressed += max(0, member.file_size)
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise ValidationError(
                        "ZIP archive exceeds maximum allowed uncompressed total size."
                    )

                inner_bytes = zf.read(member)
                if len(inner_bytes) > max_bytes:
                    raise ValidationError(
                        f"ZIP entry '{member.filename}' exceeds single-file size limit."
                    )
                inner_name, inner_ext = validate_magic_bytes(member.filename, inner_bytes, max_bytes)
                if inner_ext == ".zip":
                    raise ValidationError("Nested ZIP archives are not permitted.")
                extracted.append(
                    ExtractedUploadFile(
                        filename=inner_name,
                        extension=inner_ext,
                        data=inner_bytes,
                        sha256_hash=compute_sha256(inner_bytes),
                    )
                )
    except zipfile.BadZipFile as exc:
        raise ValidationError("Uploaded ZIP archive is corrupted or invalid.") from exc

    return extracted
