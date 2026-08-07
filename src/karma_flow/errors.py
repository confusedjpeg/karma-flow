from __future__ import annotations


class KarmaError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class NotFoundError(KarmaError):
    def __init__(self, message: str) -> None:
        super().__init__("not_found", message)


class InvalidInputError(KarmaError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_input", message)
