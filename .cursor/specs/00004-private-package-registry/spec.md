# Private package registry

## Outcome

The SDK repository has its own Terraform root module, `infrastructure/terraform/`, with its state in the platform's state bucket under `sdk/terraform.tfstate`. It owns the CodeArtifact domain `corporate-ai` with two repositories, `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`, encrypted with the AWS-managed key, with no external connection, and protected from destroy. It also owns two GitHub OIDC publisher roles, `corporate-ai-sdk-dev-publisher` and `corporate-ai-sdk-release-publisher`, which no pipeline uses yet. The `checks` job also runs the offline Terraform checks. A dev version published by hand from the Mac installs into a throwaway consumer project that resolves only the SDK from the registry and everything else from PyPI, and is deleted afterwards. The release repository stays empty.

## Out of scope

- OIDC sign-in in `ci.yml`, `id-token: write`, the role ARNs as GitHub secrets, publishing from the pipeline, the dev version scheme, and the sdist decision: roadmap 01B.12
- Releases and the version check: 01B.13
- The banking API's reader role and pinned install: 01B.14
- Automatic cleanup of dev versions, domain or repository policies, package groups
- Raising the account budget: `corporate-ai-platform:.cursor/specs/00022-budget-includes-sdk-registry/spec.md`
- Any change to `src/`, `tests/`, `pyproject.toml`, `uv.lock`, or the public API

## Reference

- User story: `AI-00025` (`user-stories/AI-00025-only-the-sdk-installs-from-the-private-registry.md`), roadmap increment 01B.11
- [ADR 0001](../../../docs/adr/0001-sdk-package-registry.md) and [comparison](../../../docs/adr/comparison.md): access model, Resolution, Retention, Ownership, account check
- To mirror: `corporate-ai-platform:infrastructure/terraform/` (`versions.tf`, `providers.tf`, `backend.tf`, `github_oidc.tf`), its offline Terraform commands and CI steps, and `corporate-ai-platform:.cursor/specs/00011-terraform-remote-state/spec.md` for sign-in and init
- Checked on 2026-12-14: owner ID `102830288`, repository ID `1495692975`, and the OIDC subject prefix `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975` (immutable format, `gh api repos/Mangamicker/corporate-ai-sdk/actions/oidc/customization/sub`). Terraform 1.17.3, AWS CLI 2.43.5, uv 0.13.1 on the Mac

## Contract

Root module `infrastructure/terraform/`:

| File | Holds |
| --- | --- |
| `versions.tf` | Terraform `~> 1.17`, AWS provider `~> 6.75` |
| `providers.tf` | `provider "aws" { region = var.aws_region }` |
| `variables.tf` | `aws_region`, `string`, default `us-east-2` |
| `backend.tf` | S3 backend, `key = "sdk/terraform.tfstate"`, `region = "us-east-2"`, `use_lockfile = true`, `encrypt = true`; bucket given at init |
| `codeartifact.tf` | `aws_codeartifact_domain.sdk`: `corporate-ai`, no `encryption_key`, so AWS uses `aws/codeartifact`. `aws_codeartifact_repository.dev` (`corporate-ai-sdk-dev`) and `.release` (`corporate-ai-sdk-release`), each with a description, no `external_connections`, and no `upstream`. All three have `prevent_destroy = true` |
| `github_oidc.tf` | `data "aws_iam_openid_connect_provider" "github"` by URL `https://token.actions.githubusercontent.com`. The two roles below, `max_session_duration = 3600`, one inline policy each |
| `.terraform.lock.hcl` | Provider hashes for `darwin_arm64` and `linux_amd64`, committed |

No outputs. Commands use the fixed names, and 01B.12 adds the outputs it needs.

| Role | Trust: `aud` `StringEquals` `sts.amazonaws.com`, and `sub` | Inline policy |
| --- | --- | --- |
| `corporate-ai-sdk-dev-publisher` | `StringLike` `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975:ref:refs/heads/*` | `publish-dev-versions`, on `corporate-ai-sdk-dev` |
| `corporate-ai-sdk-release-publisher` | `StringEquals` `repo:Mangamicker@102830288/corporate-ai-sdk@1495692975:ref:refs/heads/main` | `publish-releases`, on `corporate-ai-sdk-release` |

