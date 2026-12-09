"""Domain errors. Services raise these; one handler in main.py turns them into JSON.

Keeping HTTP out of the service layer means bulk actions can catch the same errors
per task and report them, instead of the first one aborting the whole request.
"""


class DomainError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFound(DomainError):
    status_code = 404


class Forbidden(DomainError):
    status_code = 403


class Conflict(DomainError):
    """The request is well-formed but the current state doesn't allow it."""

    status_code = 409


class Invalid(DomainError):
    status_code = 422
