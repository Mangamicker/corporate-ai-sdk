# SDK release versions

## Outcome

Every pipeline run checks that the version in `pyproject.toml` is a plain release higher than the last release, inside the `checks` job that `main` requires, so a pull request that does not raise it cannot merge. On a push to `main`, `checks` builds and tests the wheel with that plain version, and a new `publish-release` job publishes exactly that tested wheel to `corporate-ai-sdk-release` as the release publisher role, through GitHub OIDC, and names the release and commit in the run's summary. A re-run leaves an existing release as it was. Branch pushes keep publishing dev versions, and this pull request raises the version to `0.1.1`, the first release.

## Out of scope

- The banking API installing a pinned release: 01B.14
- A changelog, Git tags or GitHub releases, and rules for which part of the version to raise: 14.08
- Deleting or replacing a release, any change to the roles' permissions, Python versions other than 3.12
- Any change to `src/` or the public API

## Reference

- User story: `AI-00027` (`user-stories/AI-00027-every-merge-to-main-publishes-an-sdk-release.md`), roadmap increment 01B.13
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23: every merge to `main` publishes an immutable SemVer release, whose version the pull request raises by hand and CI rejects if not higher than the last release
- [ADR 0001](../../../docs/adr/0001-sdk-package-registry.md): only the release role writes releases, only from `main`, and the 01B.13 check rejects a version not higher than the last release
- To mirror: spec 00005 and the `publish-dev` job in `.github/workflows/ci.yml`, with the same action pins
- Checked on 2026-12-21 without credentials: `git fetch --no-tags --depth=1 origin main` and `git fetch --no-tags --depth=2 origin <sha>` both work on the public repository, `tomllib` reads `project.version` from the fetched `pyproject.toml`, and `sort -V` orders `0.1.10` above `0.1.9`

## Contract

Terraform: `outputs.tf` gets `release_publisher_role_arn`, `sensitive = true`, the release publisher role's ARN. The plan changes no resource. GitHub repository secret `AWS_RELEASE_PUBLISHER_ROLE_ARN`, set with `terraform -chdir=infrastructure/terraform output -raw release_publisher_role_arn | gh secret set AWS_RELEASE_PUBLISHER_ROLE_ARN`, so the ARN is never printed.

`pyproject.toml` and `uv.lock`: version `0.1.1`, set with `uv version 0.1.1`.

Job `checks`, whose output `dev-version` becomes `version`:

| Step | Does |
| --- | --- |
| Check version | New, right after Set up uv. Takes the last release from `main`: on a push to `main`, the parent commit's `pyproject.toml` (`git fetch --depth=2 origin "$GITHUB_SHA"`); otherwise `main`'s current one (`git fetch --depth=1 origin main`). Fails unless `uv version --short` is a plain release such as `0.1.1` and sorts strictly higher with `sort -V`. Writes both versions to the summary |
| Build wheel | The plain release guard moves to Check version. On a push to `main` the version stays as it is; otherwise it gets `.dev$GITHUB_RUN_NUMBER` as today |
| Upload wheel | On every push, `main` included |

New job `publish-release`: `needs: checks`, `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`, `ubuntu-24.04`, 5-minute limit, `permissions: id-token: write` only, no checkout. The same steps as `publish-dev` with `RELEASE_VERSION`, `REPOSITORY: corporate-ai-sdk-release`, and `role-to-assume: ${{ secrets.AWS_RELEASE_PUBLISHER_ROLE_ARN }}`. Its last step, Record release, writes the version, commit, file, SHA-256, and `Released by this run` or `Already released, left unchanged` to the summary.

`publish-dev` reads `needs.checks.outputs.version`. Its condition and steps do not change, and its comment says the condition keeps `main` for `publish-release`.

## Cost

Within the ADR 0001 ceiling of $1.00 a month. Each merge stores one 2.5 KB release forever and makes about 5 CodeArtifact requests: for the ADR's 2 releases a month, under $0.001 without the free allowances. GitHub Actions minutes are free on public repositories.

## Security

