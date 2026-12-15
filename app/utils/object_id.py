from bson import ObjectId

from app.core.exceptions import AppError, NotFoundError


def parse_object_id(
    value: str, *, error: type[AppError] = NotFoundError, message: str = "Resource not found."
) -> ObjectId:
    """Convert a string to ObjectId; malformed IDs become a clean domain error, never a 500."""
    if not isinstance(value, str) or len(value) != 24 or not ObjectId.is_valid(value):
        raise error(message)
    return ObjectId(value)
