import json
from dataclasses import dataclass
from http.client import HTTPException
from importlib.metadata import version
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from corporate_ai_sdk.exceptions import (
    PlatformConnectionError,
    PlatformResponseError,
    PlatformTimeoutError,
)

_USER_AGENT = f"corporate-ai-sdk/{version('corporate-ai-sdk')}"


@dataclass(frozen=True)
class HealthStatus:
    status: Literal["ok"]


class PlatformClient:
    def __init__(self, base_url: str, *, timeout: float = 5.0) -> None:
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError(
                f"base_url must be an http or https address, not {base_url!r}."
            )
        if timeout <= 0:
            raise ValueError(f"timeout must be above 0 seconds, not {timeout}.")
        self._base_url = base_url.removesuffix("/")
        self._timeout = timeout

    def health(self) -> HealthStatus:
        url = f"{self._base_url}/health"
        status, body = self._get(url)
        if status != 200:
            raise PlatformResponseError(
                f"GET {url} answered {status}, not 200.", status
            )
        try:
            payload = json.loads(body)
        except ValueError as error:
            raise PlatformResponseError(
                f"GET {url} answered 200 with a body that is not JSON.", status
            ) from error
        match payload:
            case {"status": "ok"}:
                return HealthStatus(status="ok")
            case _:
                raise PlatformResponseError(
                    f'GET {url} answered 200 without "status": "ok".', status
                )

    def _get(self, url: str) -> tuple[int, bytes]:
        request = Request(
            url, headers={"Accept": "application/json", "User-Agent": _USER_AGENT}
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                return response.status, response.read()
        except HTTPError as error:
            error.close()
            return error.code, b""
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise PlatformTimeoutError(
                    f"GET {url} did not connect within {self._timeout} seconds."
                ) from error
            raise PlatformConnectionError(
                f"GET {url} could not reach the platform: {error.reason}."
            ) from error
        except TimeoutError as error:
            raise PlatformTimeoutError(
                f"GET {url} did not answer within {self._timeout} seconds."
            ) from error
        except (OSError, HTTPException) as error:
            raise PlatformConnectionError(
                f"GET {url} got no valid HTTP answer: {error}."
            ) from error
