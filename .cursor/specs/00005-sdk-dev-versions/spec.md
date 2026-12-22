# SDK dev versions

## Outcome

Every pipeline run builds the SDK's wheel with a dev version, checks that it holds only the package, installs it into a clean environment outside the source tree, and runs the tests against that installed copy, all inside the `checks` job that `main` requires. On a push to a branch other than `main`, a new `publish-dev` job publishes exactly that tested wheel to `corporate-ai-sdk-dev` as the dev publisher role, through GitHub OIDC, and names the version and commit in the run's summary. Pull requests and pushes to `main` publish nothing. A re-run leaves an already published version as it was. Only the wheel is published, never a source package.

## Out of scope

- Releases from `main`, the release role's secret, and the check that rejects a version that was not raised: 01B.13
- The banking API's pinned install: 01B.14
- Automatic cleanup of dev versions, any change to the roles' permissions, Python versions other than 3.12
- Any change to `src/`, the public API, `uv.lock`, or the version in `pyproject.toml`

## Reference

- User story: `AI-00026` (`user-stories/AI-00026-every-branch-push-publishes-an-sdk-dev-version.md`), roadmap increment 01B.12
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23: test the actual wheel before publication, and every branch push publishes a dev version
- [ADR 0001](../../../docs/adr/0001-sdk-package-registry.md) and the [comparison](../../../docs/adr/comparison.md#context), which leave the source package decision here. Spec 00004 for the registry, the roles, and the hand steps
- To mirror: `corporate-ai-platform:.github/workflows/ci.yml`, whose `publish` job pushes only the artifact its tests checked, and its action pins: `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`, `actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2`, `aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e # v6.3.2`
- Checked on 2026-12-14 in a copy of the repository: the wheel steps below build `corporate_ai_sdk-0.1.0.dev7-py3-none-any.whl` holding only `corporate_ai_sdk/` and its `dist-info`, the clean environment imports it from its own `site-packages` with `__version__` `0.1.0.dev7`, and the tests pass. Two builds gave the same SHA-256. uv 0.13.1 has `uv export --prune` and `uv publish --trusted-publishing never`

## Contract

Terraform: new `outputs.tf` with `dev_publisher_role_arn`, `sensitive = true`, the dev publisher role's ARN. The plan changes no resource. GitHub repository secret `AWS_DEV_PUBLISHER_ROLE_ARN`, set with `terraform -chdir=infrastructure/terraform output -raw dev_publisher_role_arn | gh secret set AWS_DEV_PUBLISHER_ROLE_ARN`, so the ARN is never printed.

`ci.yml` triggers: `pull_request` into `main`, unchanged, and `push` to `branches: ["**"]` instead of `[main]`. Tag pushes run nothing. Workflow permissions stay `contents: read`.

Job `checks` gets outputs `dev-version` and `wheel-sha256`, and four steps after Test:

| Step | Does |
| --- | --- |
| Build wheel | Fails unless `uv version --short` is a release such as `0.1.0`. Sets `<version>.dev$GITHUB_RUN_NUMBER` with `uv version --frozen`, runs `uv build --wheel --out-dir "$RUNNER_TEMP/dist"`, and writes the version, file name, and SHA-256 to the outputs and the summary |
| Check wheel contents | Fails if `unzip -Z1` lists any entry outside `corporate_ai_sdk/` and `corporate_ai_sdk-<version>.dist-info/` |
| Test wheel | `uv export --frozen --only-group dev --no-hashes --no-emit-project --prune ruff --prune pyright` into `$RUNNER_TEMP`, `uv venv` and `uv pip install` that list and the wheel into `$RUNNER_TEMP/wheel-env`, fails unless `python -P` imports `corporate_ai_sdk` from that environment with `__version__` equal to the dev version, then runs `python -P -m pytest -p no:cacheprovider` |
| Upload wheel | Only on a push to a branch other than `main`: artifact `sdk-wheel`, the one `.whl`, `if-no-files-found: error`, `retention-days: 1`, `overwrite: true` so a re-run replaces it |

New job `publish-dev`: `needs: checks`, `if: github.event_name == 'push' && github.ref != 'refs/heads/main'`, `ubuntu-24.04`, 5-minute limit, `permissions: id-token: write` only, no checkout. Steps:

| Step | Does |
| --- | --- |
| Download wheel | `sdk-wheel` into `$RUNNER_TEMP/dist` |
| Check wheel | Fails unless there is exactly one file, named for `checks`' `dev-version`, whose SHA-256 equals `wheel-sha256` |
| Set up uv | The same pin, `0.13.1`, cache off |
| Sign in to AWS | `role-to-assume: ${{ secrets.AWS_DEV_PUBLISHER_ROLE_ARN }}`, `us-east-2`, 900 seconds, `role-session-name: github-${{ github.run_id }}`, `mask-aws-account-id: true` |
| Check published | `list-package-versions` on `corporate-ai-sdk-dev`, output `published` true when the version exists. A missing package counts as false |
| Publish | Only when not published. Token from `get-authorization-token --duration-seconds 0`, which ends with the 15-minute session, and the address from `get-repository-endpoint`, both passed to `::add-mask::` and kept in that step's shell. `uv publish --trusted-publishing never --publish-url <address>` with `UV_PUBLISH_USERNAME=aws` and the token as `UV_PUBLISH_PASSWORD` |
| Record dev version | Fails unless the version's status is `Published`. Writes version, commit, branch, file, SHA-256, and `Published by this run` or `Already published, left unchanged` to the summary |

`tests/unit/test_package.py` gets one test: `py.typed` ships inside the installed package, so the wheel test proves the wheel carries it.

## Cost

Within the ADR 0001 ceiling of $1.00 a month. Each published dev version makes about 5 CodeArtifact requests and stores 2.5 KB: for 30 a month, under $0.001 without the free allowances, $0.00 with them. GitHub Actions minutes and artifacts are free on public repositories.

## Security

- Only `publish-dev` gets `id-token: write` and reads `AWS_DEV_PUBLISHER_ROLE_ARN`, only on branch pushes, and it runs no repository code. `checks` keeps `contents: read`, no secrets, and checkout with `persist-credentials: false`. Pull requests never run `publish-dev`, and forks get neither a token nor the secret
- A push to `main` would match the role's trust, so the `if` is what keeps `main` out until 01B.13
- The secret is masked by GitHub, the account ID by the sign-in step, and the token and address by `::add-mask::`. The token is never written to `$GITHUB_ENV`, an output, or a file
- Anyone with write access can change the workflow on a branch and publish to the dev repository. Today that is only the owner, and the role still cannot reach the release repository or delete anything
- The role's permissions do not change. If AWS denies a step, stop and reopen spec 00004 instead of widening the role

## Rollout and rollback

Apply the output and set the secret before the branch's first push, or `publish-dev` fails at sign-in. Rollback: revert `ci.yml`, delete the secret, delete the output, and delete published dev versions by hand. The registry and the roles stay.

## Compatibility

The package's code and public API do not change. Dev versions follow PEP 440 and sort below the release of the same base version, so `0.1.0.dev42` is lower than `0.1.0`. uv installs one only when the requirement names it exactly. Consumers' committed configuration points only at the release repository.

## Business rules

- Dev version: `<version in pyproject.toml>.dev<run number>`. The run number is shared by push and pull request runs, grows with every run, and stays the same on a re-run, so numbers have gaps and a later push always sorts higher. A version in `pyproject.toml` that is not a plain release fails Build wheel. Raise the version on the branch first so its dev versions sort above the last release
- Only the wheel is published. It is `py3-none-any` with no dependencies, so it installs everywhere 3.12 runs. Hatchling's source package holds every tracked file, including `AGENTS.md`, `.cursor/specs/`, and `.github/`, and trimming it would add build settings that no consumer needs
- `publish-dev` publishes only the wheel `checks` tested, verified by its SHA-256, and never builds its own
- A version that already exists is never uploaded again, because the unpinned build backend can produce different bytes later and the registry would reject them. The run reports it as already published and succeeds
- A push to a branch with an open pull request starts two runs. Both build and test, and only the push run publishes
- A failing `publish-dev` does not block merging, because the ruleset requires only `checks`

## Acceptance checks

- Offline: the four Python checks pass with 3 tests, and the three Terraform commands pass
- Plan with the output: no resource changes. After apply: plan `No changes`, `terraform output` shows `(sensitive value)`, and `gh secret list` shows `AWS_DEV_PUBLISHER_ROLE_ARN`
- The real pull request: `checks` passes with the four new steps, and its run has no `publish-dev`. The branch's push run publishes `0.1.0.dev<N>`, and the summary shows the version, commit, and SHA-256. `list-package-versions` shows it `Published`
- A second push to the branch publishes a higher dev version. Re-running the first push run's failed and successful jobs succeeds with `Already published, left unchanged`, and the version count stays the same
- Throwaway branch `ci-check-00005`, one commit at a time, with a draft pull request: excluding `py.typed` from the wheel passes Test, which uses the editable install, and fails Test wheel on the `py.typed` test. An unused import fails Lint. In both, the push run skips `publish-dev`, no version is added, and the merge state is `BLOCKED`. Closed with its branch deleted
- After the merge, the push run on `main` passes `checks` with the new steps and skips `publish-dev`, and no version is added. Deleting the merged branch starts no run
- On the Mac, the documented steps install the version from a run's summary into a throwaway consumer, and `hello()` prints it
- The real account ID appears in no run log (`gh run view <id> --log` searched for it), and `git grep` finds it in no file. The release repository holds no package

## Files

- `infrastructure/terraform/outputs.tf`: new
- `.github/workflows/ci.yml`: the triggers, the four `checks` steps and outputs, and the `publish-dev` job
- `tests/unit/test_package.py`: the `py.typed` test
- `AGENTS.md`: folders, the `outputs.tf` entry, the CI section with the new steps and job, the dev version scheme, the wheel-only decision, how to read a run's version and install it, the secret, the CI rules that change (secrets, `id-token`), and this spec in the tree
- `README.md`: the CI section, and how to install a dev version from a run's summary
- Workspace: `PROGRESS.md`

## Approach

1. Spec 00004 is `AUDITED`.
2. On a branch, add the output, the test, and the `ci.yml` changes. Run the offline checks and the wheel steps locally in a copy of the repository.
3. Sign in, plan, and show the summary. Apply after your OK, then set the secret.
4. Push and open the pull request. Run the second push, the re-run, the throwaway branch, and the install from the Mac.
5. Update the docs and leave the changes for review. After your audit, merge, check the push run on `main`, and record the results here.

## Results

Recorded on 2026-12-14, from the Mac signed in as `AccountFullAccessRole`, with every account ID masked.

- Offline: Ruff lint, Ruff format, Pyright, and Pytest passed with 3 tests, and Terraform format, init, and validate passed. In a copy of the repository the wheel steps built `0.1.0.dev7` holding only `corporate_ai_sdk/` and its `dist-info`, imported it from the clean environment, and passed the tests. Excluding `__init__.py` also broke the editable install, so the throwaway check excludes `py.typed` instead
- Plan: only `+ dev_publisher_role_arn = (sensitive value)`, no resource changes. After apply: plan `No changes`, `terraform output` shows `<sensitive>`, and `gh secret list` shows `AWS_DEV_PUBLISHER_ROLE_ARN`
- [Pull request #6](https://github.com/Mangamicker/corporate-ai-sdk/pull/6): pull request runs [#15](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49456625227) and [#17](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49457044151) passed `checks` and skipped `publish-dev`, and the merge state is `CLEAN`
- Push run [#14](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49456599145) published `0.1.0.dev14`, SHA-256 `7acd9aa7b63303421587b446d86b6f7e0cde4dcd32dafcdb885120b5d6e161c2`, `Published by this run`. The second push, run [#16](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49457037545), published `0.1.0.dev16`, SHA-256 `4042726fe6ad5ba44a2d3c7bb58b8f29c9db36c9d255e117afb226be73ce54b8`. `list-package-versions` shows both `Published`
- Re-running every job of run #14 rebuilt a wheel with the same SHA-256 and reported `0.1.0.dev14: Already published, left unchanged`. The dev repository still holds two versions
- Throwaway [pull request #7](https://github.com/Mangamicker/corporate-ai-sdk/pull/7) on `ci-check-00005`: excluding `py.typed` from the wheel failed push run [#18](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49457315681) and pull request run [#19](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49457322865) at `Test wheel` after Test passed. An unused import failed runs [#20](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49457426157) and [#21](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49457433457) at `Lint`. `publish-dev` was skipped each time, no version was added, and the merge state was `BLOCKED`. It was closed and its branch deleted, and the deletion started no run
- Throwaway consumer on the Mac, with uv 0.13.1, pinned to `0.1.0.dev16` from run #16: `uv lock --no-cache` recorded it from the dev repository's CodeArtifact address, and `uv run` printed `Hello from corporate-ai-sdk 0.1.0.dev16`. The consumer folder was deleted
- The account ID appears 0 times in the logs of runs #14 to #21, the re-run of #14 included, and `git grep` finds it in no file. The release repository holds 0 packages
- After the merge as `1a60572`: push run [#24](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50953641864) on `main` passed `checks` with the four new steps and skipped `publish-dev`. The dev repository still listed `0.1.0.dev14`, `0.1.0.dev16`, and `0.1.0.dev22`, and the release repository 0 packages. Deleting `sdk-dev-versions` started no run. Recorded with spec 00006, because by then every pull request into `main` raises the version
