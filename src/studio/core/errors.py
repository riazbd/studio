"""Errors the engine treats differently: waiting for a quota or budget is not a failure."""


class LLMError(RuntimeError):
    pass


class QuotaExhausted(LLMError):
    """Every provider is out of free quota for now; try again after the daily reset. retry_at (epoch seconds), when
    known, is when a key returns: the film waits until then and the channel's other films go on meanwhile."""

    def __init__(self, message: str = "", retry_at: float | None = None):
        super().__init__(message)
        self.retry_at = retry_at


class BudgetWait(RuntimeError):
    """Not enough Modal credit left this month (below the stop line): wait for the reset."""


class CheckFailed(RuntimeError):
    """A quality check found a fault. The film is made again, never passed and never stopped (the owner, 11 Nov 2026):
    redo names the step the fault came from; without it the failing step itself runs again."""

    def __init__(self, message: str = "", redo: str | None = None):
        super().__init__(message)
        self.redo = redo
