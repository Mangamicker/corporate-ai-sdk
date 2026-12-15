# Package registry cost comparison

## Outcome

`docs/adr/0001-sdk-package-registry.md` records where the SDK's packages are published, who may publish or install them, the costs, and the product owner's dated decision. `docs/adr/comparison.md` compares every option for privacy, how only the SDK resolves from the registry, credentials, immutability, cost, and what this account allows. No AWS or Azure resource is created, and no code, package, or pipeline changes.

## Out of scope

- Creating the registry, its roles, or any resource (01B.11)
- Publishing dev versions (01B.12) and releases with the version check (01B.13)
- The banking API repository (01B.03) and its pinned install (01B.14)
- SemVer, changelog, and deprecation rules (14.08), and the platform's image registry, which is decided

## Reference

- User story: `AI-00024` (`user-stories/AI-00024-approve-the-sdk-package-registry-and-access-model.md`)
- Roadmap increment 01B.10. `BANKING_AI_PLATFORM_SPEC_v2.md` sections 1, 6, 23 (Local integration, Independent CI/CD), and 24
- Record to mirror: `corporate-ai-platform:docs/adr/0001-platform-compute-and-networking.md`, `corporate-ai-platform:docs/adr/comparison.md`, and `corporate-ai-platform:.cursor/specs/00013-compute-cost-comparison/spec.md`
- GitHub OIDC to reuse: the provider and the `sub` format in `corporate-ai-platform:infrastructure/terraform/github_oidc.tf` and its `AGENTS.md`
- Checked while writing this spec, on 2026-12-13:
  - GitHub Packages supports npm, RubyGems, Maven, Gradle, Docker, and NuGet, not Python ([source](https://docs.github.com/en/packages/learn-github-packages/introduction-to-github-packages))
  - CodeArtifact bills $0.05 per GB-month and $0.05 per 10,000 requests, with 2 GB and 100,000 requests a month always free (third-party summaries; the official page lists no figures in text, so the record takes them from the Price List API)
  - A CodeArtifact token needs `codeartifact:GetAuthorizationToken` and `sts:GetServiceBearerToken`, lasts 15 minutes to 12 hours (12 by default), and `--duration-seconds 0` ties it to the role session. `aws codeartifact login` does not support uv
  - Package origin controls set `publish=ALLOW, upstream=BLOCK` on a package whose first version is published directly, so a same-named PyPI package cannot enter that repository
  - CodeArtifact's IAM resource is the package, with no version in the ARN. A role allowed to publish or delete in a repository can do it for every version, so separating dev versions from releases needs separate repositories

## Contract

The record has two files, as the platform's did. The ADR holds the chosen option; `comparison.md` holds every option and check. Together they hold:

| Section | Holds |
| --- | --- |
| Context | The wheel and sdist sizes measured with `uv build`. Publishers and readers. Region `us-east-2`. Scenario: 30 dev versions and 2 releases a month, dev versions kept 30 days, 300 installs a month from GitHub-hosted runners and the Mac, and the requests each install makes |
| Options | One row each: CodeArtifact with one repository, CodeArtifact with separate dev and release repositories, Azure Artifacts, a locally built wheel, a Git tag install, and public PyPI as a reference for what public exposes. GitHub Packages as not viable, with the source. Columns: private, immutable releases, installable dev versions, short-lived credentials only, fixed, variable, and idle cost, scenario total, limitations |
| Privacy | What a private registry protects while the source is public, and whether anyone on the internet can install a dev version from each option |
| Resolution | The uv configuration for each option, with the registry marked explicit so only the SDK resolves from it. How a same-named PyPI package is kept out, what an unreachable registry does, and why the registry does or does not proxy PyPI |
| Access model | A table of each principal (dev publisher, release publisher, banking API pipeline, deployment build, the engineer's `aws login` session) against each action (publish dev, publish release, delete dev, delete release, install). The OIDC `sub` each pipeline role trusts, token lifetime, and how uv receives the token |
| Retention | Whether republishing an existing version is rejected, who can delete what, how old dev versions are cleaned up, and their cost without cleanup |
| Lock file | The registry address shape in a consumer's `pyproject.toml` and `uv.lock`, with placeholders, the part that identifies the account, and how that is handled |
| Ownership | Which repository's Terraform owns the registry and its roles, and how it reaches the OIDC provider the platform owns |
| Account check | Each action, the method, and the result (see Business rules) |
| Other criteria | Operational effort, how to stop all costs, learning value, and the fit with 01B.11 to 01B.14 |
| Recommendation and Decision | Registry, repositories, access model, monthly ceiling; then accepted, rejected, or changed, with the date |
| Sources | Each price and limit, with its URL and the date checked |

## Cost

$0. The Price List API, the IAM policy simulator, `uv build`, and `codeartifact list-domains` are free.

## Security

- Only read-only calls: `iam simulate-principal-policy`, `pricing get-products`, and `codeartifact list-domains`
- No account ID, ARN, token, or credential in the record. Print the caller ARN only to pass it to the simulator
- Build output stays in `dist/`, which Git ignores

## Rollout and rollback

N/A. This adds documentation only. To roll back, delete `docs/adr/` and its links.

## Business rules

- Simulate with the signed-in role: `codeartifact:CreateDomain`, `CreateRepository`, `GetAuthorizationToken`, `GetRepositoryEndpoint`, `ReadFromRepository`, `PublishPackageVersion`, `PutPackageOriginConfiguration`, `ListPackageVersions`, `DeletePackageVersions`, and `PutRepositoryPermissionsPolicy`; `sts:GetServiceBearerToken`; `iam:CreateRole` and `iam:PutRolePolicy`. Take exact names from the service authorization reference. An option that needs a denied action is not viable
- Run `aws codeartifact list-domains --region us-east-2` to confirm the service answers on the free plan, and confirm `us-east-2` in the AWS regional services list
- Prices for `us-east-2` from the Price List API, or the public price list files if it is denied. Azure prices from its pricing page. Exclude credits, show always-free allowances on their own line, and label every amount as estimated. Include data transfer to GitHub-hosted runners
- Only a push to `main` may publish a release. A push to any branch may publish only a dev version. Pull requests and forks publish nothing. No pipeline role may delete a release
- The recommendation favors the lowest idle cost and justifies every fixed cost it keeps
- If a fact in Reference turns out wrong, the record follows the source and says what changed

## Acceptance checks

- The record has every Contract section and Options row. Each total can be recomputed from the Context scenario and the Sources
- The access model table shows that no branch other than `main` can publish a release, that pull requests and forks publish nothing, and that no pipeline role can delete a release
- The recommended option uses only short-lived credentials, keeps PyPI packages out, and needs no denied action
- `grep -rE '[0-9]{12}|arn:aws' docs/adr/` finds nothing
- `aws codeartifact list-domains --region us-east-2` returns the same domains before and after
- The four checks in `AGENTS.md` pass, and the changes reach `main` through a pull request whose `checks` passed
- The Decision section holds the product owner's answer and its date

## Files

- `docs/adr/0001-sdk-package-registry.md`: new
- `docs/adr/comparison.md`: new, the options compared
- `AGENTS.md`: the `docs/adr/` folder, a link to the ADR, and this spec in the tree
- `README.md`: a short "Architecture decisions" section linking the ADR and the comparison
- Workspace: `PROGRESS.md`

## Approach

1. Spec 00002 is `AUDITED`. Sign in with `aws login --profile aws-tech-learn`.
2. Run `uv build` and record the sizes. Run the account checks and gather prices and limits, recording each source.
3. Write the record and compute the scenario. Ask the product owner for the decision and record it.
4. Update `AGENTS.md`, `README.md`, and `PROGRESS.md`, run the acceptance checks, and leave the changes unstaged for your audit.
5. After approval, commit on a branch with `create-commit` and merge through a pull request.
