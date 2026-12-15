# Corporate AI SDK

[![CI](https://github.com/Mangamicker/corporate-ai-sdk/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Mangamicker/corporate-ai-sdk/actions/workflows/ci.yml)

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

## Continuous integration

GitHub Actions runs the same four checks on every pull request into `main` and every push to `main`. A failing check fails the run and names the step, and for tests the failing test.

Changes reach `main` only through a pull request whose checks passed, on a branch that is up to date with `main`. Nobody can push to `main` directly, force push to it, or delete it, the repository owner included, and pull requests are merged by squash. No approving review is needed.

See the results in the pull request's Checks tab, next to each commit on `main`, in the [Actions tab](https://github.com/Mangamicker/corporate-ai-sdk/actions/workflows/ci.yml), or in the badge at the top of this README. If the four checks pass on your machine, they pass in CI.

## Architecture decisions

- [0001. SDK package registry and access model](docs/adr/0001-sdk-package-registry.md): the SDK will be published to a private AWS CodeArtifact registry, with dev versions and releases in separate repositories. Consumers install only the SDK from it and everything else from PyPI. Nothing is published yet.
- [Options compared](docs/adr/comparison.md): CodeArtifact, Azure Artifacts, a local wheel, a Git tag, public PyPI, and GitHub Packages, with costs and sources.
