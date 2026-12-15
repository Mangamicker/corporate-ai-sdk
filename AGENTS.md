# AGENTS.md

Instructions for `corporate-ai-sdk`. Rules shared by every repository live in the workspace `AGENTS.md`; this file covers only this repository.

## Responsibility

The thin Python client that consumers, such as `banking-api`, use to call the corporate AI platform: schemas, authentication, errors, and tracing. Policies are enforced by the platform, never only in the SDK. It holds no business logic and knows nothing about banking.

Owned artifacts: the `corporate-ai-sdk` Python package and its public API. It is published as a package, never deployed as a service.

## Current folders

```text
corporate-ai-sdk/
  .cursor/specs/      Specs for this repository
  .github/workflows/ci.yml   CI workflow: lint, format, type check, tests, and offline Terraform checks on pull requests and pushes to `main`
  infrastructure/terraform/   Root module for the package registry, applied only from the Mac
    codeartifact.tf   Domain `corporate-ai` (AWS-managed key) with repositories `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`: no external connection, no upstream, all three `prevent_destroy`
    github_oidc.tf    Reads the platform's GitHub OIDC provider. Roles `corporate-ai-sdk-dev-publisher` and `corporate-ai-sdk-release-publisher`, with inline policies `publish-dev-versions` and `publish-releases`
    versions.tf       Terraform `~> 1.17` and AWS provider `~> 6.75`, the platform's pins
    providers.tf      `aws` provider, region from `var.aws_region`
    variables.tf      `aws_region` input, default `us-east-2`
    backend.tf        S3 backend in the platform's state bucket, key `sdk/terraform.tfstate`, native lock; bucket given at init
    .terraform.lock.hcl   Exact AWS provider build and hashes (`darwin_arm64`, `linux_amd64`), committed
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

### Terraform

Requires Terraform `1.17` or a later 1.x (`brew tap hashicorp/tap && brew install hashicorp/tap/terraform`). Ready when `terraform version` prints it.

| Purpose | Command |
| --- | --- |
| Terraform format | `terraform fmt -check -recursive -diff infrastructure/terraform` |
| Terraform init | `terraform -chdir=infrastructure/terraform init -backend=false -input=false -lockfile=readonly` |
| Terraform validate | `terraform -chdir=infrastructure/terraform validate` |
| Refresh the lock file (after a provider change) | `terraform -chdir=infrastructure/terraform providers lock -platform=darwin_arm64 -platform=linux_amd64` |

None needs AWS credentials. One exception, as in the platform: in a working copy already initialized against the store, the offline init still contacts S3 and fails without a session, while validate keeps working. Sign in first, or delete `infrastructure/terraform/.terraform/`. Format prints each unformatted file with its diff and exits non-zero. Init fails if `.terraform.lock.hcl` does not match `versions.tf`. Validate checks neither the `provider` block nor the backend values: a wrong key or region fails only at init against the store.

### AWS sign-in, init, and plan

Plan and apply need AWS CLI `2.32` or later and the profile `aws-tech-learn`, region `us-east-2`, shared with the platform and set up as its `AGENTS.md` describes. `aws login` returns a short-lived session for `AccountFullAccessRole`; there are no access keys. Run from the repository root:

| Purpose | Command |
| --- | --- |
| Sign in | `aws login --profile aws-tech-learn`, then `export AWS_PROFILE=aws-tech-learn` |
| Check the account | `aws sts get-caller-identity --query Arn --output text \| sed -E 's/[0-9]{12}/<account-id>/g'` |
| Init against the store | `terraform -chdir=infrastructure/terraform init -input=false -lockfile=readonly -backend-config="bucket=corporate-ai-platform-tfstate-$(aws sts get-caller-identity --query Account --output text)"` |
| Plan | `terraform -chdir=infrastructure/terraform plan` |

The plan prints `No changes.` today. Plan output shows the account ID in ARNs: pipe it through `sed -E 's/[0-9]{12}/<account-id>/g'` before sharing anything. A second run while the state is locked fails with `Error acquiring the state lock`; the platform's `AGENTS.md` explains `force-unlock` and restoring a state version.

## Package registry

The registry from [ADR 0001](docs/adr/0001-sdk-package-registry.md), created by `infrastructure/terraform/`: the CodeArtifact domain `corporate-ai` in `us-east-2`, encrypted with the AWS-managed key `aws/codeartifact`, holding `corporate-ai-sdk-dev` for dev versions and `corporate-ai-sdk-release` for releases. Neither repository has an external connection or an upstream, so each holds only what is published to it. On the first publish, CodeArtifact sets the SDK's origin controls to `publish=ALLOW, upstream=BLOCK`; nothing changes them. The release repository stays empty until 01B.13. No fixed cost, $0.00 while idle.

The two publisher roles trust GitHub OIDC tokens whose `aud` is `sts.amazonaws.com`, through the provider the platform owns:

| Role | Trusted `sub` | Inline policy |
| --- | --- | --- |
| `corporate-ai-sdk-dev-publisher` | `StringLike` `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975:ref:refs/heads/*` | `publish-dev-versions`, on `corporate-ai-sdk-dev` |
| `corporate-ai-sdk-release-publisher` | `StringEquals` `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975:ref:refs/heads/main` | `publish-releases`, on `corporate-ai-sdk-release` |

Each policy allows only `codeartifact:GetAuthorizationToken` on the domain, `sts:GetServiceBearerToken` for `codeartifact.amazonaws.com`, `GetRepositoryEndpoint` and `ReadFromRepository` on its own repository, and `PublishPackageVersion` and `ListPackageVersions` on `corporate-ai-sdk` in its own repository. No pipeline assumes them yet: `ci.yml` has no `id-token: write` until 01B.12. Pull requests, tags, and environments get a different `sub`, and forks get no token. Neither role can delete, dispose, or unlist a version, change origin controls or policies, or delete a repository or the domain; only the engineer's `aws login` session can.

The steps below run from the repository root, signed in. The token is valid for the session's remaining time and lives only in the subshell's environment. Every address holds the account ID: never print it, except into a throwaway consumer's `pyproject.toml`.

| Purpose | Command |
| --- | --- |
| List repositories | `aws codeartifact list-repositories-in-domain --domain corporate-ai --query 'repositories[].name' --output text` |
| Inspect a repository | `aws codeartifact describe-repository --domain corporate-ai --repository corporate-ai-sdk-dev --query 'repository.{external:externalConnections,upstreams:upstreams}'` |
| List versions | `aws codeartifact list-package-versions --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --query 'versions[].[version,status]' --output text` |
| Origin controls | `aws codeartifact describe-package --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --query package.originConfiguration.restrictions` |
| Delete a dev version | `aws codeartifact delete-package-versions --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --versions <version>` |
| Inspect a role | `aws iam get-role --role-name corporate-ai-sdk-dev-publisher --query Role.AssumeRolePolicyDocument.Statement[0].Condition`, `aws iam get-role-policy --role-name corporate-ai-sdk-dev-publisher --policy-name publish-dev-versions --query PolicyDocument` |

Publish a dev version by hand. The version is set only for the build, and `pyproject.toml` is restored right after, so no committed file changes. `uv publish` prints the address, so its output goes through the mask:

```bash
work="$(mktemp -d)"
uv version 0.1.0.dev0 --frozen
uv build --wheel --out-dir "$work"
git restore pyproject.toml
( export UV_PUBLISH_USERNAME=aws UV_PUBLISH_PASSWORD="$(aws codeartifact get-authorization-token --domain corporate-ai --duration-seconds 0 --query authorizationToken --output text)"
  uv publish --publish-url "$(aws codeartifact get-repository-endpoint --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --query repositoryEndpoint --output text)" "$work"/*.whl 2>&1 | sed -E 's/[0-9]{12}/<account-id>/g' )
rm -rf "$work"
```

A version cannot be republished with different content (HTTP 409): delete it first, or raise it. Install it in a throwaway consumer in `mktemp -d`, outside the workspace. Its `pyproject.toml` pins the SDK to the dev repository as the comparison's Resolution shows, with the URL from `get-repository-endpoint --repository corporate-ai-sdk-dev --format pypi` plus `simple/`:

```toml
[project]
name = "registry-consumer"
version = "0.0.0"
requires-python = ">=3.12"
dependencies = ["corporate-ai-sdk==0.1.0.dev0"]

[tool.uv.sources]
corporate-ai-sdk = { index = "corporate-ai" }

[[tool.uv.index]]
name = "corporate-ai"
url = "<dev repository address>simple/"
explicit = true
authenticate = "always"
```

```bash
( export UV_INDEX_CORPORATE_AI_USERNAME=aws UV_INDEX_CORPORATE_AI_PASSWORD="$(aws codeartifact get-authorization-token --domain corporate-ai --duration-seconds 0 --query authorizationToken --output text)"
  uv lock --no-cache && uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())" )
```

It prints `Hello from corporate-ai-sdk 0.1.0.dev0`, and `uv.lock` records the SDK from the CodeArtifact address and every other package from `https://pypi.org/simple`. uv picks a dev version only because the requirement names it exactly. Without the password, uv fails with `Missing credentials for` the address. A version missing from the pinned repository fails with `corporate-ai-sdk was not found in the package registry`; uv never looks for the SDK on PyPI. Delete the consumer folder and the dev version afterwards.

## Continuous integration

`.github/workflows/ci.yml` (workflow `CI`) runs on every pull request into `main` and every push to `main`, with no path filters, on `ubuntu-24.04`. Its one job, `checks`, installs with `uv sync --locked`, runs Lint, Format, Type check, and Test, then Set up Terraform (`1.17.3`, wrapper off), Terraform format, Terraform init, and Terraform validate, as separate steps with the commands in the Commands and Terraform tables. It never signs in to AWS. The first failing step fails the job and later steps show as skipped. `--locked` fails the run when `uv.lock` does not match `pyproject.toml`.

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
- Owns the private registry decided in [ADR 0001](docs/adr/0001-sdk-package-registry.md): AWS CodeArtifact domain `corporate-ai` in `us-east-2`, dev versions in `corporate-ai-sdk-dev` and releases in `corporate-ai-sdk-release`, with consumers using the uv index name `corporate-ai`. Nothing is published yet; 01B.12 publishes dev versions, and 01B.13 publishes releases.
- Consumes the platform's GitHub OIDC provider and Terraform state bucket, both owned by `corporate-ai-platform`.

## Repository rules

- No business logic and no banking-specific code. Banking workflows, tools, and calculations live in `banking-api`; the engine lives in `corporate-ai-platform`.
- Never deployed as a service. Consumers install the package.
- `requires-python = ">=3.12"`, with no upper bound, so consumers on a newer Python can install it. Development and tests use 3.12.
- The version lives only in `version` in `pyproject.toml`. Never write it anywhere else in the code; `__version__` reads it from package metadata.
- Keep `dependencies` as small as the public API needs; today it is empty. Add dependencies with `uv add` (or `uv add --dev`) so `pyproject.toml` and `uv.lock` change together.
- Pyright runs in `strict` mode over `src/` and `tests/`. Ruff targets `py312`. Keep `py.typed` in the package.
- Every behavior change adds or updates a test under `tests/`. Tests compare against the installed version, never a literal version, so raising the version does not break them.
- Pyright is installed as `pyright[nodejs]`, which bundles Node, so type checking works offline.
- CI steps run exactly the commands in the Commands and Terraform tables. When a command changes there, change `ci.yml` in the same commit.
- The `uv` version is the same locally and in `version` in `ci.yml`'s Set up uv step, `0.13.1` today. Update both together.
- `ci.yml` keeps `permissions: contents: read`, uses no secrets, triggers on `pull_request` (never `pull_request_target`), and pins every third-party action to a full commit SHA with the version as a comment.
- Never add path filters to `ci.yml` or rename the `checks` job: the ruleset requires a check named `checks`, and a pull request where it does not run can never merge.
- No secrets, tokens, or real data in Git.
- Registry rules from ADR 0001: only a push to `main` publishes a release, and a push to any branch publishes only a dev version. No pipeline role may delete a version or change origin controls. The repositories get no external connection to PyPI. Registry tokens reach uv only through environment variables. Any other paid resource, or a registry cost above $1.00 a month, needs a new approval.
- No account ID, ARN, or token in records, specs, or logs. The account ID is allowed only in consumers' registry configuration, their `pyproject.toml` and `uv.lock`.
- Fixed names: domain `corporate-ai`, repositories `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`, uv index `corporate-ai`, so credentials are `UV_INDEX_CORPORATE_AI_USERNAME` and `UV_INDEX_CORPORATE_AI_PASSWORD`. Commands use these names; the module has no outputs until 01B.12 needs one.
- The domain and both repositories keep `prevent_destroy`, and no cleanup deletes them. Once a release is published, the release repository is never removed.
- The platform stays the only owner of the GitHub OIDC provider and the state bucket. This module reads the provider with a data source and uses only its own state key, `sdk/terraform.tfstate`.
- Terraform `plan` and `apply` run only from the Mac with `aws login`, never in CI and never with access keys. Never commit `.terraform/`, state, plans, or `.tfvars` files. The bucket name is passed only at init. Never set `profile` in a `provider` or `backend` block.
- Keep the platform's Terraform pins: the same `versions.tf` constraints, and CI installs Terraform `1.17.3` exactly. Refresh `.terraform.lock.hcl` for both platforms when the provider changes.
- The region `us-east-2` is written in `backend.tf` and the `aws_region` default. Change them together; the account denies regional resources anywhere else.
- A publisher role gets only the actions listed under "Package registry". Never give a pipeline role a delete, dispose, status, origin-control, policy, or external-connection action.
- If AWS denies an apply, or uv resolves the SDK from PyPI, stop and report it: the ADR's assumptions would no longer hold.

## Specs

```text
.cursor/specs/
  00001-sdk-bootstrap/spec.md   AI-00022, roadmap 01B.01
  00002-ci-checks/spec.md       AI-00023, roadmap 01B.09
  00003-package-registry-cost-comparison/spec.md   AI-00024, roadmap 01B.10
  00004-private-package-registry/spec.md   AI-00025, roadmap 01B.11
```
