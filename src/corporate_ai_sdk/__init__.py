from importlib.metadata import version

__all__ = ["__version__", "hello"]

__version__ = version("corporate-ai-sdk")


def hello() -> str:
    return __version__.split(".")
