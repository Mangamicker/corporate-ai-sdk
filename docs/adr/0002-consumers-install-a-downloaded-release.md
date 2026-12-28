# 0002. Consumers install a downloaded release

- Status: Accepted
- Date: 2026-12-27
- User story: `AI-00031`, roadmap increment 01B.14
- Supersedes, in [ADR 0001](0001-sdk-package-registry.md): the Installing bullet of "How it works", the uv index in "Decision summary", "Lock file and account ID", and the Account ID decision. Everything else in ADR 0001 stands.

## Decision summary

A consumer installs an SDK release by downloading its wheel from `corporate-ai-sdk-release` with the AWS CLI and the current AWS session, into a folder its Git ignores, and pins that file. Its `pyproject.toml` and `uv.lock` hold only the file's relative path and SHA-256, so the registry address and the AWS account ID never enter the consumer's Git.

## Context

ADR 0001 had consumers declare the release repository as an explicit uv index. The registry address holds the account ID, and the first consumer, `banking-api`, is a public repository, like the SDK and the platform. Before this decision, the account ID appeared in no file, no Git history, and none of the 15 most recent pipeline runs of the SDK or the platform.

Checked with uv `0.13.1` against the release repository, in a throwaway project outside Git:

- With a placeholder address in `pyproject.toml` and the real one only in `UV_INDEX="corporate-ai=<address>"`, uv installs the SDK but writes the real address into `uv.lock`, three times.
- uv does not expand variables in index URLs: `${AWS_ACCOUNT_ID}` in the address fails with `Parsed Url is not a valid Uri`.

Leaving `uv.lock` out of Git, or editing it before each commit, would break the reproducible lock files that section 23 of the master reference asks for, and the hash check that ADR 0001 relies on.

## How it works

- **Download:** with any AWS session that may read the release repository:

  ```bash
  aws codeartifact get-package-version-asset --region us-east-2 \
    --domain corporate-ai --repository corporate-ai-sdk-release \
    --format pypi --package corporate-ai-sdk --package-version <release> \
    --asset corporate_ai_sdk-<release>-py3-none-any.whl <folder>/corporate_ai_sdk-<release>-py3-none-any.whl
  ```

  There is no `--domain-owner`, so the AWS CLI takes the account from the session. The call needs no registry token.
- **Pin:** the consumer depends on `corporate-ai-sdk==<release>` with a `path` source to the downloaded file in `tool.uv.sources`. The folder is ignored by Git.
- **Lock:** `uv.lock` records `source = { path = "<folder>/corporate_ai_sdk-<release>-py3-none-any.whl" }` and the file's SHA-256. For `0.2.0` it is the hash the release run published, `ea2c4490…`.
- **Raise the pin:** change the version in the dependency and the path, download the new file, and run `uv lock`. If the two versions differ, `uv lock` fails.
- **Local SDK work:** `uv run --with-editable ../corporate-ai-sdk <command>` runs one command against the sibling folder and changes no file.

Every failure is clear, and none falls back to PyPI. The error messages hold no account ID:

| Case | Result |
| --- | --- |
| No AWS session | `NoCredentials: Unable to locate credentials` |
| Release not in the repository | `ResourceNotFoundException`, `Package version not found in repo` |
| File not downloaded | uv fails naming the missing path |
| File altered | `uv sync --locked` fails with the expected and computed hashes |

## Decision

Accepted by the product owner on 2026-12-27:

- **Install:** consumers download the release wheel and pin the file, as above. They never commit the registry address.
- **Account ID:** never in consumers' files. ADR 0001's exception for `pyproject.toml` and `uv.lock` is withdrawn. The account ID is allowed only in a throwaway consumer project outside Git, used to try a version through the uv index `corporate-ai`.
- **Access model:** unchanged. Each consumer's pipeline role reads `corporate-ai-sdk-release` only. Its exact actions are set and checked when the consumer's pipeline creates it, starting with the banking API in 01B.06.
- **Costs:** unchanged. A download is one request, inside ADR 0001's estimate and its $1.00 ceiling.

## Consequences

- A consumer runs one download step before `uv sync`, on the Mac and in its pipeline, after signing in to AWS.
- Raising the pin is a reviewed change to two lines, the download, and `uv lock`. A new SDK release reaches no consumer until then.
- Trying a dev version keeps using the uv index in a throwaway project outside Git, as before.
- The SDK's code, pipeline, registry, and Terraform do not change.
