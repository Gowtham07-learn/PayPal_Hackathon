from __future__ import annotations

from fastapi import HTTPException, status


class AppError(HTTPException):
    """Consistent structured API exception."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: dict | None = None,
    ) -> None:
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code,
                "message": message,
                "details": details or {},
            },
        )


def bad_request(error_code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, error_code, message, details)


def not_found(error_code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, error_code, message, details)


def unauthorized(error_code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status.HTTP_401_UNAUTHORIZED, error_code, message, details)


def forbidden(error_code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, error_code, message, details)


def conflict(error_code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, error_code, message, details)


def rate_limited(message: str = "AI endpoint rate limit exceeded. Please retry shortly.") -> AppError:
    return AppError(status.HTTP_429_TOO_MANY_REQUESTS, "RATE_LIMIT_EXCEEDED", message)


def service_unavailable(error_code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status.HTTP_503_SERVICE_UNAVAILABLE, error_code, message, details)
