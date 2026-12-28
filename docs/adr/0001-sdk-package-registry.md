# 0001. SDK package registry and access model

- Status: Accepted. Installing and the account ID are superseded by [ADR 0002](0002-consumers-install-a-downloaded-release.md)
- Date: 2026-12-14
- User story: `AI-00024`, roadmap increment 01B.10
- Options compared: [comparison.md](comparison.md)

Every amount is **estimated, not billed**, in USD, for `us-east-2`, without credits.

## Decision summary

Publish the SDK to **AWS CodeArtifact**, in one domain with two repositories: `<dev-repository>` for dev versions and `<release-repository>` for releases. Each repository has its own GitHub OIDC publisher role, and no pipeline can delete a version. Consumers pin the SDK to the release repository as an explicit uv index, so every other package still comes from PyPI (superseded: consumers install a downloaded release, see [ADR 0002](0002-consumers-install-a-downloaded-release.md)). The registry costs about $0.01 a month without free allowances, $0.00 with them, and nothing while idle. The monthly ceiling is **$1.00**.

## Context

Nothing publishes the SDK today. A consumer can only install it from the sibling folder on a developer's machine. Section 23 of the master reference asks for a dev version on every branch push (01B.12), an immutable release on every merge to `main` (01B.13), and pinned released wheels from a private registry in CI and PROD (01B.14). Only the SDK resolves from that registry, and every other package comes from PyPI.

The SDK's source code is public on GitHub. The wheel is 2.3 KB and the sdist 18.8 KB. The scenario in the comparison assumes 30 dev versions and 2 releases a month, and 300 installs a month.

## Account check

The IAM policy simulator, with `aws:RequestedRegion=us-east-2`, allows every CodeArtifact, STS, and IAM action this design needs, also by the organization. `aws codeartifact list-domains` answers in `us-east-2` on the free plan. The full list is in the comparison.

## How it works

- **Domain:** one CodeArtifact domain, encrypted with the AWS-managed key `aws/codeartifact`. A customer managed key would cost $1 a month.
- **Repositories:** `<dev-repository>` and `<release-repository>`, with no external connection to PyPI. On the first publish, CodeArtifact sets the SDK to `publish=ALLOW, upstream=BLOCK`.
- **Publishing:** the SDK pipeline signs in through GitHub OIDC, requests a 15-minute token, and runs `uv publish` with `UV_PUBLISH_USERNAME=aws` and the token as the password.
- **Installing:** consumers declare the release repository as an explicit uv index with `authenticate = "always"`, and pin `corporate-ai-sdk` to it in `tool.uv.sources`. Credentials come from `UV_INDEX_<NAME>_USERNAME=aws` and `UV_INDEX_<NAME>_PASSWORD`, never from a file. Superseded by [ADR 0002](0002-consumers-install-a-downloaded-release.md): consumers download the release wheel and pin the file.

## Access model

| Principal | Trusted for | May do |
| --- | --- | --- |
| Dev publisher role | Pushes to any branch of `corporate-ai-sdk` | Publish and read in `<dev-repository>` only |
| Release publisher role | Pushes to `main` of `corporate-ai-sdk` only | Publish, read, and list versions in `<release-repository>` only |
| Each consumer's pipeline role, starting with the banking API | That consumer's repository | Read `<release-repository>` only |
| Platform engineer, `aws login` session | The Mac | Everything; the only principal that can delete a version, as a manual break-glass step |

Pull requests, tags, environments, and forks get a different OIDC subject, or no token, so they publish nothing. No pipeline role gets a delete, dispose, origin-control, or policy action.

## Releases and dev versions

- A file that already exists cannot be republished with different content (HTTP 409).
- Only the release role writes to the release repository, and only from `main`. The 01B.13 check rejects a version not higher than the last release.
- Consumers' `uv.lock` pins each file's hash, so a file added to an existing version later never changes a locked install.
- Dev versions are not cleaned up automatically. A year of them takes 7.6 MB, $0.0004 a month. The engineer deletes old ones by hand. Revisit if storage passes 1 GB.

## Lock file and account ID

Superseded by [ADR 0002](0002-consumers-install-a-downloaded-release.md): consumers' files hold no registry address.

uv requires the registry address in the consumer's `pyproject.toml`, and records it in `uv.lock`:

```text
https://<domain>-<account-id>.d.codeartifact.us-east-2.amazonaws.com/pypi/<release-repository>/simple/
```

The host name contains the AWS account ID, and CodeArtifact has no custom domains. See Decision for how this is handled.

## Ownership

The SDK repository gets its own Terraform root, `infrastructure/terraform/`, in 01B.11. It owns the domain, both repositories, and both publisher roles, with its state in the existing state bucket under the key `sdk/terraform.tfstate`. It reads the GitHub OIDC provider with a data source, so the platform stays the provider's only owner. Each consumer's reader role belongs to that consumer's Terraform.

## Costs

| Item | Monthly |
| --- | ---: |
| Fixed: domain, repositories, roles, AWS-managed key | 0.00 |
| Requests, 1,028 a month | 0.0051 |
| Storage after 12 months, 1.1 MB | 0.0001 |
| Data transfer out, about 1 MB | 0.0001 |
| KMS requests | 0.0031 |
| **Total without free allowances** | **about 0.01** |
| Idle | 0.00 |

Always-free allowances, shown apart: CodeArtifact gives 2 GB and 100,000 requests a month, data transfer gives 100 GB a month, and KMS gives 20,000 requests a month. With them, the total is 0.00.

The ceiling is $1.00 a month, 100 times the scenario. It covers a much busier month, or forgotten dev versions, without a new review. The AWS budget from FIN-01 covers the account.

## Out of scope

- Creating the domain, repositories, and roles (01B.11)
- Publishing dev versions and trimming the sdist (01B.12)
- Releases and the version check (01B.13)
- The banking API's reader role and pinned install (01B.14)

## Decision

Accepted by the product owner on 2026-12-14, as recommended:

- **Registry:** AWS CodeArtifact in `us-east-2`, one domain with `<dev-repository>` and `<release-repository>`, the AWS-managed key, and no external connection.
- **Access model:** the table above. Pipelines use only GitHub OIDC and short-lived tokens, and no pipeline can delete a version.
- **Private:** the packages stay private although the source code is public, so only IAM principals can install them and dev versions are never a public download.
- **Account ID:** accepted in consumers' registry configuration, `pyproject.toml` and `uv.lock`, and nowhere else. Records, specs, and logs keep excluding it. Superseded by [ADR 0002](0002-consumers-install-a-downloaded-release.md): never in consumers' files.
- **Ceiling:** $1.00 a month for the registry. Any other paid resource needs its own approval.

## Consequences

- 01B.11 adds Terraform to the SDK repository, with no fixed monthly cost.
- 01B.12 and 01B.13 add OIDC sign-in to the SDK pipeline, which today has no AWS access and no `id-token` permission.
- Every consumer needs the AWS CLI and a short-lived token to install the SDK, also on the Mac.
- Installing a dev version means pointing uv at the dev repository explicitly. Consumers' committed configuration points only at releases.

## Sources

Listed in [comparison.md](comparison.md#sources).
