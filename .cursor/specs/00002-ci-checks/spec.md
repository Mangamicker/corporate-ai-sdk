# CI checks

## Outcome

A GitHub Actions workflow runs `uv sync --locked`, then Ruff lint, Ruff format check, Pyright, and Pytest on every pull request into `main` and every push to `main`. Each check is its own step, so a failure names the step and, for tests, the failing test. A repository ruleset on `main` lets a change in only through a squash-merged pull request whose `checks` job passed on a branch that is up to date with `main`. Nobody can push to `main` directly, force push to it, or delete it, the owner included.

## Out of scope

- Building the package, testing the built package, and dev versions on branch pushes: roadmap 01B.12
- Releases on merge to `main` and the version check: roadmap 01B.13
- Contract tests against the platform API: roadmap 01B.08
- Python versions other than 3.12, required reviews, CODEOWNERS, signed commits
- The platform's way of working; the banking API's pipeline and rule (01B.06)
- Any change to `src/`, `tests/`, `pyproject.toml`, or the local commands

## Reference

- User story: `AI-00023` (`user-stories/AI-00023-broken-sdk-changes-cannot-merge-into-main.md`)
- Roadmap increment 01B.09, SDK CI checks
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23: the SDK runs lint, type check, and tests on every pull request
- Workflow to mirror: the `checks` job in `corporate-ai-platform:.github/workflows/ci.yml` and `corporate-ai-platform:.cursor/specs/00008-ci-checks/spec.md`
- [Repository rulesets REST API](https://docs.github.com/en/rest/repos/rules)

## Contract

- File `.github/workflows/ci.yml`, workflow `name: CI`. Triggers: `pull_request` into `main`, `push` to `main`, with no path filters
- `permissions: contents: read` for the whole workflow. No `secrets.*` or `env` with private values
- Job `checks` on `ubuntu-24.04`, `timeout-minutes: 10`, steps as in the platform's `checks` job:

| Step | Uses or runs |
| --- | --- |
| Checkout | `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`, `persist-credentials: false` |
| Set up uv | `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`, `version: "0.13.1"`, `enable-cache: true` |
| Install | `uv sync --locked` (Python 3.12 from `.python-version`) |
| Lint, Format, Type check, Test | `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pytest` |

- Ruleset `main`, the record to recreate it. `target: branch`, `enforcement: active`, `conditions.ref_name.include: ["~DEFAULT_BRANCH"]`, `bypass_actors: []`, and these rules:

| Rule | Parameters |
| --- | --- |
| `pull_request` | `required_approving_review_count: 0`, `allowed_merge_methods: ["squash"]`, every other review option `false`, including `require_extra_approval_for_unattributed_changes`, which GitHub sets to `true` when omitted |
| `required_status_checks` | context `checks` from GitHub Actions (`integration_id: 15368`), `strict_required_status_checks_policy: true` |
| `non_fast_forward` | none: blocks force pushes |
| `deletion` | none: blocks deleting `main` |

- Results: the Checks tab and merge box of each pull request, the commit status on `main`, the Actions tab, and a `ci.yml` badge at the top of `README.md`

## Rollout and rollback

The workflow starts running when `ci.yml` reaches `main`. Its commit is the last direct push to `main`: the ruleset is created after that push run passes, and every later change, including this spec's results, goes through a pull request. To roll back the rule, set its `enforcement` to `disabled` or delete it with `gh api`; to roll back the workflow, delete `ci.yml` through a pull request after the rule is disabled. If GitHub Actions is down, nothing merges until it recovers; disabling the rule is the visible escape hatch.

## Security

- Read-only `GITHUB_TOKEN`, not kept in the Git config by checkout; `pull_request`, not `pull_request_target`, so fork pull requests get no secrets or write access
- Third-party actions pinned to a full commit SHA with the version as a comment
- The required check is tied to the GitHub Actions app, so a status posted by another app or token cannot satisfy it
- No bypass actors, so the owner's account cannot skip the rule either

## Business rules

- Steps run the exact commands from `AGENTS.md`. When a command changes there, it changes here in the same commit
- `uv` stays `0.13.1`, matching the local version
- `--locked` fails the run if `uv.lock` does not match `pyproject.toml`; the first failing step stops the job and later steps show as skipped
- No path filters: a required check that does not run would leave a pull request blocked forever, so every pull request, documentation only included, runs it
- Squash merge only, with the repository's current squash defaults, so a one-commit pull request lands on `main` as one commit with that commit's message
- `strict`: a pull request behind `main` must be updated and pass again before it merges, so `main` always holds a tested combination

## Acceptance checks

Before any `gh` write, `gh api user --jq .login` must print `Mangamicker`; otherwise stop and ask the user to run `gh auth switch -u Mangamicker`. Throwaway pull requests are titled "CI check, do not merge", are not drafts so their merge state is real, and are closed with `gh pr close --delete-branch`. A merge is attempted only after `gh pr view --json mergeStateStatus` shows `BLOCKED`.

- The workflow has `contents: read`, no secrets, and every `uses:` pinned to a 40-character SHA; the four local checks exit `0`
- The direct push of the real change to `main` runs `checks` with every step green, its check run's app ID is `15368`, and the badge shows passing
- `gh api repos/Mangamicker/corporate-ai-sdk/rulesets/<id>` matches the Contract table, with `bypass_actors` empty
- A direct push of an empty commit to `main` is rejected with `GH013`, and `origin/main` is unchanged
- Throwaway branch `ci-check-00002`, commit 1, a README-only change: `checks` runs and passes, and the merge state is `CLEAN`
- Commit 2, the greeting test expects `Hello from corporate-ai-sdk`: the run fails at `Test`, its log names `test_hello_names_sdk_and_installed_version`, the merge state is `BLOCKED`, and `gh pr merge --squash` is refused
- Commit 3, commit 2 reverted and an unused import added to `src/corporate_ai_sdk/__init__.py`: the run fails at `Lint`, later steps are skipped, and the merge is refused
- Commit 4, commit 3 reverted and `hello()` returning `__version__.split(".")`: the run fails at `Type check`, and the merge is refused
- This spec's results reach `main` through a pull request merged with `gh pr merge --squash` after `checks` passes

## Files

- `.github/workflows/ci.yml`: the workflow above
- `AGENTS.md`: `.github/workflows/ci.yml` in the current folders; a CI section with triggers, steps, and where results show; a "Changing main" section with the rule and the flow (branch, `gh pr create`, wait for `checks`, `gh pr merge --squash --delete-branch`, `git pull --ff-only`); the rules above; this spec in the tree
- `README.md`: the CI badge and a short "Continuous integration" section that says changes reach `main` only through a pull request whose checks passed

## Approach

1. Spec 00001 must be applied first; it is `AUDITED` and pushed.
2. Write `ci.yml`, update `AGENTS.md` and `README.md`, run the four local checks, and leave the changes unstaged on `main` for review.
3. After approval, commit with `create-commit` and push to `main` directly, the last direct push. Read the push run and its check run's app ID.
4. Confirm `gh` is `Mangamicker`, create the ruleset with `gh api -X POST repos/Mangamicker/corporate-ai-sdk/rulesets` using that app ID, read it back, and try the direct push.
5. Push `ci-check-00002` with commits 1 to 4 in turn and read each run. Close the pull request.
6. Record the ruleset ID and the run links here, and merge them through a pull request.

## Results

Recorded on 2026-12-13.

- Commit `22702b5`, the last direct push to `main`: [push run](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49206028823) passed every step; check run `checks` from `github-actions`, app ID `15368`
- Ruleset `main`, ID `29447880`, `enforcement: active`, `bypass_actors: []`, read back matching the Contract table
- A direct push of an empty commit to `main` was rejected with `GH013`: "Changes must be made through a pull request" and "Required status check "checks" is expected"; `origin/main` stayed `22702b5`
- Throwaway [pull request #1](https://github.com/Mangamicker/corporate-ai-sdk/pull/1) on `ci-check-00002`, closed without merging and its branch deleted:

| Commit | Run | Result | Merge state |
| --- | --- | --- | --- |
| 1, README only | [49206392917](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49206392917) | Every step passed | `CLEAN` |
| 2, broken greeting test | [49206477166](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49206477166) | Failed at `Test`: `test_hello_names_sdk_and_installed_version` | `BLOCKED`; merge refused |
| 3, unused import | [49206738282](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49206738282) | Failed at `Lint`: `F401`; later steps skipped | `BLOCKED`; merge refused |
| 4, `hello()` returns a list | [49206829553](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/49206829553) | Failed at `Type check`: `list[str]` not assignable to `str` | `BLOCKED`; merge refused |

Each refusal read "the base branch policy prohibits the merge".
