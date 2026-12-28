# Corporate AI SDK

[![CI](https://github.com/Mangamicker/corporate-ai-sdk/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Mangamicker/corporate-ai-sdk/actions/workflows/ci.yml)

Thin Python client for the corporate AI platform behind the Banking Contract Explainer and Process Navigator. Consumers such as the banking API will use it to call the platform.

Today it can check the platform's health, and it has a `hello()` function that proves it is installed and working.

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- [Terraform](https://developer.hashicorp.com/terraform) 1.17 or a later 1.x, only for the infrastructure checks: `brew tap hashicorp/tap && brew install hashicorp/tap/terraform`

Installing, trying, testing, and checking the package and its infrastructure need no cloud account, Node, or paid service. Changing the package registry needs AWS CLI 2.32 or later and access to the AWS account (see "Package registry").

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
Hello from corporate-ai-sdk 0.2.1
```

## Check the platform

Start the platform on your machine, from `../corporate-ai-platform`, as its README describes:

```bash
uv run uvicorn api.main:app --port 8001
```

Then, from this repository:

```python
from corporate_ai_sdk import PlatformClient, PlatformError

client = PlatformClient("http://127.0.0.1:8001")
try:
    print(client.health())
except PlatformError as error:
    print(f"The platform is not healthy: {error}")
```

It prints `HealthStatus(status='ok')`. Every failure raises a `PlatformError`:

- `PlatformConnectionError`: nothing answers at the address, for example because the platform is not running.
- `PlatformTimeoutError`: no answer within the timeout, 5 seconds unless you pass `timeout=`.
- `PlatformResponseError`: the platform answered with another status or an unexpected body. Its `status_code` holds the status.

An address that is not `http` or `https` raises `ValueError` when the client is created. Calls to the platform in AWS need signed requests and are not supported yet.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
terraform fmt -check -recursive -diff infrastructure/terraform
terraform -chdir=infrastructure/terraform init -backend=false -input=false -lockfile=readonly
terraform -chdir=infrastructure/terraform validate
```

Each command exits with code 0 when the code is clean and the tests pass. The tests need no network, and the Terraform checks need no AWS credentials. In a copy already initialized against the AWS state store, the offline init needs an AWS session; validate still works without one.

## Package registry

The SDK has a private AWS CodeArtifact registry: the domain `corporate-ai` with `corporate-ai-sdk-dev` for dev versions and `corporate-ai-sdk-release` for releases. Neither is connected to PyPI, so each holds only what is published to it. Two roles, one per repository, let the CI pipeline publish: dev versions from branches, and releases only from `main`. Neither can delete a version.

`infrastructure/terraform/` defines the registry and the roles. Plan and apply run only from the Mac, signed in with `aws login --profile aws-tech-learn`:

```bash
export AWS_PROFILE=aws-tech-learn
terraform -chdir=infrastructure/terraform init -input=false -lockfile=readonly -backend-config="bucket=corporate-ai-platform-tfstate-$(aws sts get-caller-identity --query Account --output text)"
terraform -chdir=infrastructure/terraform plan
```

The plan prints `No changes.` when AWS matches the code.

Registry addresses contain the AWS account ID, and tokens are credentials: neither goes into Git, a spec, or a log. Tokens come from `aws codeartifact get-authorization-token --domain corporate-ai --duration-seconds 0 --query authorizationToken --output text`, with the username `aws`, and reach uv only through environment variables in a subshell, `UV_PUBLISH_PASSWORD` to publish and `UV_INDEX_CORPORATE_AI_PASSWORD` to install.

### Dev versions

Every push to a branch other than `main` publishes a dev version of the SDK once its checks pass. The version is the one in `pyproject.toml` plus `.dev` and the pipeline's run number, such as `0.1.1.dev25`, so each push gets its own version and a later push sorts higher. A branch publishes only once it has raised the version (see "Releases"). Only the wheel is published. Pull requests publish nothing. The run's summary, on its page in the Actions tab, shows the version and the commit it was built from.

To try a dev version, create a throwaway project with `mktemp -d`, outside this repository, whose `pyproject.toml` depends on `corporate-ai-sdk==<dev version>` and pins it to the index `corporate-ai`, the dev repository's address plus `simple/`, with `explicit = true` and `authenticate = "always"`. `AGENTS.md` has the full file. Then, signed in:

```bash
( export UV_INDEX_CORPORATE_AI_USERNAME=aws UV_INDEX_CORPORATE_AI_PASSWORD="$(aws codeartifact get-authorization-token --domain corporate-ai --duration-seconds 0 --query authorizationToken --output text)"
  uv lock --no-cache && uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())" )
```

It prints `Hello from corporate-ai-sdk <dev version>`. Only the SDK comes from the registry; every other package comes from PyPI. Without a token, or when the version is not in the registry, uv fails and never looks for the SDK on PyPI. Delete the throwaway project afterwards.

Dev versions are not cleaned up automatically. To delete an old one:

```bash
aws codeartifact delete-package-versions --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --versions <dev version>
```

### Releases

Every merge to `main` publishes a release to `corporate-ai-sdk-release`, with the plain version in `pyproject.toml`, such as `0.1.1`. So every pull request raises the version above the one on `main`, even one that changes only documentation:

```bash
uv version <higher version>
```

The checks reject a pull request whose version is not higher, so it cannot merge. After the merge, the run's summary on `main` shows the release and its commit. A release is never replaced or deleted by the pipeline, and re-running the run leaves it as it was.

To try a release, follow the dev version steps with `corporate-ai-sdk==<release>` and the release repository's address.

Consumers kept in Git, such as `banking-api`, pin only releases, and never write the registry's address in their files. They download the release's wheel with the AWS CLI, signed in, into a folder Git ignores, and install that file; their lock file holds only its path and hash. [ADR 0002](docs/adr/0002-consumers-install-a-downloaded-release.md) has the command and the reasons.

## Continuous integration

GitHub Actions runs the checks on every pull request into `main` and every push to any branch: the four Python checks, then it builds the wheel, checks that it holds only the package, and runs the tests against the installed wheel, then the three Terraform checks. A failing check fails the run and names the step, and for tests the failing test. Every run first checks that the version is higher than the one on `main`. On pushes to other branches, a second job signs in to AWS without stored keys and publishes the tested wheel as a dev version; on pushes to `main`, a third job publishes it as a release.

Changes reach `main` only through a pull request whose checks passed, on a branch that is up to date with `main`. Nobody can push to `main` directly, force push to it, or delete it, the repository owner included, and pull requests are merged by squash. No approving review is needed.

See the results in the pull request's Checks tab, next to each commit on `main`, in the [Actions tab](https://github.com/Mangamicker/corporate-ai-sdk/actions/workflows/ci.yml), or in the badge at the top of this README. If the checks pass on your machine, they pass in CI.

## Architecture decisions

- [0001. SDK package registry and access model](docs/adr/0001-sdk-package-registry.md): the SDK is published to a private AWS CodeArtifact registry, with dev versions and releases in separate repositories. Consumers install only the SDK from it and everything else from PyPI. Branch pushes publish dev versions, and merges to `main` publish releases.
- [0002. Consumers install a downloaded release](docs/adr/0002-consumers-install-a-downloaded-release.md): consumers download the release's wheel and pin that file, so the registry's address and the AWS account ID never enter their Git. Replaces how ADR 0001 had consumers install.
- [Options compared](docs/adr/comparison.md): CodeArtifact, Azure Artifacts, a local wheel, a Git tag, public PyPI, and GitHub Packages, with costs and sources.
