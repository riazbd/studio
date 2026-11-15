"""Audition voices beside the line and never in it; the takes and the ranking go to a scratch folder for the owner to hear.
Passages come from a real production's script, or, with "genres" in place of its id, from casting.GENRES (an opening,
economics, history, science, names and numbers, a question to the viewer). Run it again after a quota stop: it reads
only the takes still missing, and ranks once every take is in. Usage:
python scripts/audition.py <channel> <production id|genres> <scratch folder> <voice,voice,...> [passage,...] [model,model,...]"""
import json
import sys
from pathlib import Path

from studio.core import channel as channels
from studio.core import jsonio
from studio.core.errors import QuotaExhausted
from studio.core.state import ProductionStore
from studio.production import casting


def main(slug: str, pid: str, out: str, voices: str, kinds: str = "", models: str = "") -> None:
    ch = channels.get(slug)
    if pid == "genres":
        texts = dict(casting.GENRES)
    else:
        store = ProductionStore(ch)
        texts = casting.passages(jsonio.read(store.workdir(store.get(pid)) / "script.json", {}))
    if kinds:
        texts = {k: v for k, v in texts.items() if k in kinds.split(",")}
    try:
        ranked = casting.audition(voices.split(","), texts, ch.voice.style, tuple(models.split(",")) if models else tuple(ch.voice.models), Path(out))
    except QuotaExhausted as e:
        print("not finished:", e)
        sys.exit(75)  # EX_TEMPFAIL: run again when the allowance returns
    print(json.dumps([{k: r[k] for k in ("voice", "model", "score")} for r in ranked]))


if __name__ == "__main__":
    main(*sys.argv[1:7])
