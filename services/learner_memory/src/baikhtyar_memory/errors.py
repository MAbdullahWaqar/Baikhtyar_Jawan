"""Operational errors; callers do not need to parse model response strings."""


class InteractionConflict(ValueError):
    """An interaction ID was reused with different content or a different session."""


class ContextBudgetExceeded(ValueError):
    """The full rendered request plus reserved output cannot fit the runtime context."""


class StoreConfigurationMismatch(ValueError):
    """Existing vectors use a different embedding model or dimensionality."""


class MemoryDataError(ValueError):
    """Stored profile/memory data violates the component's schema."""
