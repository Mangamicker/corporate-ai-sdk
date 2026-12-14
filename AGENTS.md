# AGENTS.md

Instructions for `corporate-ai-sdk`. Rules shared by every repository live in the workspace `AGENTS.md`; this file covers only this repository.

## Responsibility

The thin Python client that consumers, such as `banking-api`, use to call the corporate AI platform: schemas, authentication, errors, and tracing. Policies are enforced by the platform, never only in the SDK. It holds no business logic and knows nothing about banking.

Owned artifacts: the `corporate-ai-sdk` Python package and its public API. It is published as a package, never deployed as a service.

## Current folders

```text
corporate-ai-sdk/
  .cursor/specs/      Specs for this repository
  src/corporate_ai_sdk/   The package, imported as `corporate_ai_sdk`
    __init__.py       Public API: `__version__` and `hello()`
    py.typed          Marks the package as typed (PEP 561) for consumers' type checkers
  tests/              Pytest suite
    unit/             Package tests that need no network or service
  pyproject.toml      Project metadata, version, dependencies, Ruff, Pytest, and Pyright settings
  uv.lock             Locked dependencies, committed
  .python-version     Python 3.12, for development
```

Create the other folders from section 23 of `BANKING_AI_PLATFORM_SPEC_v2.md` only when an increment needs them.

## Commands

Run from the repository root. Requires Python 3.12 and `uv`.

| Purpose | Command |
| --- | --- |
| Install | `uv sync` |
| Try it | `uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"` |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |

`uv sync` installs the package into `.venv/` in editable mode, so code changes apply without reinstalling. The try-it command prints `Hello from corporate-ai-sdk 0.1.0`. Tests need no network and exit non-zero on any failure.

## Contracts

- Owns the public API of `corporate_ai_sdk`, the names in `__all__`:
  - `__version__: str`: the installed distribution's version, read from package metadata.
  - `hello() -> str`: returns `Hello from corporate-ai-sdk <version>`. Later increments call it to prove that a published version installs and works, so keep it.
- Change the public API only in a backward-compatible way or under a new major version.
- Will consume the platform OpenAPI, owned by `corporate-ai-platform`, from roadmap 01B.02.

## Repository rules

- No business logic and no banking-specific code. Banking workflows, tools, and calculations live in `banking-api`; the engine lives in `corporate-ai-platform`.
- Never deployed as a service. Consumers install the package.
- `requires-python = ">=3.12"`, with no upper bound, so consumers on a newer Python can install it. Development and tests use 3.12.
- The version lives only in `version` in `pyproject.toml`. Never write it anywhere else in the code; `__version__` reads it from package metadata.
- Keep `dependencies` as small as the public API needs; today it is empty. Add dependencies with `uv add` (or `uv add --dev`) so `pyproject.toml` and `uv.lock` change together.
- Pyright runs in `strict` mode over `src/` and `tests/`. Ruff targets `py312`. Keep `py.typed` in the package.
- Every behavior change adds or updates a test under `tests/`. Tests compare against the installed version, never a literal version, so raising the version does not break them.
- Pyright is installed as `pyright[nodejs]`, which bundles Node, so type checking works offline.
- No secrets, tokens, or real data in Git.

## Specs

```text
.cursor/specs/
  00001-sdk-bootstrap/spec.md   AI-00022, roadmap 01B.01
```