- Only `publish-release` gets the release role's token and reads `AWS_RELEASE_PUBLISHER_ROLE_ARN`, and only on pushes to `main`, which the ruleset allows only through a merged pull request. It runs no repository code. `publish-dev` never reads that secret, and pull requests run neither job
- Check version fetches without credentials, because the repository is public and checkout keeps `persist-credentials: false`
- The same masking as `publish-dev`: the secret by GitHub, the account ID by the sign-in step, the token and address by `::add-mask::`
- The roles' permissions do not change. If AWS denies a step, stop and reopen spec 00004

## Rollout and rollback

Apply the output and set the secret before merging, or the merge's `publish-release` fails at sign-in. A failed `publish-release` leaves `main` merged with no release: fix the cause and re-run the run. Rollback: revert `ci.yml`, delete the secret and the output. A published release stays; only the engineer may delete one, and only by hand.

## Compatibility

The package's code and public API do not change. `0.1.1` sorts above every `0.1.0.dev<N>` and `0.1.1.dev<N>`. No consumer pins the SDK yet; 01B.14 adds the first.

## Business rules

- Every pull request raises the version, including one that changes only documentation or specs. The last release is the version on `main`, because every merge to `main` publishes it. `0.1.0` was never released, but it is the version on `main`, so the first release is `0.1.1`
- The check runs on every event, so the push run and the pull request run of one commit always agree on `checks`. A branch whose version is not raised fails `checks` and publishes no dev version: raise the version in the branch's first commit
- A branch behind `main` after another merge raised the version fails again until it is updated and raises above the new version, which the ruleset requires anyway
- On `main` the check compares with the parent commit, so a push that did not raise the version fails before anything is published. A re-run compares with the same parent, passes, and finds its release already published
- A release that already exists is never uploaded again, for the same reason as dev versions. The run reports `Already released, left unchanged` and succeeds
- A failing `publish-release` does not undo the merge. The ruleset requires only `checks`

## Acceptance checks

- Offline: the four Python checks pass with 3 tests, and the three Terraform commands pass. In a copy of the repository, Check version passes `0.1.1` against `0.1.0` and `0.1.10` against `0.1.9`, and fails `0.1.0` against `0.1.0`, `0.0.9` against `0.1.0`, and `0.1.1.dev1`
- Plan with the output: no resource changes. After apply: plan `No changes`, `terraform output` shows `<sensitive>`, and `gh secret list` shows `AWS_RELEASE_PUBLISHER_ROLE_ARN`
- The real pull request: its push and pull request runs pass `checks`, and the summary shows `0.1.0` and `0.1.1`. The push run publishes `0.1.1.dev<N>`, and neither run has `publish-release`
- Throwaway branch `ci-check-00006` from this branch, with a draft pull request: a README-only change with the version back at `0.1.0` fails Check version, and then `0.0.9` fails it. In both, the push run publishes no dev version and the merge state is `BLOCKED`. Closed with its branch deleted
- After the merge: the push run on `main` passes `checks` with the wheel version `0.1.1`, skips `publish-dev`, and `publish-release` publishes `0.1.1` with `Released by this run`. The release repository lists only `0.1.1`, as a wheel, and the dev repository gets no new version. Re-running every job reports `Already released, left unchanged`
- On the Mac, the documented steps install `0.1.1` from the release repository into a throwaway consumer, and `hello()` prints it
- The account ID appears in no run log of this spec, and `git grep` finds it in no file

## Files

- `.github/workflows/ci.yml`: Check version, the Build wheel and Upload wheel changes, the `version` output, the `publish-dev` comment and env, and the `publish-release` job
- `infrastructure/terraform/outputs.tf`: the release output
- `pyproject.toml`, `uv.lock`: version `0.1.1`
- `AGENTS.md`: the CI section, raising the version, releases from `main`, the second secret, installing a release, the CI rules, and this spec in the tree
- `README.md`: the CI and registry sections, and how to install a release
- `.cursor/specs/00005-sdk-dev-versions/spec.md`: its post-merge result, from push run #24 on `main`
- Workspace: `PROGRESS.md`, and the story's two notes on the first release and on branch dev versions

## Approach

