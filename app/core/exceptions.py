"""Domain errors. Services raise these; main.py converts them into HTTP responses,
so business logic stays independent of FastAPI."""


class AppError(Exception):
    status_code = 500
    detail = "Internal server error."

    def __init__(self, detail: str | None = None) -> None:
        if detail:
            self.detail = detail
        super().__init__(self.detail)


class BadRequestError(AppError):
    status_code = 400
    detail = "Bad request."


class UnauthorizedError(AppError):
    status_code = 401
    detail = "Not authenticated."


class ForbiddenError(AppError):
    status_code = 403
    detail = "You do not have permission to perform this action."


class NotFoundError(AppError):
    status_code = 404
    detail = "Resource not found."


class ConflictError(AppError):
    status_code = 409
    detail = "Conflict."


class PayloadTooLargeError(AppError):
    status_code = 413
    detail = "Payload too large."


class UnsupportedImageError(AppError):
    status_code = 415
    detail = "Unsupported image type."


class UnprocessableError(AppError):
    status_code = 422
    detail = "Unprocessable request."


class InvalidImageError(UnprocessableError):
    detail = "The uploaded file is not a valid image."
