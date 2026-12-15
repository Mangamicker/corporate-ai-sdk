# SDK package registry: options compared

Supporting material for [ADR 0001](0001-sdk-package-registry.md). Every amount is **estimated, not billed**, in USD, for `us-east-2`, without credits. Prices and facts were checked on 2026-12-13; [Sources](#sources) lists each one.

## Context

The SDK is a pure-Python package with no runtime dependencies. `uv build` of version `0.1.0` produces:

| File | Bytes |
| --- | ---: |
| `corporate_ai_sdk-0.1.0-py3-none-any.whl` | 2,278 |
| `corporate_ai_sdk-0.1.0.tar.gz` (sdist) | 18,750 |
| One version, both files | 21,028 |

The sdist is 8 times the wheel because Hatchling includes every file Git tracks: `AGENTS.md`, `.cursor/specs/`, `.github/`, `uv.lock`, and the tests. Nothing in it is secret, since the repository is public, but 01B.12 should decide whether to publish the wheel only or trim the sdist.

Publishers and readers:

- **Dev publisher:** the SDK pipeline on a push to any branch (01B.12)
- **Release publisher:** the SDK pipeline on a push to `main`, which happens only by merging a pull request (01B.13)
- **Readers:** the banking API's pipeline (01B.06, 01B.14), its deployment build (01B.07), and the platform engineer's Mac

Usage scenario, one month:

| Item | Assumption | Monthly quantity |
| --- | --- | ---: |
| Dev versions | 30 pushes, kept 30 days | 30 versions, 0.63 MB stored at steady state |
| Releases | 2 merges, kept forever | 0.04 MB added a month; 0.50 MB after 12 months |
| Publish requests | 4 per version: token, index check, wheel, sdist | 128 |
| Installs | 300 from GitHub-hosted runners and the Mac | 300 |
| Install requests | 3 per install: token, index page, wheel | 900 |
| Data transfer out | Wheel plus a 1 KB index page per install | about 1 MB |

## Options

| Option | Private | Immutable releases | Installable dev versions | Short-lived credentials only | Fixed / month | Variable | Idle / month | Scenario / month | Limitations |
| --- | --- | --- | --- | --- | ---: | --- | ---: | ---: | --- |
| CodeArtifact, one repository | Yes | No: a role that may publish dev versions may also publish or add files to releases | Yes | Yes: GitHub OIDC role, then a 15-minute to 12-hour token | 0.00 | $0.05 per GB-month, $0.05 per 10,000 requests, $0.09 per GB out | 0.00 | 0.01 | IAM cannot tell a dev version from a release in one repository |
| **CodeArtifact, separate dev and release repositories** | **Yes** | **Yes: only the release role may publish there, and no pipeline may delete** | **Yes, from the dev repository** | **Yes** | **0.00** | **Same as above** | **0.00** | **0.01** | **Consumers pin one repository; installing a dev version means pointing at the other** |
| Azure Artifacts | Yes, in a private project | Yes: a published version number is reserved forever | Yes, in a separate feed or view | Yes, through Entra workload identity federation | 0.00 | 2 GiB free per organization, then from $2 per GiB | 0.00 | 0.00 | Needs an Azure DevOps organization, an Entra tenant, and federation set up; no Azure account exists for this project yet |
| Locally built wheel | Yes | No | No | Not applicable | 0.00 | None | 0.00 | 0.00 | Only works on the machine that built it; CI and PROD cannot install it |
| Git tag install | No: the repository is public | Partly: `uv.lock` pins the commit, but tags can move unless a tag rule blocks it | Only by branch or commit, with no version number | Not applicable | 0.00 | None | 0.00 | 0.00 | Builds from source on every install, so the tested wheel is never what is installed |
| Public PyPI, reference | No | Yes: a file name can never be reused, even after deletion | Yes, but public | Yes, Trusted Publishing uses GitHub OIDC | 0.00 | None | 0.00 | 0.00 | Every version, dev ones included, is public to anyone |
| GitHub Packages | Not viable | | | | | | | | GitHub Packages hosts npm, RubyGems, Maven, Gradle, Docker, and NuGet, not Python. Release assets of a public repository are public |

CodeArtifact scenario, line by line:

| Item | Calculation | Monthly |
| --- | --- | ---: |
| Requests | 1,028 x $0.05 / 10,000 | 0.0051 |
| Storage after 12 months | 0.00114 GB x $0.05 | 0.0001 |
| Data transfer out | 0.001 GB x $0.09 | 0.0001 |
| KMS requests, AWS-managed key | up to 1,028 x $0.03 / 10,000 | 0.0031 |
| **Total without free allowances** | | **0.0084, about 0.01** |

Always-free allowances, shown apart: CodeArtifact gives 2 GB of storage and 100,000 requests a month, AWS gives 100 GB of internet data transfer out a month, and KMS gives 20,000 requests a month. With them, the scenario costs 0.00. A customer managed KMS key would add $1 a month, so the domain uses the AWS-managed key `aws/codeartifact`, which has no monthly fee.

## Privacy

The SDK's source code is public, so anyone can build the same wheel. A private registry does not hide the code. What it protects:

- **Who can install a built version:** only principals with IAM permission on the repository. Anyone on the internet can install from public PyPI and from a Git tag; nobody outside can install from CodeArtifact or a private Azure feed.
- **Who can publish:** only the two pipeline roles and the engineer's session. On a public index, a stolen token or a similar package name is visible to everyone at once.
- **Dev versions stay internal:** an unfinished branch build is never a public download.
- **Integrity:** the service rejects a changed file under an existing name, and only the release role writes releases.
- **No public product:** publishing on PyPI makes an internal client look like a supported public library.

Making the package public would cost the same, nothing, so the choice rests on control, not cost.

## Resolution

Consumers install only the SDK from the registry and every other package from PyPI. In uv:

```toml
[project]
dependencies = ["corporate-ai-sdk==<version>"]

[tool.uv.sources]
corporate-ai-sdk = { index = "corporate-ai" }

[[tool.uv.index]]
name = "corporate-ai"
url = "https://<domain>-<account-id>.d.codeartifact.us-east-2.amazonaws.com/pypi/<release-repository>/simple/"
explicit = true
authenticate = "always"
```

- `explicit = true`: uv uses this index only for packages pinned to it in `tool.uv.sources`, so every other package resolves from PyPI and never through the registry.
- The source pin: uv looks for `corporate-ai-sdk` only in this index. A package with the same name on PyPI is never considered. This matters, because the name is not registered on PyPI today and anyone could register it.
- `authenticate = "always"`: uv fails with a clear error when credentials are missing, instead of trying an anonymous request first.
- An unreachable registry or an expired token makes the install fail. uv does not fall back to PyPI for a pinned package.
- uv requires an index named in `tool.uv.sources` to be defined in the consumer's own `pyproject.toml`, so the address cannot come only from an environment variable.

The repositories get **no external connection to PyPI**. A proxy would bill a request for every dependency of every install, store copies of public packages, and put registry URLs for public packages in consumers' lock files. Without one, the registry holds only the SDK, and CodeArtifact's origin controls set the SDK to `publish=ALLOW, upstream=BLOCK` on its first publish.

The other options: Azure Artifacts uses the same uv configuration with a feed URL. A Git tag uses a `git` source with no index. Public PyPI needs no configuration, so nothing protects the name.

## Access model

CodeArtifact's IAM resource is the package, with no version in its ARN. Separating dev versions from releases therefore needs two repositories in one domain: `<dev-repository>` and `<release-repository>`.

| Principal | Signs in as | Publish dev | Publish release | Delete dev | Delete release | Install |
| --- | --- | --- | --- | --- | --- | --- |
| Dev publisher | OIDC role trusted for `repo:<owner>@<owner-id>/corporate-ai-sdk@<repository-id>:ref:refs/heads/*` | Yes | No | No | No | Dev |
| Release publisher | OIDC role trusted only for `repo:<owner>@<owner-id>/corporate-ai-sdk@<repository-id>:ref:refs/heads/main` | No | Yes | No | No | Release |
| Banking API pipeline | Its own OIDC role, created by the banking API's Terraform | No | No | No | No | Release |
| Banking API deployment build | The same role, on a push to `main` | No | No | No | No | Release |
| Platform engineer | `aws login` session for `AccountFullAccessRole` | Manual only | Manual only | Yes | Yes, as a documented break-glass step | Both |

- GitHub gives pull requests the subject `...:pull_request`, tags `...:ref:refs/tags/...`, and environments `...:environment:...`. Neither publisher role trusts those, so pull requests, tags, and environments publish nothing. Pull requests from forks get no OIDC token at all.
- A push to `main` also matches the dev role's pattern. That is harmless, because the pipeline on `main` publishes a release, and the dev role can still write only to the dev repository.
- Each publisher gets `codeartifact:GetAuthorizationToken` on the domain, `sts:GetServiceBearerToken` limited to `codeartifact.amazonaws.com`, and `GetRepositoryEndpoint`, `ReadFromRepository`, `ListPackageVersions`, and `PublishPackageVersion` on its own repository only. No pipeline role gets `DeletePackageVersions`, `DisposePackageVersions`, `PutPackageOriginConfiguration`, or any repository or domain policy action.
- Pipelines request a token with `--duration-seconds 900`, the minimum, which covers one job. The Mac uses the default 12 hours or `--duration-seconds 0`, which ends the token with the `aws login` session.
- uv receives the token through `UV_INDEX_CORPORATE_AI_USERNAME=aws` and `UV_INDEX_CORPORATE_AI_PASSWORD`, and `uv publish` through `UV_PUBLISH_USERNAME=aws` and `UV_PUBLISH_PASSWORD`. The token never goes into a file, and the pipeline masks it in logs.
- Reads and writes happen in the same account, so identity policies are enough. No domain or repository policy is needed until a consumer lives in another account.

## Retention

- Republishing a file that already exists with different content fails with HTTP 409. The same content succeeds, because the operation is idempotent.
- A Python version can hold several files. A role that may publish to a repository could add a new file, such as a wheel with a build tag, to an existing version. The release role can do this only from `main`. The 01B.13 check rejects any version not higher than the last release, and consumers' `uv.lock` pins each file's hash, so a file added later never changes a locked install.
- Only the engineer's session can delete. A deleted version stops being billed, and its number can be published again. That is why no pipeline may delete releases.
- Dev versions need no automatic cleanup for cost. Without any cleanup, 12 months of dev versions take 7.6 MB, $0.0004 a month, and stay inside the free 2 GB for decades. The engineer deletes old dev versions by hand when the list gets noisy. Revisit with an automatic cleanup if storage passes 1 GB.

## Lock file

A consumer's `uv.lock` records where each file came from, without credentials:

```toml
[[package]]
name = "corporate-ai-sdk"
version = "<version>"
source = { registry = "https://<domain>-<account-id>.d.codeartifact.us-east-2.amazonaws.com/pypi/<release-repository>/simple/" }
wheels = [
    { url = "https://<domain>-<account-id>.d.codeartifact.us-east-2.amazonaws.com/pypi/<release-repository>/simple/corporate-ai-sdk/<version>/corporate_ai_sdk-<version>-py3-none-any.whl", hash = "sha256:<hash>" },
]
```

The host name contains the 12-digit AWS account ID, and CodeArtifact has no custom domains. The address appears in the consumer's `pyproject.toml` and `uv.lock`. If the banking API's repository is public, the account ID becomes public.

| Handling | Cost | Effect |
| --- | --- | --- |
| Accept the account ID in consumers' registry configuration and lock file | 0.00 | AWS states that account IDs "are not considered secret, sensitive, or confidential information". Installing still needs an IAM principal and a token. Records, specs, and logs keep excluding it |
| Make the banking API repository private | GitHub plan needed for branch rules on private repositories | Hides the account ID, but changes that repository's cost and the CI rules every repository shares |
| Put a proxy with its own domain in front of CodeArtifact | A custom domain, CloudFront, and code to forward tokens | More cost and moving parts than the registry itself |

## Ownership

| Option | Owns | Assessment |
| --- | --- | --- |
| **The SDK repository gets its own Terraform root, `infrastructure/terraform/`** | The domain, both repositories, and both publisher roles. Its state uses the existing state bucket under its own key, `sdk/terraform.tfstate` | Recommended. The registry exists to publish the SDK, as ECR does for the platform. It reads the GitHub OIDC provider with a data source, so that shared resource keeps one owner, the platform |
| The platform's Terraform | Everything above | Puts SDK release permissions in the platform repository, so an SDK change would need a platform pull request |

Each consumer's reader role belongs to that consumer's Terraform, starting with the banking API in 01B.06 or 01B.14. It is granted read on `<release-repository>` through its own identity policy.

## Account check

Run on 2026-12-13 with `aws iam simulate-principal-policy` for the signed-in `AccountFullAccessRole`, with `aws:RequestedRegion=us-east-2`, plus one real read-only call.

| Check | Result |
| --- | --- |
| `codeartifact:CreateDomain`, `CreateRepository`, `DeleteDomain`, `DeleteRepository`, `TagResource` | Allowed, also by the organization |
| `codeartifact:GetAuthorizationToken`, `GetRepositoryEndpoint`, `ReadFromRepository`, `PublishPackageVersion`, `ListPackageVersions`, `ListDomains` | Allowed, also by the organization |
| `codeartifact:DeletePackageVersions`, `DisposePackageVersions`, `PutPackageOriginConfiguration`, `AssociateExternalConnection`, `CreatePackageGroup` | Allowed, also by the organization |
| `codeartifact:PutRepositoryPermissionsPolicy`, `PutDomainPermissionsPolicy` | Allowed, also by the organization |
| `sts:GetServiceBearerToken`, `iam:CreateRole`, `iam:PutRolePolicy`, `pricing:GetProducts` | Allowed, also by the organization |
| The same actions without `aws:RequestedRegion` | Explicit deny from the organization, as for every service in this account; the region rule only allows `us-east-2` |
| `aws codeartifact list-domains --region us-east-2` | Answers with no domains, so the service works on the free plan |
| CodeArtifact endpoint in `us-east-2` | `codeartifact.us-east-2.amazonaws.com`, listed in the AWS endpoints reference |

No option needs a denied action. Azure was not checked, because no Azure account exists for this project.

## Other criteria

| Criterion | CodeArtifact, two repositories | Azure Artifacts | Git tag | Public PyPI |
| --- | --- | --- | --- | --- |
| Operational effort | Low: Terraform for a domain, two repositories, and two roles; uv publishes and installs natively | Medium: a second cloud, a tenant, a DevOps organization, and federation | Lowest | Low |
| Stopping all costs | Delete both repositories, then the domain. Idle it costs nothing, so stopping is optional | Delete the feed | Nothing to stop | Nothing to stop |
| Learning value | Private index, branch-scoped OIDC trust, protection against same-named packages, immutability | Similar, on the secondary cloud | Little | Trusted Publishing |
| Fit with 01B.11 to 01B.14 | Direct: Terraform in 01B.11, `uv publish` in 01B.12 and 01B.13, `ListPackageVersions` for the version check, and a pinned install in 01B.14 | Needs Azure approval first | Breaks "test the actual wheel" and "pinned released wheels" in section 23 | Conflicts with "private registry" in sections 6 and 23 |

## Sources

All checked on 2026-12-13.

| Fact | Source |
| --- | --- |
| CodeArtifact $0.05 per GB-month and $0.05 per 10,000 requests in `us-east-2` | AWS Price List API, `AWSCodeArtifact`, usage types `USE2-TimedStorage-ByteHrs` and `USE2-Requests` |
| CodeArtifact monthly free tier for storage and requests | [CodeArtifact pricing](https://aws.amazon.com/codeartifact/pricing/). The page no longer shows the figures as text. The amounts, 2 GB and 100,000 requests, come from the [archived official page](https://web.archive.org/web/2024/https://aws.amazon.com/codeartifact/pricing/), whose 2025-03-24 copy reads "Get the first 2GB of storage and first 100,000 requests of CodeArtifact usage for free every month" |
| Data transfer out $0.09 per GB after the free tier | AWS Price List API, `AWSDataTransfer`, `USE2-DataTransfer-Out-Bytes` |
| KMS $0.03 per 10,000 requests, $1 per customer managed key | AWS Price List API, `awskms`, `us-east-2-KMS-Requests` and `us-east-2-KMS-Keys` |
| Token lifetime, required permissions, no uv support in `login` | [CodeArtifact authentication and tokens](https://docs.aws.amazon.com/codeartifact/latest/ug/tokens-authentication.html) |
| Origin controls and their defaults | [Editing package origin controls](https://docs.aws.amazon.com/codeartifact/latest/ug/package-origin-controls.html) |
| HTTP 409 on changed files, extra files per Python version, deletion | [Packages overview](https://docs.aws.amazon.com/codeartifact/latest/ug/packages-overview.html) |
| Package ARN without a version | [Service authorization reference for CodeArtifact](https://docs.aws.amazon.com/service-authorization/latest/reference/list_awscodeartifact.html) |
| Endpoint in `us-east-2` | [CodeArtifact endpoints](https://docs.aws.amazon.com/general/latest/gr/codeartifact.html) |
| Account IDs are not secret | [AWS account identifiers](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-identifiers.html) |
| uv explicit indexes, source pins, `authenticate`, credentials, lock file without credentials | [uv indexes](https://docs.astral.sh/uv/concepts/indexes/) |
| uv with CodeArtifact: address format, `aws` username, `uv publish` | [uv and AWS CodeArtifact](https://docs.astral.sh/uv/guides/integration/aws/) |
| GitHub Packages registries | [Introduction to GitHub Packages](https://docs.github.com/en/packages/learn-github-packages/introduction-to-github-packages) |
| Azure Artifacts 2 GiB free, then from $2 per GiB | [Azure DevOps pricing](https://azure.microsoft.com/en-us/pricing/details/devops/azure-devops-services/) and [What is Azure Artifacts?](https://learn.microsoft.com/en-us/azure/devops/artifacts/start-using-azure-artifacts?view=azure-devops) |
| Azure Artifacts version numbers permanently reserved | [Azure Artifacts key concepts](https://learn.microsoft.com/en-us/azure/devops/artifacts/artifacts-key-concepts?view=azure-devops) |
| `corporate-ai-sdk` not registered on PyPI | `https://pypi.org/pypi/corporate-ai-sdk/json` returned 404 |
