# Corporate AI SDK

Thin Python client for the corporate AI platform behind the Banking Contract Explainer and Process Navigator. Consumers such as the banking API will use it to call the platform.

Today it is an empty package with a version and a `hello()` function that proves it is installed and working.

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

Installing, trying, testing, and checking the package need no cloud account, Node, or paid service.

## Setup

From the repository root:

```bash
uv sync
```

This creates `.venv/` and installs the package and the locked development tools from `uv.lock`. The package is installed in editable mode, so code changes apply without reinstalling.

## Try it

```bash
uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"
```

It prints:

```text
Hello from corporate-ai-sdk 0.1.0
```

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

Each command exits with code 0 when the code is clean and the tests pass. The tests need no network.
