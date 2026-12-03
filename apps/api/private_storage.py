"""Private, non-public storage for assignment submissions."""
from __future__ import annotations

import hashlib
import io
import os
import re
import unicodedata
import zipfile
from pathlib import Path
from uuid import uuid4

MAX_UPLOAD_BYTES = 10 * 1024 * 1024

_ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
}


def validate_assignment_file(filename: str, data: bytes) -> tuple[str, str, str, str]:
    safe_name = unicodedata.normalize("NFKC", Path(filename.replace("\\", "/")).name)
    safe_name = "".join(ch for ch in safe_name if ch.isprintable() and ch not in "/\\")
    safe_name = safe_name.strip()[:255]
    if not safe_name:
        raise ValueError("A valid filename is required")
    extension = Path(safe_name).suffix.lower()
    if extension not in _ALLOWED:
        raise ValueError("Allowed file types: PDF, DOCX, XLSX, PPTX, PNG, JPG and TXT")
    if not data:
        raise ValueError("The uploaded file is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Maximum assignment file size is 10 MB")
    valid = False
    if extension == ".pdf":
        valid = data.startswith(b"%PDF-")
    elif extension == ".png":
        valid = data.startswith(b"\x89PNG\r\n\x1a\n")
    elif extension in {".jpg", ".jpeg"}:
        valid = data.startswith(b"\xff\xd8\xff")
    elif extension == ".txt":
        try:
            decoded = data.decode("utf-8")
            valid = "\x00" not in decoded
        except UnicodeDecodeError:
            valid = False
    else:
        required = {
            ".docx": "word/document.xml",
            ".xlsx": "xl/workbook.xml",
            ".pptx": "ppt/presentation.xml",
        }[extension]
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = archive.namelist()
                total_uncompressed = sum(info.file_size for info in archive.infolist())
                valid = required in names and len(names) <= 1000 and total_uncompressed <= 25 * 1024 * 1024
        except (zipfile.BadZipFile, OSError):
            valid = False
    if not valid:
        raise ValueError("File content does not match its extension or is invalid")
    return safe_name, extension, _ALLOWED[extension], hashlib.sha256(data).hexdigest()


def _storage_root() -> Path:
    return Path(os.getenv("EDUONE_PRIVATE_STORAGE_DIR", "./private_uploads")).resolve()


def store_private_file(institution_id: str, extension: str, data: bytes) -> str:
    tenant = re.sub(r"[^A-Za-z0-9_-]", "", institution_id)
    if not tenant:
        raise ValueError("Invalid institution storage scope")
    storage_key = f"{tenant}/{uuid4().hex}{extension}"
    root = _storage_root()
    destination = (root / storage_key).resolve()
    if root not in destination.parents:
        raise ValueError("Invalid storage path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return storage_key


def resolve_private_file(storage_key: str) -> Path:
    root = _storage_root()
    path = (root / storage_key).resolve()
    if root not in path.parents or not path.is_file():
        raise FileNotFoundError(storage_key)
    return path


def delete_private_file(storage_key: str) -> None:
    try:
        resolve_private_file(storage_key).unlink(missing_ok=True)
    except (FileNotFoundError, OSError):
        return
