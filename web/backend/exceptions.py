"""
exceptions.py — 共享异常类

提供统一的 HTTP 错误异常，支持 machine-readable error codes。
"""
class HTTPError(Exception):
    """HTTP 错误异常，由路由处理函数抛出

    Attributes:
        message: 人类可读的错误描述
        status: HTTP 状态码
        code: 机器可读的错误码 (如 TAG_NOT_FOUND, MISSING_FIELD)
        detail: 可选的结构化详情
    """

    def __init__(self, message: str, status: int = 400,
                 code: str = "", detail: dict = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code or self._default_code(status)
        self.detail = detail or {}

    @staticmethod
    def _default_code(status: int) -> str:
        if status == 400:
            return "BAD_REQUEST"
        elif status == 401:
            return "UNAUTHORIZED"
        elif status == 403:
            return "FORBIDDEN"
        elif status == 404:
            return "NOT_FOUND"
        elif status == 409:
            return "CONFLICT"
        elif status == 422:
            return "VALIDATION_ERROR"
        elif status == 429:
            return "TOO_MANY_REQUESTS"
        elif status == 500:
            return "INTERNAL_ERROR"
        elif status == 504:
            return "TIMEOUT"
        return "UNKNOWN"

