import socket
import threading
import time
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version

import pytest

from corporate_ai_sdk import (
    HealthStatus,
    PlatformClient,
    PlatformConnectionError,
    PlatformError,
    PlatformResponseError,
    PlatformTimeoutError,
)


@dataclass
class StandInPlatform:
    url: str = ""
    status: int = 200
    body: bytes = b'{"status":"ok"}'
    delay: float = 0.0
    paths: list[str] = field(default_factory=list[str])
    user_agents: list[str | None] = field(default_factory=list[str | None])


@pytest.fixture
def platform() -> Iterator[StandInPlatform]:
    stand_in = StandInPlatform()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            stand_in.paths.append(self.path)
            stand_in.user_agents.append(self.headers.get("User-Agent"))
            time.sleep(stand_in.delay)
            # The client may have given up already, so writing can fail.
            with suppress(OSError):
                self.send_response(stand_in.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(stand_in.body)))
                self.end_headers()
                self.wfile.write(stand_in.body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    )
    thread.start()
    stand_in.url = f"http://127.0.0.1:{server.server_port}"
    yield stand_in
    server.shutdown()
    server.server_close()
    thread.join()


def closed_port_url() -> str:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def test_health_returns_ok_status(platform: StandInPlatform) -> None:
    assert PlatformClient(platform.url).health() == HealthStatus(status="ok")
    assert platform.paths == ["/health"]


def test_health_keeps_path_prefix_and_drops_trailing_slash(
    platform: StandInPlatform,
) -> None:
    PlatformClient(f"{platform.url}/prod/").health()

    assert platform.paths == ["/prod/health"]


def test_health_sends_installed_version_as_user_agent(
    platform: StandInPlatform,
) -> None:
    PlatformClient(platform.url).health()

    assert platform.user_agents == [f"corporate-ai-sdk/{version('corporate-ai-sdk')}"]


def test_health_accepts_extra_fields(platform: StandInPlatform) -> None:
    platform.body = b'{"status":"ok","region":"local"}'

    assert PlatformClient(platform.url).health() == HealthStatus(status="ok")


def test_closed_port_raises_connection_error() -> None:
    with pytest.raises(PlatformConnectionError) as raised:
        PlatformClient(closed_port_url()).health()

    assert isinstance(raised.value, PlatformError)
    assert "/health" in str(raised.value)


def test_slow_platform_raises_timeout_error(platform: StandInPlatform) -> None:
    platform.delay = 0.5

    with pytest.raises(PlatformTimeoutError) as raised:
        PlatformClient(platform.url, timeout=0.1).health()

    assert isinstance(raised.value, PlatformError)


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (500, b'{"detail":"Internal Server Error"}'),
        (404, b'{"detail":"Not Found"}'),
        (204, b""),
        (200, b"not json"),
        (200, b"\xff\xfe"),
        (200, b'["ok"]'),
        (200, b'{"status":"down"}'),
    ],
)
def test_unexpected_answer_raises_response_error(
    platform: StandInPlatform, status: int, body: bytes
) -> None:
    platform.status = status
    platform.body = body

    with pytest.raises(PlatformResponseError) as raised:
        PlatformClient(platform.url).health()

    assert raised.value.status_code == status
    assert str(status) in str(raised.value)
    assert isinstance(raised.value, PlatformError)


def test_response_error_leaves_body_out_of_message(platform: StandInPlatform) -> None:
    platform.status = 500
    platform.body = b'{"detail":"stand-in-secret"}'

    with pytest.raises(PlatformResponseError) as raised:
        PlatformClient(platform.url).health()

    assert "stand-in-secret" not in str(raised.value)


@pytest.mark.parametrize(
    "base_url", ["ftp://host", "127.0.0.1:8001", "", "http://", "http:///health"]
)
def test_invalid_base_url_raises_value_error(base_url: str) -> None:
    with pytest.raises(ValueError, match="base_url"):
        PlatformClient(base_url)


@pytest.mark.parametrize("timeout", [0, -1.0])
def test_timeout_not_above_zero_raises_value_error(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout"):
        PlatformClient("http://127.0.0.1:8001", timeout=timeout)
