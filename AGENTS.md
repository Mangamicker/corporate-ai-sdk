# AGENTS.md

Instructions for `corporate-ai-sdk`. Rules shared by every repository live in the workspace `AGENTS.md`; this file covers only this repository.

## Responsibility

The thin Python client that consumers, such as `banking-api`, use to call the corporate AI platform: schemas, authentication, errors, and tracing. Policies are enforced by the platform, never only in the SDK. It holds no business logic and knows nothing about banking.

Owned artifacts: the `corporate-ai-sdk` Python package and its public API. It is published as a package, never deployed as a service.

## Current folders

```text
corporate-ai-sdk/
  .cursor/specs/      Specs for this repository
  .github/workflows/ci.yml   CI workflow: version check, lint, format, type check, tests, wheel build and test, and offline Terraform checks on pull requests and pushes to any branch; dev version publishing on pushes to branches other than `main`, and release publishing on pushes to `main`
  infrastructure/terraform/   Root module for the package registry, applied only from the Mac
    codeartifact.tf   Domain `corporate-ai` (AWS-managed key) with repositories `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`: no external connection, no upstream, all three `prevent_destroy`
    github_oidc.tf    Reads the platform's GitHub OIDC provider. Roles `corporate-ai-sdk-dev-publisher` and `corporate-ai-sdk-release-publisher`, with inline policies `publish-dev-versions` and `publish-releases`
    versions.tf       Terraform `~> 1.17` and AWS provider `~> 6.75`, the platform's pins
    providers.tf      `aws` provider, region from `var.aws_region`
    variables.tf      `aws_region` input, default `us-east-2`
    outputs.tf        `dev_publisher_role_arn` and `release_publisher_role_arn`, sensitive, copied into the `AWS_DEV_PUBLISHER_ROLE_ARN` and `AWS_RELEASE_PUBLISHER_ROLE_ARN` repository secrets
    backend.tf        S3 backend in the platform's state bucket, key `sdk/terraform.tfstate`, native lock; bucket given at init
    .terraform.lock.hcl   Exact AWS provider build and hashes (`darwin_arm64`, `linux_amd64`), committed
  docs/adr/           Architecture decision records
    0001-sdk-package-registry.md   Accepted: CodeArtifact, dev and release repositories, access model, $1.00 ceiling; installing and the account ID superseded by 0002
    0002-consumers-install-a-downloaded-release.md   Accepted: consumers download the release wheel and pin the file; the account ID never enters their Git
    comparison.md     The registry options compared, account check, and sources
  src/corporate_ai_sdk/   The package, imported as `corporate_ai_sdk`
    __init__.py       Public API: `__version__`, `hello()`, and the client and error names re-exported from the modules below
    client.py         `PlatformClient` and `HealthStatus`, on the standard library's `urllib`
    exceptions.py     `PlatformError` and its three subclasses
    py.typed          Marks the package as typed (PEP 561) for consumers' type checkers
  tests/              Pytest suite
    unit/             Package tests that need no network or service; `test_client.py` runs a stand-in server on `127.0.0.1`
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
| Check a local platform | `uv run python -c "from corporate_ai_sdk import PlatformClient; print(PlatformClient('http://127.0.0.1:8001').health())"` |

`uv sync` installs the package into `.venv/` in editable mode, so code changes apply without reinstalling. The try-it command prints `Hello from corporate-ai-sdk` and the version in `pyproject.toml`, `0.2.1` today. Tests need no network and exit non-zero on any failure.

The platform check needs the platform running on the Mac: `uv run uvicorn api.main:app --port 8001` in `../corporate-ai-platform`, as its `AGENTS.md` describes. It prints `HealthStatus(status='ok')`. With the platform stopped, it fails with `PlatformConnectionError` and `Connection refused`.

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

The registry from [ADR 0001](docs/adr/0001-sdk-package-registry.md), created by `infrastructure/terraform/`: the CodeArtifact domain `corporate-ai` in `us-east-2`, encrypted with the AWS-managed key `aws/codeartifact`, holding `corporate-ai-sdk-dev` for dev versions and `corporate-ai-sdk-release` for releases. Neither repository has an external connection or an upstream, so each holds only what is published to it. On the first publish, CodeArtifact sets the SDK's origin controls to `publish=ALLOW, upstream=BLOCK`; nothing changes them. The release repository gets one release per merge to `main`, kept forever. No fixed cost, $0.00 while idle.

The two publisher roles trust GitHub OIDC tokens whose `aud` is `sts.amazonaws.com`, through the provider the platform owns:

| Role | Trusted `sub` | Inline policy |
| --- | --- | --- |
| `corporate-ai-sdk-dev-publisher` | `StringLike` `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975:ref:refs/heads/*` | `publish-dev-versions`, on `corporate-ai-sdk-dev` |
| `corporate-ai-sdk-release-publisher` | `StringEquals` `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975:ref:refs/heads/main` | `publish-releases`, on `corporate-ai-sdk-release` |

Each policy allows only `codeartifact:GetAuthorizationToken` on the domain, `sts:GetServiceBearerToken` for `codeartifact.amazonaws.com`, `GetRepositoryEndpoint` and `ReadFromRepository` on its own repository, and `PublishPackageVersion` and `ListPackageVersions` on `corporate-ai-sdk` in its own repository. CI's `publish-dev` job assumes the dev publisher role, and `publish-release` the release publisher role. Pull requests, tags, and environments get a different `sub`, and forks get no token. Neither role can delete, dispose, or unlist a version, change origin controls or policies, or delete a repository or the domain; only the engineer's `aws login` session can.

The steps below run from the repository root, signed in. The token is valid for the session's remaining time and lives only in the subshell's environment. Every address holds the account ID: never print it, except into a throwaway consumer's `pyproject.toml`.

| Purpose | Command |
| --- | --- |
| List repositories | `aws codeartifact list-repositories-in-domain --domain corporate-ai --query 'repositories[].name' --output text` |
| Inspect a repository | `aws codeartifact describe-repository --domain corporate-ai --repository corporate-ai-sdk-dev --query 'repository.{external:externalConnections,upstreams:upstreams}'` |
| List versions | `aws codeartifact list-package-versions --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --query 'versions[].[version,status]' --output text` |
| Origin controls | `aws codeartifact describe-package --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --query package.originConfiguration.restrictions` |
| Delete a dev version | `aws codeartifact delete-package-versions --domain corporate-ai --repository corporate-ai-sdk-dev --format pypi --package corporate-ai-sdk --versions <version>` |
| Inspect a role | `aws iam get-role --role-name corporate-ai-sdk-dev-publisher --query Role.AssumeRolePolicyDocument.Statement[0].Condition`, `aws iam get-role-policy --role-name corporate-ai-sdk-dev-publisher --policy-name publish-dev-versions --query PolicyDocument` |
| Store the roles' ARNs after an apply | `terraform -chdir=infrastructure/terraform output -raw dev_publisher_role_arn \| gh secret set AWS_DEV_PUBLISHER_ROLE_ARN`, and the same with `release_publisher_role_arn` and `AWS_RELEASE_PUBLISHER_ROLE_ARN` |

`AWS_DEV_PUBLISHER_ROLE_ARN` and `AWS_RELEASE_PUBLISHER_ROLE_ARN` are repository secrets only so that GitHub masks the account ID in public logs; they are not credentials. Pipe them as above so the ARNs are never printed. For the release repository, use `corporate-ai-sdk-release` in the commands above.

### Dev versions from the pipeline

Every push to a branch other than `main` publishes a dev version once `checks` passes (see "Continuous integration"). Its version is `<version in pyproject.toml>.dev<run number>`, such as `0.1.1.dev25`: the run number is the workflow's, shared by push and pull request runs, so numbers have gaps, a later push always sorts higher, and a re-run keeps its number. Check version fails until the branch raises the version above the last release, so raise it in the branch's first commit (see "Releases from main"); its dev versions then sort above the last release and below the release they lead to. Only the wheel is published, never a source package: it is `py3-none-any` with no dependencies, and Hatchling's source package would carry every tracked file, including `AGENTS.md`, `.cursor/specs/`, and `.github/`.

The run's summary shows the version, commit, branch, file, SHA-256, and either `Published by this run` or `Already published, left unchanged`. From the terminal, the run number of a branch's latest push run is `gh run list --workflow ci.yml --event push --branch <branch> --limit 1 --json number,conclusion`, and List versions above shows what the registry holds. Install a dev version as below, with its version in place of `<dev version>`.

Publish a dev version by hand only to test the registry itself, as `0.1.0.dev0`, which no run uses. The version is set only for the build, and `pyproject.toml` is restored right after, so no committed file changes. `uv publish` prints the address, so its output goes through the mask:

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
dependencies = ["corporate-ai-sdk==<dev version>"]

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

It prints `Hello from corporate-ai-sdk <dev version>`, and `uv.lock` records the SDK from the CodeArtifact address and every other package from `https://pypi.org/simple`. uv picks a dev version only because the requirement names it exactly. Without the password, uv fails with `Missing credentials for` the address. A version missing from the pinned repository fails with `corporate-ai-sdk was not found in the package registry`; uv never looks for the SDK on PyPI. Delete the consumer folder afterwards, and the dev version if it was published by hand.

### Releases from main

Every merge to `main` publishes a release: the plain version in `pyproject.toml`, such as `0.1.1`, to `corporate-ai-sdk-release`. Because every merge publishes it, the version on `main` is the last release, and every pull request raises it, one that changes only documentation or specs included. Raise it on the branch with `uv version <higher version>`, which updates `pyproject.toml` and `uv.lock` together, before the first push. Check version fails any run whose version is not a plain release higher than `main`'s, so such a pull request cannot merge; a branch behind `main` after another merge raised it fails again until it is updated and raised above the new version. Rules for which part to raise come with SemVer in 14.08.

On the merge's push run, Check version compares with the parent commit, `checks` builds and tests the wheel with the plain version, and `publish-release` publishes that tested wheel. The run's summary shows the version, commit, file, SHA-256, and either `Released by this run` or `Already released, left unchanged`. A release is never uploaded again, replaced, or deleted by a pipeline. If `publish-release` fails, `main` stays merged with no release: fix the cause and re-run the run, which publishes it, or reports it as already released. Never publish a release by hand.

To try a release, install it in a throwaway consumer as for a dev version, with `corporate-ai-sdk==<release>` and the address of `corporate-ai-sdk-release` plus `simple/`. It prints `Hello from corporate-ai-sdk <release>`.

Consumers in Git, such as `banking-api`, never declare the registry: as [ADR 0002](docs/adr/0002-consumers-install-a-downloaded-release.md) describes, they download the release wheel with the AWS CLI and the current session, into a folder their Git ignores, and pin that file, so `pyproject.toml` and `uv.lock` hold only its relative path and SHA-256. Signed in, the download is:

```bash
aws codeartifact get-package-version-asset --region us-east-2 --domain corporate-ai --repository corporate-ai-sdk-release --format pypi --package corporate-ai-sdk --package-version <release> --asset corporate_ai_sdk-<release>-py3-none-any.whl <folder>/corporate_ai_sdk-<release>-py3-none-any.whl
```

It needs no token and no account ID. A release that is not in the repository fails with `ResourceNotFoundException`, and no session fails with `NoCredentials`.

## Continuous integration

`.github/workflows/ci.yml` (workflow `CI`) runs on every pull request into `main` and every push to any branch, with no path filters, on `ubuntu-24.04`. Tag pushes run nothing. A push to a branch with an open pull request starts two runs, one per event. Three jobs:

- `checks`, the job the ruleset requires:
  - Check version, right after Set up uv: fetches without credentials the last release's `pyproject.toml`, from the parent commit on a push to `main` and from `main` otherwise, and fails unless `uv version --short` is a plain release such as `0.1.1` that sorts higher with `sort -V`. Writes both versions to the summary. It runs on every event, so the push run and the pull request run of one commit agree.
  - Installs with `uv sync --locked`, runs Lint, Format, Type check, and Test with the commands in the Commands table, then:
  - Build wheel: keeps the plain version on a push to `main`, and otherwise sets the dev version with `uv version --frozen`. Runs `uv build --wheel`, and writes the version, file, and SHA-256 to the summary and to the job outputs `version` and `wheel-sha256`.
  - Check wheel contents: fails if the wheel holds anything outside `corporate_ai_sdk/` and its `dist-info`.
  - Test wheel: installs the wheel and the locked pytest into a clean environment in the runner's temporary folder, fails unless `python -P` imports `corporate_ai_sdk` from there with the built version, and runs the tests against it. The Test step uses the editable install, so a file left out of the wheel fails only here.
  - Upload wheel: only on pushes, artifact `sdk-wheel`, kept 1 day.
  - Set up Terraform (`1.17.3`, wrapper off), Terraform format, Terraform init, and Terraform validate, with the commands in the Terraform table.
- `publish-dev`: only on pushes to branches other than `main`, after `checks` passes; skipped on pull requests and on `main`. No checkout, so it runs no repository code. Download wheel, Check wheel (exactly one file, named for the dev version, with the tested SHA-256), Set up uv, Sign in to AWS (`aws-actions/configure-aws-credentials`, role from the `AWS_DEV_PUBLISHER_ROLE_ARN` secret, `us-east-2`, 15-minute session, account ID masked), Check published (`list-package-versions`), Publish (only when the version is not there: token and address masked, `uv publish --trusted-publishing never`), and Record dev version (fails unless the version is `Published`, then writes the summary table).
- `publish-release`: only on pushes to `main`, after `checks` passes; skipped on pull requests and other branches. The same steps as `publish-dev` against `corporate-ai-sdk-release`, with the role from the `AWS_RELEASE_PUBLISHER_ROLE_ARN` secret: Check released, Publish, and Record release.

The first failing step fails its job and later steps show as skipped. `--locked` fails the run when `uv.lock` does not match `pyproject.toml`. A failing `publish-dev` does not block merging, and a failing `publish-release` does not undo one, because the ruleset requires only `checks`. Re-running a run rebuilds the wheel, finds its version already published, and leaves the registry unchanged.

Results show in the pull request's Checks tab and merge box, as the commit status on `main`, in the repository's Actions tab, and in the README badge. From the terminal: `gh run list --workflow ci.yml` and `gh run view <run-id> --log-failed`. Opening a pull request that changes `.github/workflows/` with `gh` needs the `workflow` token scope (`gh auth refresh -h github.com -s workflow`).

## Changing main

The repository ruleset `main` protects the default branch, with no bypass, for the owner too:

- Changes reach `main` only through a pull request, merged by squash, with no approving review required.
- The `checks` job from GitHub Actions must pass, on a branch that is up to date with `main`.
- Direct pushes, force pushes, and deleting `main` are rejected.

The flow for every change:

```bash
git switch -c <branch>
uv version <higher version>   # every pull request raises it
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
  - `PlatformClient(base_url: str, *, timeout: float = 5.0)`: `base_url` is `http` or `https` with a host, optionally with a path prefix such as `/prod`; one trailing `/` is dropped. Raises `ValueError` for any other address or a `timeout` not above 0. Holds nothing to close.
  - `PlatformClient.health() -> HealthStatus`: `GET <base_url>/health` with `Accept: application/json` and `User-Agent: corporate-ai-sdk/<version>`. Returns only an ok status; every other outcome raises.
  - `HealthStatus`: frozen dataclass, `status: Literal["ok"]`.
  - `PlatformError`, the base of `PlatformConnectionError` (nothing answered with HTTP), `PlatformTimeoutError` (no connection or answer within `timeout`), and `PlatformResponseError` (`status_code: int`; a status other than `200`, or a body that is not a JSON object with `"status": "ok"`).
- Change the public API only in a backward-compatible way or under a new major version.
- Consumes the platform's `GET /health`, owned by `corporate-ai-platform`: `200` with `{"status":"ok"}`, no authentication locally. Extra fields in the body are accepted. Checks against the platform's OpenAPI come with 01B.08, and signed calls to PROD with 02.08.
- Owns the private registry decided in [ADR 0001](docs/adr/0001-sdk-package-registry.md): AWS CodeArtifact domain `corporate-ai` in `us-east-2`, dev versions in `corporate-ai-sdk-dev` and releases in `corporate-ai-sdk-release`. Consumers in Git install a release by downloading its wheel, as [ADR 0002](docs/adr/0002-consumers-install-a-downloaded-release.md) describes; only throwaway consumers outside Git use the uv index name `corporate-ai`. Branch pushes publish dev versions and merges to `main` publish releases, both as wheels.
- Consumes the platform's GitHub OIDC provider and Terraform state bucket, both owned by `corporate-ai-platform`.

## Repository rules

- No business logic and no banking-specific code. Banking workflows, tools, and calculations live in `banking-api`; the engine lives in `corporate-ai-platform`.
- Never deployed as a service. Consumers install the package.
- `requires-python = ">=3.12"`, with no upper bound, so consumers on a newer Python can install it. Development and tests use 3.12.
- The version lives only in `version` in `pyproject.toml`. Never write it anywhere else in the code; `__version__` reads it from package metadata.
- Keep `dependencies` as small as the public API needs; today it is empty. Add dependencies with `uv add` (or `uv add --dev`) so `pyproject.toml` and `uv.lock` change together.
- Pyright runs in `strict` mode over `src/` and `tests/`. Ruff targets `py312`. Keep `py.typed` in the package.
- `health()` and every later call raise only SDK errors: never let a `urllib`, `http.client`, `socket`, or `json` exception escape, and chain the original with `from`. Error messages name the URL and status, never the response body.
- Client tests use a stand-in server bound to `127.0.0.1` on a free port, never the network or a running platform, so CI needs nothing outside GitHub.
- Every behavior change adds or updates a test under `tests/`. Tests compare against the installed version, never a literal version, so raising the version does not break them.
- Pyright is installed as `pyright[nodejs]`, which bundles Node, so type checking works offline.
- CI steps run exactly the commands in the Commands and Terraform tables. When a command changes there, change `ci.yml` in the same commit.
- The `uv` version is the same locally and in `version` in `ci.yml`'s Set up uv step, `0.13.1` today. Update both together.
- `ci.yml` keeps `permissions: contents: read`, checkout with `persist-credentials: false`, triggers on `pull_request` (never `pull_request_target`), and pins every third-party action to a full commit SHA with the version as a comment. Only `publish-dev` and `publish-release` get `id-token: write` and read a secret, each only its own: `publish-dev` reads `AWS_DEV_PUBLISHER_ROLE_ARN` on pushes to branches other than `main`, and `publish-release` reads `AWS_RELEASE_PUBLISHER_ROLE_ARN` on pushes to `main`. Both run after `checks` passes, with no checkout. `checks` reads no secrets, and Check version fetches without credentials. No AWS access key is ever stored.
- The dev publisher role also trusts `main`, so `publish-dev`'s `if` is what keeps `main` out. Keep it, so `main` publishes only releases.
- Publish only the wheel that `checks` tested, verified by its SHA-256; the publishing jobs never build their own. Never publish a source package.
- Never upload a version that already exists: the unpinned build backend can produce different bytes, which the registry rejects with a 409. Treat an existing version as published.
- The version in `pyproject.toml` stays a plain release such as `0.1.1`, and every pull request raises it above `main`'s with `uv version`; the pipeline adds the `.dev<run number>` suffix on branches. Never weaken or skip Check version: it is what keeps every release higher than the last. The token and the registry address are masked with `::add-mask::` and never written to `$GITHUB_ENV`, an output, or a file.
- Never add path filters to `ci.yml` or rename the `checks` job: the ruleset requires a check named `checks`, and a pull request where it does not run can never merge.
- No secrets, tokens, or real data in Git.
- Registry rules from ADR 0001: only a push to `main` publishes a release, and a push to any branch publishes only a dev version. No pipeline role may delete a version or change origin controls. The repositories get no external connection to PyPI. Registry tokens reach uv only through environment variables. Any other paid resource, or a registry cost above $1.00 a month, needs a new approval.
- No account ID, ARN, or token in records, specs, logs, or any Git repository, consumers' included. The account ID is allowed only in a throwaway consumer project outside Git.
- Fixed names: domain `corporate-ai`, repositories `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`, uv index `corporate-ai`, so credentials are `UV_INDEX_CORPORATE_AI_USERNAME` and `UV_INDEX_CORPORATE_AI_PASSWORD`. Commands and `ci.yml` use these names. The module's outputs are `dev_publisher_role_arn` and `release_publisher_role_arn`, both kept sensitive.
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
  00005-sdk-dev-versions/spec.md   AI-00026, roadmap 01B.12
  00006-sdk-release-versions/spec.md   AI-00027, roadmap 01B.13
  00007-platform-health-client/spec.md   AI-00028, roadmap 01B.02
  00008-consumers-install-a-downloaded-release/spec.md   AI-00031, roadmap 01B.14
```
