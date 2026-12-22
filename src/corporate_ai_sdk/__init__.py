from importlib.metadata import version

from corporate_ai_sdk.client import HealthStatus, PlatformClient
from corporate_ai_sdk.exceptions import (
    PlatformConnectionError,
    PlatformError,
    PlatformResponseError,
    PlatformTimeoutError,
)

__all__ = [
    "HealthStatus",
    "PlatformClient",
    "PlatformConnectionError",
    "PlatformError",
    "PlatformResponseError",
    "PlatformTimeoutError",
    "__version__",
    "hello",
]

__version__ = version("corporate-ai-sdk")


def hello() -> str:
    return f"Hello from corporate-ai-sdk {__version__}"