Each policy has four statements, scoped to its own repository: `GetRegistryToken`, `codeartifact:GetAuthorizationToken` on the domain. `GetBearerToken`, `sts:GetServiceBearerToken` on `*` with `StringEquals` `sts:AWSServiceName` = `codeartifact.amazonaws.com`. `ReadOwnRepository`, `codeartifact:GetRepositoryEndpoint` and `ReadFromRepository` on the repository. `PublishSdk`, `codeartifact:PublishPackageVersion` and `ListPackageVersions` on the SDK's package in that repository, `…:package/corporate-ai/<repository>/pypi//corporate-ai-sdk`.

`ci.yml`, job `checks`, four steps after Test: Set up Terraform (`hashicorp/setup-terraform@dfe3c3f87815947d99a8997f908cb6525fc44e9e # v4.0.1`, `terraform_version: "1.17.3"`, `terraform_wrapper: false`), Terraform format `terraform fmt -check -recursive -diff infrastructure/terraform`, Terraform init `terraform -chdir=infrastructure/terraform init -backend=false -input=false -lockfile=readonly`, Terraform validate `terraform -chdir=infrastructure/terraform validate`. The job name and `permissions: contents: read` stay.

Registry access from the Mac, built at run time and never written to the repository: token `aws codeartifact get-authorization-token --domain corporate-ai --duration-seconds 0 --query authorizationToken --output text`, username `aws`, given only as `UV_PUBLISH_PASSWORD` or `UV_INDEX_CORPORATE_AI_PASSWORD`. Address `aws codeartifact get-repository-endpoint --domain corporate-ai --repository <repository> --format pypi --query repositoryEndpoint --output text`, plus `simple/` for installs. Consumers declare it as the index `corporate-ai` with `explicit = true` and `authenticate = "always"`, and pin `corporate-ai-sdk` to it in `tool.uv.sources`, as the comparison's Resolution shows.

## Cost

Within the ADR 0001 ceiling of $1.00 a month: no fixed cost, $0.00 while idle. The hand check makes about 30 requests and stores one 2.3 KB wheel for minutes: $0.00 inside the free allowances, under $0.001 without them.

## Security

- No pipeline can assume the roles yet, because `ci.yml` has no `id-token: write`. Pull requests, tags, and environments get a different `sub`, and forks get no token
- Neither policy allows deleting, disposing, archiving, or unlisting a version (`UpdatePackageVersionsStatus`), origin controls, policies, external connections, or deleting a repository or the domain
- The repository is public. Account ID, ARNs, registry addresses, and tokens never go into Git, this spec, or printed output: commands read them from the session in subshells, and outputs that would show them are queried or masked as `<account-id>`. The owner and repository IDs are public GitHub data, already committed in the platform
- Tokens live only in the environment of the shell that runs the command, never in a file or uv configuration, and are unset afterwards
- The throwaway consumer lives in `mktemp -d` outside the workspace and is deleted afterwards

## Rollout and rollback

Apply from the Mac after platform spec 00022. CI only validates offline. While the release repository is empty, rollback is: delete any dev version, remove `prevent_destroy`, apply, then delete the files and apply again. Once 01B.13 publishes a release, the release repository is never removed.

## Business rules

- Fixed names: domain `corporate-ai`, repositories `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`, uv index `corporate-ai`, hence `UV_INDEX_CORPORATE_AI_*`
- The platform stays the only owner of the GitHub OIDC provider and the state bucket. This module reads the provider and uses its own state key
- Plan and apply run only from the Mac with `aws login`. `.gitignore` gets the platform's Terraform entries
- Nothing is published to the release repository. The hand check publishes only the wheel of `0.1.0.dev0` to the dev repository, set with `uv version 0.1.0.dev0 --frozen` and built with `uv build --wheel` into a temporary folder. `pyproject.toml` is restored right after, so no committed file changes
- CodeArtifact sets `publish=ALLOW, upstream=BLOCK` on the first publish. The check reads it and nothing changes it
- If AWS denies an apply despite the account check, or uv falls back to PyPI for the SDK, stop and report it: the ADR's assumptions would not hold

