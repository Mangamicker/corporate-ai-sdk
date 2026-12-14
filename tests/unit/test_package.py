from importlib.metadata import version

import corporate_ai_sdk


def test_version_matches_installed_distribution() -> None:
    assert corporate_ai_sdk.__version__ == version("corporate-ai-sdk")


def test_hello_names_sdk_and_installed_version() -> None:
    expected = f"Hello from corporate-ai-sdk {version('corporate-ai-sdk')}"

    assert corporate_ai_sdk.hello() == expected
