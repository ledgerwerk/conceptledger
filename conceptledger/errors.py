from __future__ import annotations


class ConceptledgerError(RuntimeError):
    """Base error for expected Conceptledger failures."""


class NotInitializedError(ConceptledgerError):
    """Raised when Conceptledger is not registered in the current Ledger project."""


class ConceptNotFoundError(ConceptledgerError):
    """Raised when a concept selector cannot be resolved."""
