"""A format is an ordered list of steps. A step takes (store, production) and returns what it wants remembered."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Step:
    name: str
    run: Callable
    heavy: bool = False  # needs real CPU: runs only where STUDIO_HEAVY=1, never on the VPS


@dataclass(frozen=True)
class Format:
    name: str
    steps: tuple[Step, ...]

    @property
    def order(self) -> list[str]:
        return [s.name for s in self.steps]

    def step(self, name: str) -> Step:
        return next(s for s in self.steps if s.name == name)