## Acceptance checks

- Offline, with no credentials: the three Terraform commands and the four Python checks pass
- Before apply, the plan adds exactly 7 resources (domain, 2 repositories, 2 roles, 2 role policies) and changes or destroys nothing. After apply, the plan reports `No changes`, and so does the platform's plan once 00022 is applied
- `list-repositories-in-domain` shows the two repositories. `describe-repository` shows no external connection and no upstream for each. `aws kms describe-key` on the domain's key shows `KeyManager` `AWS`
- `aws iam simulate-principal-policy` with `aws:RequestedRegion=us-east-2`, for each role: `allowed` for `GetAuthorizationToken` on the domain, `GetRepositoryEndpoint` and `ReadFromRepository` on its own repository, and `PublishPackageVersion` and `ListPackageVersions` on its own SDK package. `sts:GetServiceBearerToken` is `allowed` for `codeartifact.amazonaws.com` and denied for another service. Denied: those actions on the other repository; `DeletePackageVersions`, `DisposePackageVersions`, `UpdatePackageVersionsStatus`, and `PutPackageOriginConfiguration` on its own package; `PutRepositoryPermissionsPolicy`, `AssociateExternalConnection`, and `DeleteRepository` on its own repository; `PutDomainPermissionsPolicy` and `DeleteDomain`; and `s3:ListAllMyBuckets`. The engineer's session is excluded, because it is meant to be allowed everything
- Each role's trust conditions, read with `get-role`, match the Contract table exactly
- `terraform plan -destroy` fails with `Instance cannot be destroyed` and changes nothing
- Hand publish to the dev repository: `list-package-versions` shows `0.1.0.dev0` `Published`, `describe-package` shows `publish` `ALLOW` and `upstream` `BLOCK`, and `git status` is clean
- Throwaway consumer, pinned to the dev repository, depends on `corporate-ai-sdk==0.1.0.dev0` and `six==1.17.0`: `uv lock --no-cache` records the SDK from the CodeArtifact address and `six` from `https://pypi.org/simple`, and `uv run` of `hello()` prints `Hello from corporate-ai-sdk 0.1.0.dev0`
- Without `UV_INDEX_CORPORATE_AI_PASSWORD`, `uv lock --no-cache` fails with an authentication error for `corporate-ai`. Pinned to the empty release repository, it fails because no version is found, and its `-v` log has no request for `corporate-ai-sdk` to `pypi.org`
- `delete-package-versions` removes `0.1.0.dev0`, after which the dev repository lists no version and the release repository no package
- Through a pull request: `checks` passes with the Terraform steps. A throwaway pull request with a misformatted `.tf` file fails at Terraform format, its merge state is `BLOCKED`, and it is closed with its branch deleted
- `git grep -E '[0-9]{12}|arn:aws'` finds no account ID or ARN, and no file under `.terraform/`, state, or plan is tracked

## Files

- `infrastructure/terraform/versions.tf`, `providers.tf`, `variables.tf`, `backend.tf`, `codeartifact.tf`, `github_oidc.tf`, `.terraform.lock.hcl`: new
- `.gitignore`: `.terraform/`, `*.tfstate`, `*.tfstate.*`, `*.tfvars`, `*.tfvars.json`, `*.tfplan`
- `.github/workflows/ci.yml`: the four steps
- `AGENTS.md`: folders, Terraform commands (offline, sign-in, init, plan), a Package registry section with the resources, roles, and the steps to get a token and to publish, install, and delete a dev version by hand, the CI steps, the Contracts line, the rules above, and this spec in the tree
- `README.md`: Terraform as a prerequisite for the infrastructure checks, the checks list, a Package registry section with the hand steps, and the ADR line
- Workspace: `PROGRESS.md`

## Approach

