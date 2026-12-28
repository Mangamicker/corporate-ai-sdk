# Platform health client

## Outcome

The SDK's public API has `PlatformClient`, created with the platform's address, whose `health()` calls `GET /health` and returns a typed `HealthStatus`. Every failure raises one of four SDK errors, and every call has a timeout. The client uses only Python's standard library, so the wheel keeps no dependencies. Its tests run against a stand-in server on the loopback interface, with no network and no platform. The version rises to `0.2.0`, so the merge publishes a release that holds the client.

## Out of scope

- Calling the platform in PROD with SigV4: 02.08, or 01B.07 if it needs it
- The banking API using the client: 01B.04. Checking against the platform's OpenAPI: 01B.08
- Retries, tracing, async calls, connection reuse, and any endpoint other than `/health`
- Any change to `corporate-ai-platform`

## Reference

- User story: `AI-00028` (`user-stories/AI-00028-sdk-checks-the-local-platform-health.md`), roadmap increment 01B.02
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23: thin SDK for authentication, contracts, errors, and tracing; the platform owns the API
- The platform's contract, `corporate-ai-platform:src/api/health.py`: `GET /health`, no authentication locally, `200` with `{"status":"ok"}`, schema `HealthResponse` with `status: Literal["ok"]`. Local run: `uv run uvicorn api.main:app --port 8001` in `corporate-ai-platform`
- Section 23's SDK tree lists `client.py` and `exceptions/`; this spec creates `client.py` and `exceptions.py`, a single module until more errors need a package

## Contract

New public names in `corporate_ai_sdk.__all__`, next to `__version__` and `hello`:

| Name | Shape |
| --- | --- |
| `PlatformClient(base_url: str, *, timeout: float = 5.0)` | `base_url` is `http` or `https` with a host, and may hold a path prefix such as `/prod`; one trailing `/` is dropped. Raises `ValueError` for any other address or a `timeout` that is not above 0 |
| `PlatformClient.health() -> HealthStatus` | `GET <base_url>/health` with `Accept: application/json` and `User-Agent: corporate-ai-sdk/<version>` |
| `HealthStatus` | Frozen dataclass, `status: Literal["ok"]` |
| `PlatformError(Exception)` | Base of every SDK error |
| `PlatformConnectionError(PlatformError)` | Nothing answered with HTTP at the address, such as a refused connection, an unknown host, or an answer that is not valid HTTP |
| `PlatformTimeoutError(PlatformError)` | No connection or no answer within `timeout` seconds |
| `PlatformResponseError(PlatformError)` | Attribute `status_code: int`. Any status other than `200`, or a `200` whose body is not a JSON object with `status` `"ok"` |

Each error's message names the URL and, for `PlatformResponseError`, the status. The original exception is chained with `from`. The client opens one connection per call and holds nothing to close.

## Compatibility

Additive: `__version__` and `hello()` do not change. `dependencies` stays empty, so the wheel still installs anywhere 3.12 runs, with nothing else from PyPI. `0.2.0` sorts above every `0.1.x` release and dev version.

## Business rules

- `health()` never returns anything but an ok `HealthStatus`. Every other outcome raises, so a consumer needs no extra check
- A `URLError` whose reason is a timeout, and a `TimeoutError` while reading, become `PlatformTimeoutError`. Any other `URLError` or `OSError`, and an `http.client.HTTPException` such as a malformed status line, become `PlatformConnectionError`. An `HTTPError` becomes `PlatformResponseError` with its code. A body that is not UTF-8 JSON, not an object, or has another `status` becomes `PlatformResponseError` with `200`
- A body with `"status": "ok"` and other fields is ok, so the platform can add fields without breaking released SDKs
- No standard-library or other non-SDK exception escapes `health()`, except `ValueError` from the constructor
- Errors and messages never include the response body, so a misbehaving server cannot push data into consumers' logs
- Redirects are followed as `urllib` does by default. The platform sends none
- Tests compare against the installed version, never a literal one, and bind only to `127.0.0.1` on a free port

## Acceptance checks

- Offline: Ruff lint, Ruff format, Pyright strict, and Pytest pass, with the new tests in `tests/unit/test_client.py`:
  - A stand-in server answering `{"status":"ok"}` gives `HealthStatus(status="ok")`, with the path prefix kept and the `User-Agent` holding the installed version
  - A closed port raises `PlatformConnectionError`
  - A server that waits longer than a `0.2` second timeout raises `PlatformTimeoutError`
  - `500`, `404`, a non-JSON body, a JSON list, and `{"status":"down"}` raise `PlatformResponseError` with the right `status_code`
  - `ftp://host`, `127.0.0.1:8001`, an empty address, and `timeout=0` raise `ValueError`
