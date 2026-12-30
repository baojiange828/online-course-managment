from typing import Any


class ErrorCode:
    PARAM_INVALID = 40001
    FILE_INVALID = 40002
    UNAUTHORIZED = 40101
    FORBIDDEN = 40301
    NOT_FOUND = 40401
    HOMEWORK_DEADLINE_PASSED = 40901
    QUIZ_MAX_ATTEMPTS = 40902
    ENROLLMENT_DUPLICATE = 40903
    SUBMISSION_STATE_INVALID = 40904
    ACCOUNT_ALREADY_LOGGED_IN = 40905
    AI_SERVICE_UNAVAILABLE = 50301


ERROR_HTTP_STATUS: dict[int, int] = {
    ErrorCode.PARAM_INVALID: 400,
    ErrorCode.FILE_INVALID: 400,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.HOMEWORK_DEADLINE_PASSED: 409,
    ErrorCode.QUIZ_MAX_ATTEMPTS: 409,
    ErrorCode.ENROLLMENT_DUPLICATE: 409,
    ErrorCode.SUBMISSION_STATE_INVALID: 409,
    ErrorCode.ACCOUNT_ALREADY_LOGGED_IN: 409,
    ErrorCode.AI_SERVICE_UNAVAILABLE: 503,
}


class AppException(Exception):
    def __init__(
        self,
        code: int,
        message: str,
        status_code: int | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code or ERROR_HTTP_STATUS.get(code, 400)
        self.data = data
