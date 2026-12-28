# Consumers install a downloaded release

Status: AUDITED

## Outcome

A new decision record, ADR 0002, says consumers install an SDK release by downloading its wheel from `corporate-ai-sdk-release` with the AWS CLI and pinning that file, so the registry address and the account ID never enter a consumer's Git. ADR 0001 points to it for the parts it replaces. `AGENTS.md` and the README describe the new method, and no longer accept the account ID in consumers' files. The SDK's code and pipeline do not change. The version rises to `0.2.1`, so the merge publishes a release with the same code.

## Out of scope

- The banking API's download script, pin, and docs: `banking-api:.cursor/specs/00003-pinned-sdk-release/spec.md`
- The banking API pipeline's read-only role and its permissions: 01B.06
- Any change to `src/`, `tests/`, `ci.yml`, `infrastructure/terraform/`, the registry, or `docs/adr/comparison.md`

## Reference

- User story: `AI-00031` (`user-stories/AI-00031-banking-api-installs-the-pinned-sdk-release.md`), roadmap increment 01B.14
- `docs/adr/0001-sdk-package-registry.md`: "How it works" (Installing), "Lock file and account ID", and "Decision" (Account ID)
- ADR format to mirror: `docs/adr/0001-sdk-package-registry.md`

## Contract

- `docs/adr/0002-consumers-install-a-downloaded-release.md`, status `Accepted`, dated 2026-12-27, user story `AI-00031`, roadmap 01B.14. It supersedes ADR 0001's Installing bullet, its "Lock file and account ID" section, and its Account ID decision. Everything else in ADR 0001 stands
- The install method it records, for every consumer:
  - `aws codeartifact get-package-version-asset --region us-east-2 --domain corporate-ai --repository corporate-ai-sdk-release --format pypi --package corporate-ai-sdk --package-version <release> --asset corporate_ai_sdk-<release>-py3-none-any.whl <folder>/<file>`, with no `--domain-owner`, so the account comes from the session
  - The consumer pins `corporate-ai-sdk==<release>` with a `path` source to that file, in a folder Git ignores. `uv.lock` records the relative path and the file's SHA-256, and `uv sync --locked` rejects a file with another hash
- The uv index `corporate-ai` stays only for trying a version in a throwaway consumer outside Git, as `AGENTS.md` describes today

## Compatibility

No code change: the public API, the wheel, and its contents stay as in `0.2.0`. `0.2.1` is a release with the same code, needed because every pull request raises the version. Consumers pinned to `0.2.0` are not affected.

## Business rules

- ADR 0002 records why: uv writes the registry address, and with it the account ID, into `uv.lock` even when `UV_INDEX` supplies it from the environment, and does not expand `${VAR}` in index URLs (`Parsed Url is not a valid Uri`). Today the account ID appears in no file, history, or recent pipeline log of the three repositories
- ADR 0002 records the checked failure modes: without a session, `NoCredentials: Unable to locate credentials`; for a release not in the repository, `ResourceNotFoundException`, `Package version not found in repo`; without the file, uv names the missing path; with an altered file, uv reports the hash mismatch. None falls back to PyPI, and no error message holds the account ID
- ADR 0002 keeps ADR 0001's access model: each consumer's pipeline role reads `corporate-ai-sdk-release` only. The role's exact actions are set and checked when 01B.06 creates it
- Costs and the $1.00 ceiling do not change: a download is one request, inside the estimate's 1,028 a month
- ADR 0001 gets a status line naming ADR 0002, and a one-line pointer in each superseded part, the uv index sentence in "Decision summary" included; its other text does not change
- No account ID, address, ARN, or token in any file, as today

## Acceptance checks

- ADR 0002 holds Context, Decision, Consequences, and the facts under Business rules. ADR 0001's status line and the three superseded parts point to it
- `AGENTS.md` and the README describe the downloaded wheel as the consumer install, the uv index only for throwaway consumers, and the rule "the account ID is allowed only in a throwaway consumer outside Git"
- With a session, `git grep` for the account ID finds no file, and `git grep -n "consumers' registry configuration" AGENTS.md README.md` finds nothing. ADR 0001 keeps its original wording, with the pointers
- The pull request: `checks` passes, Check version shows `0.2.0` and `0.2.1`, and the push run publishes `0.2.1.dev<N>`. After the merge, the push run on `main` releases `0.2.1`
- `git diff main --stat` lists only the files under Files

## Files

- `docs/adr/0002-consumers-install-a-downloaded-release.md`: new
- `docs/adr/0001-sdk-package-registry.md`: status line and three pointers
- `AGENTS.md`: ADR 0002 in Current folders; "Releases from main" and Contracts describe the consumer install; the account ID rule; this spec in the tree
- `README.md`: "Releases" and "Architecture decisions" name ADR 0002
- `pyproject.toml`, `uv.lock`: version `0.2.1`, with `uv version 0.2.1`
- `.cursor/specs/00007-platform-health-client/spec.md`: its post-merge results, as `PROGRESS.md` holds them for 01B.02
- Workspace: `PROGRESS.md`

## Approach

1. Spec 00007 is `AUDITED` and merged.
2. On a branch, `uv version 0.2.1`, then write ADR 0002 and the pointers in ADR 0001, then `AGENTS.md` and the README.
3. Run the offline checks, push, and open the pull request.
4. Leave it for review. After your audit, merge and check the `0.2.1` release; record those results in the next SDK spec's pull request.

Apply this spec before `banking-api:.cursor/specs/00003-pinned-sdk-release/spec.md`, so the decision exists before the banking API follows it.

## Results

Recorded on 2026-12-27, on the Mac, with uv `0.13.1`.

- Before writing ADR 0002, in throwaway projects outside Git, against `corporate-ai-sdk-release`: `UV_INDEX` installed the SDK but `uv.lock` held the real address in 3 lines; `${AWS_ACCOUNT_ID}` in the URL failed with `Parsed Url is not a valid Uri`. The download fetched `0.2.0` with SHA-256 `ea2c4490...`, the release run's hash; `uv.lock` held only the path and hash; an altered valid wheel failed `uv sync --locked` with the computed hash; a missing file was named; `9.9.9` failed with `ResourceNotFoundException`; no session failed with `NoCredentials`; `--with-editable ../corporate-ai-sdk` imported the sibling's `src/` for one command only. No message held the account ID
- ADR 0001 got 5 pointers instead of 4: its "Decision summary" also named the uv index
- Offline: Ruff lint `All checks passed!`, Ruff format `18 files already formatted`, Pyright `0 errors`, Pytest `24 passed`, Terraform format clean, and the try-it command printed `Hello from corporate-ai-sdk 0.2.1`
- `git grep` found the account ID in no file, and `consumers' registry configuration` in neither `AGENTS.md` nor `README.md`
- [Pull request #11](https://github.com/Mangamicker/corporate-ai-sdk/pull/11): push run #40 and pull request run #41 passed `checks`, with `0.2.1 is higher than the last release, 0.2.0, from main.` and `24 passed` in both Test and Test wheel. Run #40 published `0.2.1.dev40`, listed as `Published`; both skipped `publish-release`; the merge state was `CLEAN`. The account ID appears 0 times in either run's logs
- Audited on 2026-12-27. After the merge: to be recorded in the next SDK spec's pull request
