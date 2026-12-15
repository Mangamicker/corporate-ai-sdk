# AGENTS.md

Instructions for `corporate-ai-sdk`. Rules shared by every repository live in the workspace `AGENTS.md`; this file covers only this repository.

## Responsibility

The thin Python client that consumers, such as `banking-api`, use to call the corporate AI platform: schemas, authentication, errors, and tracing. Policies are enforced by the platform, never only in the SDK. It holds no business logic and knows nothing about banking.

Owned artifacts: the `corporate-ai-sdk` Python package and its public API. It is published as a package, never deployed as a service.

## Current folders

```text
corporate-ai-sdk/
  .cursor/specs/      Specs for this repository
  .github/workflows/ci.yml   CI workflow: lint, format, type check, and tests on pull requests and pushes to `main`
  docs/adr/           Architecture decision records
    0001-sdk-package-registry.md   Accepted: CodeArtifact, dev and release repositories, access model, $1.00 ceiling
    comparison.md     The registry options compared, account check, and sources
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

## Continuous integration

`.github/workflows/ci.yml` (workflow `CI`) runs on every pull request into `main` and every push to `main`, with no path filters, on `ubuntu-24.04`. Its one job, `checks`, installs with `uv sync --locked` and then runs Lint, Format, Type check, and Test as separate steps, with the commands in the Commands table. The first failing step fails the job and later steps show as skipped. `--locked` fails the run when `uv.lock` does not match `pyproject.toml`.

Results show in the pull request's Checks tab and merge box, as the commit status on `main`, in the repository's Actions tab, and in the README badge. From the terminal: `gh run list --workflow ci.yml` and `gh run view <run-id> --log-failed`. Opening a pull request that changes `.github/workflows/` with `gh` needs the `workflow` token scope (`gh auth refresh -h github.com -s workflow`).

## Changing main

The repository ruleset `main` protects the default branch, with no bypass, for the owner too:

- Changes reach `main` only through a pull request, merged by squash, with no approving review required.
- The `checks` job from GitHub Actions must pass, on a branch that is up to date with `main`.
- Direct pushes, force pushes, and deleting `main` are rejected.

The flow for every change:

```bash
git switch -c <branch>
# commit with the create-commit skill
git push -u origin <branch>
gh pr create --fill
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull --ff-only
```

A pull request that falls behind `main` must be updated (`gh pr update-branch`) and pass `checks` again before it merges. Read the ruleset with `gh api repos/Mangamicker/corporate-ai-sdk/rulesets`; its settings are recorded in spec 00002. If GitHub Actions is down nothing merges; the only escape hatch is setting the ruleset's enforcement to `disabled`, and turning it back on afterwards.

## Contracts

- Owns the public API of `corporate_ai_sdk`, the names in `__all__`:
  - `__version__: str`: the installed distribution's version, read from package metadata.
  - `hello() -> str`: returns `Hello from corporate-ai-sdk <version>`. Later increments call it to prove that a published version installs and works, so keep it.
- Change the public API only in a backward-compatible way or under a new major version.
- Will consume the platform OpenAPI, owned by `corporate-ai-platform`, from roadmap 01B.02.
- Will publish to the private registry decided in [ADR 0001](docs/adr/0001-sdk-package-registry.md): AWS CodeArtifact in `us-east-2`, dev versions in one repository and releases in another. Nothing is created or published yet; 01B.11 creates the registry, 01B.12 publishes dev versions, and 01B.13 publishes releases.

## Repository rules

- No business logic and no banking-specific code. Banking workflows, tools, and calculations live in `banking-api`; the engine lives in `corporate-ai-platform`.
- Never deployed as a service. Consumers install the package.
- `requires-python = ">=3.12"`, with no upper bound, so consumers on a newer Python can install it. Development and tests use 3.12.
- The version lives only in `version` in `pyproject.toml`. Never write it anywhere else in the code; `__version__` reads it from package metadata.
- Keep `dependencies` as small as the public API needs; today it is empty. Add dependencies with `uv add` (or `uv add --dev`) so `pyproject.toml` and `uv.lock` change together.
- Pyright runs in `strict` mode over `src/` and `tests/`. Ruff targets `py312`. Keep `py.typed` in the package.
- Every behavior change adds or updates a test under `tests/`. Tests compare against the installed version, never a literal version, so raising the version does not break them.
- Pyright is installed as `pyright[nodejs]`, which bundles Node, so type checking works offline.
- CI steps run exactly the commands in the Commands table. When a command changes there, change `ci.yml` in the same commit.
- The `uv` version is the same locally and in `version` in `ci.yml`'s Set up uv step, `0.13.1` today. Update both together.
- `ci.yml` keeps `permissions: contents: read`, uses no secrets, triggers on `pull_request` (never `pull_request_target`), and pins every third-party action to a full commit SHA with the version as a comment.
- Never add path filters to `ci.yml` or rename the `checks` job: the ruleset requires a check named `checks`, and a pull request where it does not run can never merge.
- No secrets, tokens, or real data in Git.
- Registry rules from ADR 0001: only a push to `main` publishes a release, and a push to any branch publishes only a dev version. No pipeline role may delete a version or change origin controls. The repositories get no external connection to PyPI. Registry tokens reach uv only through environment variables. Any other paid resource, or a registry cost above $1.00 a month, needs a new approval.
- No account ID, ARN, or token in records, specs, or logs. The account ID is allowed only in consumers' registry configuration, their `pyproject.toml` and `uv.lock`.

## Specs

```text
.cursor/specs/
  00001-sdk-bootstrap/spec.md   AI-00022, roadmap 01B.01
  00002-ci-checks/spec.md       AI-00023, roadmap 01B.09
  00003-package-registry-cost-comparison/spec.md   AI-00024, roadmap 01B.10
```
