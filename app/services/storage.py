"""File storage for story images. Local disk today; the small interface
(save/delete) makes swapping in S3/GCS later a contained change."""
import re
import uuid
from pathlib import Path
from typing import Protocol

# Only filenames WE generate are ever touched, which rules out path traversal.
_SAFE_NAME = re.compile(r"^[a-f0-9]{32}\.(jpg|png|webp)$")


class ImageStorage(Protocol):
    """Storage adapter contract; business services do not depend on a vendor."""

    def save(self, data: bytes, extension: str) -> str: ...

    def delete(self, filename: str | None) -> None: ...


class LocalImageStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, extension: str) -> str:
        filename = f"{uuid.uuid4().hex}.{extension}"
        (self.root / filename).write_bytes(data)
        return filename

    def delete(self, filename: str | None) -> None:
        if not filename or not _SAFE_NAME.match(filename):
            return
        (self.root / filename).unlink(missing_ok=True)