1. Spec 00005 is `AUDITED` and merged.
2. On a branch, raise the version and add the output and the `ci.yml` changes. Run the offline checks and Check version's cases in a copy of the repository.
3. Sign in, plan, and show the summary. Apply after your OK, then set the secret.
4. Push and open the pull request. Run the throwaway branch.
5. Update the docs and leave the changes for review. After your audit, merge, check the push run on `main`, the re-run, and the install from the Mac, and record the results in the next SDK spec's pull request, because a pull request that only records results would itself have to raise the version.

## Results

Recorded on 2026-12-21, from the Mac signed in as `AccountFullAccessRole`, with every account ID masked.

- Offline: Ruff lint, Ruff format, Pyright, and Pytest passed with 3 tests, and Terraform format and validate passed. `uv version 0.1.1` changed `pyproject.toml` and the project's entry in `uv.lock`
- Check version, run from `ci.yml` against local throwaway repositories standing in for the runner's shallow checkout: passed `0.1.1` against `0.1.0` and `0.1.10` against `0.1.9` on a branch or pull request, and `0.1.1` over a parent at `0.1.0` on `main`. Failed `0.1.0` against `0.1.0`, `0.0.9` against `0.1.0`, and `0.1.1.dev1`, and on `main` `0.1.1` over `0.1.1` and `0.1.9` over `0.2.0`. `0.1.01` passed as `0.1.1`, because `uv version --short` normalizes it. Build wheel gave `corporate_ai_sdk-0.1.1-py3-none-any.whl` for a push to `main` and `corporate_ai_sdk-0.1.1.dev42-py3-none-any.whl` for a branch
- Plan: only `+ release_publisher_role_arn = (sensitive value)`. Apply: `0 added, 0 changed, 0 destroyed`. Afterwards plan `No changes`, `terraform output` shows both outputs `<sensitive>`, and `gh secret list` shows `AWS_DEV_PUBLISHER_ROLE_ARN` and `AWS_RELEASE_PUBLISHER_ROLE_ARN`
- [Pull request #8](https://github.com/Mangamicker/corporate-ai-sdk/pull/8): push run [#25](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50956456563) passed `checks`, with `0.1.1 is higher than the last release, 0.1.0, from main.`, published `0.1.1.dev25`, and skipped `publish-release`. Pull request run [#26](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50956490071) passed `checks` and skipped both publishing jobs. The merge state was `CLEAN`, and the release repository held 0 packages
- Throwaway [pull request #9](https://github.com/Mangamicker/corporate-ai-sdk/pull/9) on `ci-check-00006`: a README-only change with the version back at `0.1.0` failed push run [#27](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50956743404) and pull request run [#28](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50956752374) at Check version. `0.0.9` failed runs [#29](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50956883788) and [#30](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50956891076) at Check version with `The version in pyproject.toml, 0.0.9, must be higher than the last release, 0.1.0, from main.` Both publishing jobs were skipped each time, the dev repository gained no version, and the merge state was `BLOCKED`. It was closed and its branch deleted
- The account ID appears 0 times in the logs of runs #25 to #30, and `git grep` finds it in no file
- After the merge as `fda54d3`: push run [#33](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50958041838) on `main` passed `checks` with `0.1.1 is higher than the last release, 0.1.0, from the parent commit on main.`, skipped `publish-dev`, and `publish-release` reported `0.1.1: Released by this run.`, SHA-256 `3e36e93757e8eb85545874b97d7a85f42035da649764b2eae26dae55bb8c6f6f`. The release repository listed only `0.1.1` `Published`, and the dev repository gained no version. Deleting `sdk-release-versions` started no run
- Re-running every job of run #33 rebuilt a wheel with the same SHA-256 and reported `0.1.1: Already released, left unchanged.` The release repository still listed only `0.1.1`
- Throwaway consumer on the Mac pinned to `0.1.1` in the release repository: `uv lock --no-cache` recorded it from the release repository's CodeArtifact address, and `uv run` printed `Hello from corporate-ai-sdk 0.1.1`. The consumer folder was deleted
- The account ID appears 0 times in the logs of runs #31 to #33, the re-run of #33 included, and `git grep` finds it in no file. Recorded with spec 00007, because every pull request into `main` raises the version
