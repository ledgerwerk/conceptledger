from __future__ import annotations

try:
    from conceptledger._version import __version__
except ModuleNotFoundError as exc:
    if exc.name != "conceptledger._version":
        raise
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
