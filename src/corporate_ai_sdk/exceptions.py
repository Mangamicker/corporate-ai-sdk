class PlatformError(Exception):
    """Base of every error the SDK raises when it calls the platform."""


class PlatformConnectionError(PlatformError):
    """Nothing answered with HTTP at the platform's address."""


class PlatformTimeoutError(PlatformError):
    """The platform did not connect or answer within the client's timeout."""


class PlatformResponseError(PlatformError):
    """The platform answered, but not with the expected status and body."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code
