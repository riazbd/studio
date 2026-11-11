"""A format is an ordered list of steps. A step takes (store, production) and returns what it wants remembered.

Steps that are not built yet are simply absent. The check step finds no film and holds the video, so an unfinished
format fails closed: nothing reaches the upload."""
from dataclasses import dataclass
from typing import Callable

from studio.packaging import package
from studio.production import assets, check, render, scenes, thumb, voice
from studio.publishing import approval, keep
from studio.writing import evidence, script


@dataclass(frozen=True)
class Step:
    name: str
    run: Callable
    heavy: bool = False  # needs real CPU: runs only where STUDIO_HEAVY=1, never on the VPS
    clear: tuple[str, ...] = ()  # what it made that a rerun would reuse; removed when the film goes back to it


@dataclass(frozen=True)
class Format:
    name: str
    steps: tuple[Step, ...]

    @property
    def order(self) -> list[str]:
        return [s.name for s in self.steps]

    def step(self, name: str) -> Step:
        return next(s for s in self.steps if s.name == name)


REGISTRY: dict[str, Format] = {
    "explainer": Format("explainer", (
        Step("evidence", evidence.run),
        Step("script", script.run),
        Step("voice", voice.run),
        Step("shots", scenes.run, clear=(scenes.KEPT,)),  # answers kept through a quota wait; planned afresh, asked afresh  # v2 planner (research, 9 Nov 2026); shots.py keeps the shared helpers
        Step("assets", assets.run),
        Step("render", render.run, heavy=True, clear=("render", "final.mp4", "reel.html")),  # its drawn parts are reused otherwise
        Step("thumb", thumb.run, heavy=True),  # draws in a browser, like the render
        Step("package", package.run),
        Step("check", check.run, heavy=True),
        Step("upload", approval.upload_private),
        Step("hd", approval.wait_for_hd),  # the owner is asked once YouTube has the HD version
        Step("keep", keep.run),  # the film goes to the owner's Drive and leaves the server's disk
    )),
}


def get(name: str) -> Format:
    if name not in REGISTRY:
        raise KeyError(f"unknown format: {name}")
    return REGISTRY[name]