1. Spec 00003 is `AUDITED`. `corporate-ai-platform:.cursor/specs/00022-budget-includes-sdk-registry/spec.md` must be applied first, so the budget covers the registry before it exists.
2. On a branch, write the module, `.gitignore`, and `ci.yml`, lock the providers, and run the offline checks.
3. Sign in, init against the store, plan, and show the summary. Apply after your OK.
4. Run the AWS checks, the hand publish, the consumer checks, and the delete. Mask every account ID.
5. Update the docs and leave the changes for review. After your audit, commit, open the pull request, run the throwaway format check, merge, and record the results here.

## Results

Recorded on 2026-12-14, from the Mac signed in as `AccountFullAccessRole`, with every account ID masked.

- Offline, with no credentials: Terraform format, init, and validate passed, and so did Ruff lint, Ruff format, Pyright, and Pytest. The lock file holds AWS provider 6.75.0, the same build as the platform's
- Plan before apply: `7 to add, 0 to change, 0 to destroy`. Apply: `7 added, 0 changed, 0 destroyed`. The next SDK plan and the platform's plan both reported `No changes`
- `list-repositories-in-domain`: `corporate-ai-sdk-dev` and `corporate-ai-sdk-release`. `describe-repository`: `externalConnections` and `upstreams` empty for both. The domain's key: `KeyManager` `AWS`, `Enabled`
- `get-role`: both trust conditions match the Contract table, `MaxSessionDuration` 3600, one inline policy each, `publish-dev-versions` and `publish-releases`
- Policy simulator, for each role: `allowed` for the five actions on its domain, repository, and package, and for `sts:GetServiceBearerToken` with `codeartifact.amazonaws.com`. `implicitDeny` for `codecatalyst.amazonaws.com`, every action on the other repository and its package, the four version and origin actions, the three repository actions, the two domain actions, `GetAuthorizationToken` on another domain, and `s3:ListAllMyBuckets`
- `terraform plan -destroy` failed with `Instance cannot be destroyed` on both repositories, and Terraform stopped before reaching the domain, which they depend on. `plan -replace=aws_codeartifact_domain.sdk` failed with the same error on the domain. Nothing changed, and the next plan reported `No changes`
- Hand publish of the `0.1.0.dev0` wheel, 2,550 bytes, because the dev suffix makes it larger than the ADR's 2.3 KB: `list-package-versions` showed `0.1.0.dev0` `Published`, `describe-package` showed `publish` `ALLOW` and `upstream` `BLOCK`, and `git status` was clean. `uv publish` prints the registry address, so its output is masked in the documented command
- Throwaway consumer in `mktemp -d`, with uv 0.13.1:
  - With a token, `uv lock --no-cache` recorded `corporate-ai-sdk` `0.1.0.dev0` from the dev repository's CodeArtifact address and `six` `1.17.0` from `https://pypi.org/simple`, and `uv run` printed `Hello from corporate-ai-sdk 0.1.0.dev0`
  - Without `UV_INDEX_CORPORATE_AI_PASSWORD`, it failed with `Missing credentials for` the dev repository's address
  - Pinned to the release repository, it failed with `corporate-ai-sdk was not found in the package registry`. The `-v` log had no request for `corporate-ai-sdk` to `pypi.org`; its two `pypi.org` requests were for `six`
  - The consumer folder was deleted
- `delete-package-versions` returned `0.1.0.dev0` `Deleted`. Afterwards the dev repository listed 0 versions and the release repository 0 packages
- [Pull request #4](https://github.com/Mangamicker/corporate-ai-sdk/pull/4): [run 49452104801](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49452104801) passed every step, the four Terraform steps included, and its merge state was `CLEAN`
- Throwaway [pull request #5](https://github.com/Mangamicker/corporate-ai-sdk/pull/5) on `ci-check-00004`, adding a misformatted `format_check.tf`: [run 49452154638](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49452154638) failed at `Terraform format` with the file's diff, init and validate were skipped, and its merge state was `BLOCKED`. It was closed and its branch deleted
- `git grep` finds the account ID in no file. The `[0-9]{12}` pattern matches only digits inside provider and package hashes and this spec's own pattern. Only `.terraform/` exists locally, and Git ignores it