- The pull request: `checks` passes, Test wheel included, Check version shows `0.1.1` and `0.2.0`, and the push run publishes `0.2.0.dev<N>`
- Locally: with the platform running on port 8001, `uv run python -c "from corporate_ai_sdk import PlatformClient; print(PlatformClient('http://127.0.0.1:8001').health())"` prints `HealthStatus(status='ok')`. With it stopped, the same command fails with `PlatformConnectionError`
- `git status` in `corporate-ai-platform` shows no change
- After the merge: the push run on `main` releases `0.2.0`, and on the Mac a throwaway consumer installs `0.2.0` from the release repository and checks the local platform's health with it

## Files

- `src/corporate_ai_sdk/client.py`: new, `PlatformClient` and `HealthStatus`
- `src/corporate_ai_sdk/exceptions.py`: new, the four errors
- `src/corporate_ai_sdk/__init__.py`: the new names in `__all__`
- `tests/unit/test_client.py`: new
- `pyproject.toml`, `uv.lock`: version `0.2.0`
- `AGENTS.md`: the new modules and tests, a "Check a local platform" command, the public API and the consumed platform contract under Contracts, and this spec in the tree
- `README.md`: checking a local platform's health, and the try-it output
- `.cursor/specs/00006-sdk-release-versions/spec.md`: its post-merge results, from push run #33 on `main`
- Workspace: `PROGRESS.md`

## Approach

1. Spec 00006 is `AUDITED` and merged.
2. On a branch, raise the version to `0.2.0`, write the tests, then the errors and the client until they pass. Run the offline checks.
3. Start the platform locally and run the live check, then stop it and run it again.
4. Push and open the pull request.
5. Update the docs and leave the changes for review. After your audit, merge, check the release, and install it on the Mac against the local platform. Record those results in the next SDK spec's pull request.

## Results

Recorded on 2026-12-21, on the Mac.

- Offline: Ruff lint and Ruff format passed, Pyright strict reported `0 errors`, and Pytest passed 24 tests in 0.36 seconds: the 3 package tests and 21 client tests covering every case under Acceptance checks, plus extra fields in the body and a body left out of the error message. The stand-in server's shutdown poll was set to 0.01 seconds; the default 0.5 made the suite take 7 seconds. Writing the code added one case to the rules: an answer that is not valid HTTP raises `PlatformConnectionError`
- Live, with `uv run uvicorn api.main:app --port 8001` in `corporate-ai-platform`: the check printed `HealthStatus(status='ok')`, and the platform logged `"GET /health HTTP/1.1" 200 OK`. With the platform stopped, it raised `PlatformConnectionError: GET http://127.0.0.1:8001/health could not reach the platform: [Errno 61] Connection refused.` The README example printed `The platform is not healthy: ...` with the same message
- `git status` in `corporate-ai-platform`: `main`, up to date with `origin/main`, no changes
- [Pull request #10](https://github.com/Mangamicker/corporate-ai-sdk/pull/10): push runs [#34](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50961950063) and [#35](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50962050905) and pull request run [#36](https://github.com/Mangamicker/corporate-ai-sdk/actions/runs/50962088166) passed `checks`, with `0.2.0 is higher than the last release, 0.1.1, from main.` and `24 passed` in both Test and Test wheel. The push runs published `0.2.0.dev34` and `0.2.0.dev35`, every run skipped `publish-release`, and the merge state was `CLEAN`
- The account ID appears 0 times in the logs of runs #34 to #36, and `git grep` finds it in no file
- After the merge, recorded with spec 00008's pull request: merged through pull request #10 as `539a605`. Push run #39 (`50970259156`) on `main` passed Check version against the parent's `0.1.1`, `24 passed` in Test and Test wheel, skipped `publish-dev`, and released `0.2.0` (SHA-256 `ea2c4490...`). The release repository lists `0.1.1` and `0.2.0`. A throwaway consumer installed `0.2.0` from the release repository, printed `Hello from corporate-ai-sdk 0.2.0` and, with the platform running on port 8001, `HealthStatus(status='ok')`. The deleted branch started no run, and run #39 holds no account ID
