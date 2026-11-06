"""Errors the engine treats differently: waiting for a quota or budget is not a failure."""


class LLMError(RuntimeError):
    pass


class QuotaExhausted(LLMError):
    """Every provider is out of free quota for now; try again after the daily reset."""


class BudgetWait(RuntimeError):
    """Not enough Modal credit left this month (below the stop line): wait for the reset."""


class CheckFailed(RuntimeError):
    """A quality check found a fault. The production is held until a person looks."""
