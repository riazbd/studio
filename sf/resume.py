"""Skip work already done inside a step, so a retried step never re-renders (or re-bills) finished outputs."""


def pending(tasks: list[dict], done: set[str]) -> list[dict]:
    return [t for t in tasks if t.get("force") or t["output_filename"] not in done]
