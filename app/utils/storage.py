"""Safe local file storage helper for employee document uploads."""

import re
import uuid
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import BusinessValidationError

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx", ".txt"}


def sanitize_filename(filename: str) -> str:
    """Strip unsafe path components and characters from an uploaded filename."""
    base_name = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    return cleaned or f"document_{uuid.uuid4().hex}"


def save_employee_document(
    employee_id: uuid.UUID, filename: str, content: bytes
) -> tuple[str, str]:
    """Validate and save an employee document to disk, returning (safe_name, relative_path)."""
    if len(content) > settings.max_upload_size_bytes:
        raise BusinessValidationError(
            f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB"
        )

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BusinessValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}"
        )

    base_dir = Path(settings.UPLOAD_DIR).resolve()
    target_dir = (base_dir / "employees" / str(employee_id)).resolve()
    if not str(target_dir).startswith(str(base_dir)):
        raise BusinessValidationError("Invalid upload path")

    target_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    target_path = target_dir / unique_name
    target_path.write_bytes(content)

    return safe_name, str(target_path.relative_to(base_dir))


def delete_stored_file(relative_path: str) -> None:
    """Remove a stored document safely if it exists within UPLOAD_DIR."""
    base_dir = Path(settings.UPLOAD_DIR).resolve()
    target_path = (base_dir / relative_path).resolve()
    if str(target_path).startswith(str(base_dir)) and target_path.is_file():
        target_path.unlink()
