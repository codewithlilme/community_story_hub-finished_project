"""Secure image validation.

We never trust the client's filename or Content-Type. Instead we:
  1. check the file's magic bytes against an allow-list,
  2. let Pillow parse and verify the file (rejects truncated/corrupt/polyglot data),
  3. cap pixel dimensions (decompression-bomb protection),
  4. re-encode the image, which strips EXIF (e.g. GPS location) and any appended payload.
"""
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.exceptions import InvalidImageError, UnsupportedImageError

# Pillow format name -> (content type, file extension)
ALLOWED_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


@dataclass(frozen=True)
class ProcessedImage:
    data: bytes
    extension: str
    content_type: str


def sniff_format(data: bytes) -> str | None:
    """Identify the format from magic bytes only."""
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def validate_and_sanitize_image(data: bytes, *, max_pixels: int) -> ProcessedImage:
    sniffed = sniff_format(data)
    if sniffed is None:
        raise UnsupportedImageError("Unsupported image type. Allowed formats: JPEG, PNG, WebP.")

    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format != sniffed:
                raise InvalidImageError("Image content does not match its format.")
            width, height = probe.size
            if width * height > max_pixels:
                raise InvalidImageError("Image dimensions are too large.")
            probe.verify()  # structural integrity check (invalidates `probe`)

        with Image.open(io.BytesIO(data)) as img:
            img.load()
            fmt = img.format
            img = ImageOps.exif_transpose(img)  # bake in orientation before stripping EXIF
            out = io.BytesIO()
            if fmt == "JPEG":
                img.convert("RGB").save(out, "JPEG", quality=90, optimize=True)
            elif fmt == "PNG":
                img.save(out, "PNG", optimize=True)
            else:
                img.save(out, "WEBP", quality=90)
    except (InvalidImageError, UnsupportedImageError):
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise InvalidImageError("The uploaded file is corrupt or not a valid image.") from exc

    content_type, extension = ALLOWED_FORMATS[fmt]
    return ProcessedImage(data=out.getvalue(), extension=extension, content_type=content_type)
