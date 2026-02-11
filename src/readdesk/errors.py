class AppError(Exception):
    status = 400
    code = "invalid_request"


class NotFound(AppError):
    status = 404
    code = "not_found"


class Conflict(AppError):
    status = 409
    code = "conflict"


class FetchError(AppError):
    status = 502
    code = "feed_fetch_failed"
