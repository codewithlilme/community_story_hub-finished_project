from fastapi import UploadFile

from app.core.exceptions import InvalidImageError, PayloadTooLargeError


async def read_upload_limited(upload: UploadFile, max_bytes: int, chunk_size: int = 64 * 1024) -> bytes:
    """Read an upload in chunks and abort as soon as it exceeds the size limit."""
    buffer = bytearray()
    while chunk := await upload.read(chunk_size):
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise PayloadTooLargeError(
                f"Image is too large. Maximum size is {max_bytes / (1024 * 1024):.0f} MB."
            )
    if not buffer:
        raise InvalidImageError("The uploaded file is empty.")
    return bytes(buffer)
