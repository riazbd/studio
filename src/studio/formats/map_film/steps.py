"""The other steps of a map film: gathering its data, scoring it, rendering it, and packaging it for YouTube."""
import os
import subprocess
import sys
import tomllib

from studio.core import runtime
from studio.core.errors import CheckFailed
from studio.providers import modal_client

MUSIC_SECONDS = 240


def production_toml(source) -> dict:
    with (source / "production.toml").open("rb") as f:
        return tomllib.load(f)


def script_env(store, p) -> dict:
    """What a production's own scripts need to find their files."""
    c = runtime.cfg()
    src = str(c.root / "src")
    return {**os.environ, "STUDIO_WORK": str(store.workdir(p)), "STUDIO_RAW": str(c.data_dir / "shared" / "geo"),
            "PYTHONPATH": src + os.pathsep + os.environ.get("PYTHONPATH", ""), "PYTHONUTF8": "1"}


def prepare(store, p) -> dict:
    source = store.source(p)
    ran = []
    for script in production_toml(source).get("prepare", []):
        subprocess.run([sys.executable, str(source / script)], env=script_env(store, p), check=True)
        ran.append(script)
    return {"ran": ran}


def score(store, p) -> dict:
    audio = store.workdir(p) / "audio"
    remote = f"{store.channel.slug}--{p.id}"
    made = []
    for cue in production_toml(store.source(p))["music"]:
        dest = audio / f"{cue['name']}.flac"
        if not dest.exists():
            modal_client.music(remote, cue["caption"], cue.get("seconds", MUSIC_SECONDS), seed=cue.get("seed", 42), name=cue["name"])
            modal_client.download(remote, f"{cue['name']}.flac", dest)
        made.append(cue["name"])
    return {"cues": made}


def picture(store, p) -> dict:
    from studio.formats.map_film import render
    final = render.film_all(f"{store.channel.slug}/{p.id}")
    return {"bytes": final.stat().st_size}


def timecode(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def description(cfg: dict, cues: dict[str, float], sources: str) -> str:
    lines = [cfg["description"].strip(), ""]
    for i, ch in enumerate(cfg.get("chapter", [])):
        lines.append(f"{timecode(0 if i == 0 else cues[ch['cue']])} {ch['title']}")
    lines += ["", "Narrated with an AI voice. Maps drawn from public data. Every number is sourced below.", "", sources.strip()]
    out = "\n".join(lines)
    if len(out) > 5000:
        raise CheckFailed(f"the description is {len(out)} characters; YouTube allows 5000")
    return out


def package(store, p) -> dict:
    from studio.formats.map_film import kit, render
    source, wd = store.source(p), store.workdir(p)
    cfg = production_toml(source)
    if len(cfg["title"]) > 100:
        raise CheckFailed(f"the title is {len(cfg['title'])} characters; YouTube allows 100")
    film = render.load_film_in(wd, source)
    meta = {"title": cfg["title"], "tags": cfg.get("tags", []), "description": description(cfg, film.T, (source / "sources.md").read_text(encoding="utf-8"))}
    thumb = source / "thumbnail.py"
    if thumb.exists():
        subprocess.run([sys.executable, str(thumb)], env=script_env(store, p), check=True)
    if not (wd / "thumb.jpg").exists():
        raise CheckFailed("the thumbnail is missing")
    kit.Paths.use(wd)
    return meta
