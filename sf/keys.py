"""Cast reference images and per-beat keyframes, picked by a vision-LLM art director."""
import hashlib
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from sf import cf_image, llm, runtime
from sf.script import Script, prompt
from sf.style import style, style_env

SIZE = {"short": (576, 1024), "long": (1344, 768)}
KEEP_SCORE = 6
QA_BATCH = 3
ANIMAL = re.compile(r"\b(dog|puppy|akita|hound|husky|huskie|malamute|terrier|collie|spaniel|retriever|cat|kitten|fox|wolf|horse|pony|foal|bird|crane|owl|eagle|sparrow|deer|"
                    r"bear|elephant|tiger|lion|monkey|rabbit|hare|cow|ox|bull|goat|sheep|lamb|whale|dolphin|turtle|"
                    r"frog|mouse|rat|squirrel|raccoon|tanuki|badger|otter|pig|duck|goose|swan|animal|creature|dragon)s?\b",
                    re.I)
CHILD = re.compile(r"\b(young|little|small|child|children|kid|kids|baby|toddler|teen\w*|\d+[- ]year[- ]old)\s*", re.I)


def is_animal(desc: str) -> bool:
    return bool(ANIMAL.search(desc))


def head_crop(full: Path, desc: str, out: Path) -> Path:
    """Head-and-shoulders crop: a full-body reference makes the model copy the standing pose."""
    im = Image.open(full)
    w, h = im.size
    im.crop((round(w * 0.12), 0, round(w * 0.88), round(h * (0.55 if is_animal(desc) else 0.45)))).save(out)
    return out


def soften(text: str) -> str:
    """Rewrite a prompt the safety filter flagged: no child or age words."""
    text = re.sub(r"\b(girl|boy)\b", "character", CHILD.sub("", text), flags=re.I)
    return re.sub(r"\s{2,}", " ", text)


MAX_REFS = 4  # FLUX.2 klein input images per keyframe (each also costs a Cloudflare tile)


def beat_prompt(sc: Script, b, refs: dict[str, Path], loc_refs: dict[str, Path] | None = None
                ) -> tuple[str, list[Path]]:
    text, used = b.image, []
    expression = getattr(b, "expression", "") or ""
    for name in b.cast:
        c = sc.cast.get(name, {"desc": name, "label": name})
        if name in refs and len(used) < MAX_REFS - 1:
            used.append(refs[name])
            text = text.replace(name.upper(), f"{c['label']} from reference image {len(used)}")
        else:
            text = text.replace(name.upper(), c["desc"])
        expression = re.sub(rf"\b{re.escape(name)}\s*:", f"{c['label']}:", expression, flags=re.I)
    loc = getattr(b, "location", "")
    if loc_refs and loc in loc_refs and getattr(b, "framing", "medium") == "wide":
        used.append(loc_refs[loc])
        text += f". The place looks like reference image {len(used)}, seen from this shot's own camera angle"
    elif loc in getattr(sc, "locations", {}):  # closer shots: the picture would be pasted in as a backdrop
        text += f". The place: {sc.locations[loc]['desc']}"
    if expression.strip():
        text += f". Expressions: {expression.strip()}"
    if any(is_animal(sc.cast.get(n, {}).get("desc", n)) for n in b.cast):
        # image models give anime dogs a grin by default, even in the saddest scene
        text += ". Animals have natural animal faces, mouth closed unless panting, no human-like smile"
    people = bool(b.cast) or re.search(r"\bhands?\b", text, re.I)
    return f"{text}. {style(sc.kind) if people else style_env(sc.kind)}", used


# ---------- rendering ----------

def _modal_batch(jobs: list[dict]) -> dict[str, bytes]:
    from sf import render_local
    return render_local.keyframes(jobs)


def _cf_one(job: dict) -> bytes | None:
    """None means: send this job to the Modal fallback."""
    for attempt in range(2):
        try:
            return cf_image.generate(job["prompt"], job["seed"], job["refs"], job["w"], job["h"])
        except cf_image.Flagged:
            if attempt == 0:
                job["prompt"] = soften(job["prompt"])
        except cf_image.BudgetExceeded:
            return None
        except (cf_image.CFError, OSError) as e:
            print("cloudflare image failed:", job["id"], e)
            return None
    return None


def render(jobs: list[dict], kind: str) -> dict[str, bytes]:
    if kind == "long" or not jobs:
        return _modal_batch(jobs) if jobs else {}
    with ThreadPoolExecutor(3) as pool:
        got = dict(zip([j["id"] for j in jobs], pool.map(_cf_one, jobs)))
    fallback = [j for j in jobs if got[j["id"]] is None]
    out = {k: v for k, v in got.items() if v is not None}
    if fallback:
        out.update(_modal_batch(fallback))
    return out


# ---------- QA ----------

def qa(sc: Script, items: list[dict], refs: dict[str, Path], loc_refs: dict[str, Path] | None = None
       ) -> dict[tuple[str, int], float]:
    """Scores per (beat, candidate). If QA itself fails, every candidate scores KEEP_SCORE (don't block the video)."""
    beats = {b.id: b for b in sc.beats}
    scores = {}
    by_beat: dict[str, list[dict]] = {}
    for it in items:
        by_beat.setdefault(it["beat"], []).append(it)
    groups = list(by_beat.items())
    for g in range(0, len(groups), QA_BATCH):
        chunk = groups[g:g + QA_BATCH]
        images, legend, index = [], [], {}
        names = sorted({n for bid, _ in chunk for n in beats[bid].cast if n in refs})
        for n in names:
            images.append(refs[n])
            legend.append(f"Image {len(images)}: reference of {n.upper()} ({sc.cast[n]['desc']})")
        places = sorted({beats[bid].location for bid, _ in chunk} & set(loc_refs or {}))
        for loc in places:
            images.append(loc_refs[loc])
            legend.append(f"Image {len(images)}: reference of the place {loc} ({sc.locations[loc]['desc']})")
        for bid, its in chunk:
            b = beats[bid]
            legend.append(f"Shot {bid}: {b.image}" + ("" if b.cast else " (no people in this shot)")
                          + (f" Place: {b.location}." if b.location else "")
                          + (f" Expressions: {b.expression}" if b.expression else ""))
            for it in its:
                images.append(it["path"])
                index[len(images)] = (bid, it["n"])
                legend.append(f"  Image {len(images)}: candidate for shot {bid}")
        try:
            res = llm.complete(prompt("qa_keys", legend="\n".join(legend)), json_schema={"results": []},
                               image_paths=images, temperature=0.1)
            for r in llm.keyed(res, "results").get("results", []):
                key = index.get(int(r.get("image", -1)))
                if key:
                    scores[key] = float(r.get("score", 0))
        except (llm.LLMError, ValueError, TypeError) as e:
            print("keyframe QA unavailable:", e)
        for idx, key in index.items():
            scores.setdefault(key, KEEP_SCORE)
    return scores


def make(sc: Script, video_dir: Path, kind: str, refs: dict[str, Path] | None = None,
         candidates: int = 2, rounds: int = 3, loc_refs: dict[str, Path] | None = None,
         seed_offset: int = 0) -> dict[str, Path]:
    video_dir = Path(video_dir)
    refs = cast_refs(sc, video_dir) if refs is None else refs
    loc_refs = loc_refs or {}
    out_dir = video_dir / "keys"
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = SIZE[kind]
    best: dict[str, tuple[float, Path]] = {}
    pending = list(sc.beats)
    for rnd in range(rounds):
        jobs = []
        for b in pending:
            text, used = beat_prompt(sc, b, refs, loc_refs)
            for n in range(candidates):
                seed = 11 * (n + 1) + 100 * rnd + seed_offset
                jobs.append({"id": f"{b.id}_{seed}", "beat": b.id, "n": n, "prompt": text, "seed": seed,
                             "refs": used, "w": w, "h": h})
        have = {j["id"] for j in jobs if (out_dir / f"{j['id']}.png").exists()}  # from an interrupted run
        images = render([j for j in jobs if j["id"] not in have], kind)
        items = []
        for j in jobs:
            p = out_dir / f"{j['id']}.png"
            if j["id"] in images:
                p.write_bytes(images[j["id"]])
            if p.exists():
                items.append({"beat": j["beat"], "n": j["n"], "path": p})
        scores = qa(sc, items, refs, loc_refs)
        for it in items:
            s = scores.get((it["beat"], it["n"]), 0)
            if s > best.get(it["beat"], (-1, None))[0]:
                best[it["beat"]] = (s, it["path"])
        pending = [b for b in pending if best.get(b.id, (-1,))[0] < KEEP_SCORE]
        if not pending:
            break
    missing = [b.id for b in sc.beats if b.id not in best]
    if missing:
        raise RuntimeError(f"no keyframe for beats {missing}")
    return {bid: p for bid, (s, p) in best.items()}


# ---------- cast ----------

def qa_cast(name: str, desc: str, paths: list[Path]) -> int:
    legend = "\n".join(f"Image {i + 1}: candidate character sheet" for i in range(len(paths)))
    try:
        res = llm.complete(prompt("qa_keys", legend=f"Character sheet for {name.upper()}: {desc}\n{legend}"),
                           json_schema={"results": []}, image_paths=paths, temperature=0.1)
        ranked = sorted(llm.keyed(res, "results").get("results", []), key=lambda r: -float(r.get("score", 0)))
        return max(0, min(len(paths) - 1, int(ranked[0]["image"]) - 1)) if ranked else 0
    except (llm.LLMError, ValueError, TypeError, KeyError, IndexError):
        return 0


def cast_refs(sc: Script, video_dir: Path, seeds=(1, 2)) -> dict[str, Path]:
    """Reference sheet per cast member, reused across videos (a teaser Short shares its long video's cast)."""
    lib = runtime.cfg().data_dir / "cast_lib"
    lib.mkdir(parents=True, exist_ok=True)
    cast_dir = Path(video_dir) / "cast"
    cast_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, c in sc.cast.items():
        desc = c["desc"]
        lib_png = lib / f"{hashlib.sha1(desc.lower().encode()).hexdigest()[:12]}.png"
        if not lib_png.exists():
            pose = ("standing naturally on all four legs, three-quarter side view, natural animal anatomy, not "
                    "standing upright like a person" if is_animal(desc) else "standing facing the camera")
            text = (f"full body character reference of {desc}, {pose}, neutral friendly expression, plain light "
                    f"teal studio background. {style('short')}")
            jobs = [{"id": f"{name}_{s}", "beat": name, "n": i, "prompt": text, "seed": s, "refs": [],
                     "w": 768, "h": 1344} for i, s in enumerate(seeds)]
            images = render(jobs, "short")
            paths = []
            for j in jobs:
                if j["id"] in images:
                    p = cast_dir / f"{j['id']}.png"
                    p.write_bytes(images[j["id"]])
                    paths.append(p)
            if not paths:
                raise RuntimeError(f"no reference image for {name}")
            shutil.copy(paths[qa_cast(name, desc, paths)], lib_png)
        full = cast_dir / f"{name}.png"
        shutil.copy(lib_png, full)
        out[name] = head_crop(full, desc, cast_dir / f"{name}_head.png")
    return out


def location_refs(sc: Script, video_dir: Path, seeds=(3, 4)) -> dict[str, Path]:
    """An establishing painting per place, reused across videos, so every shot of a place looks like the same place."""
    lib = runtime.cfg().data_dir / "cast_lib"
    lib.mkdir(parents=True, exist_ok=True)
    loc_dir = Path(video_dir) / "locations"
    loc_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, loc in sc.locations.items():
        desc = loc["desc"]
        lib_png = lib / f"loc_{hashlib.sha1(desc.lower().encode()).hexdigest()[:12]}.png"
        if not lib_png.exists():
            text = f"wide establishing shot of {desc}, empty scene with no people. {style_env('long')}"
            jobs = [{"id": f"loc_{name}_{s}", "beat": name, "n": i, "prompt": text, "seed": s, "refs": [],
                     "w": 1344, "h": 768} for i, s in enumerate(seeds)]
            images = render(jobs, "short")  # Cloudflare first, Modal fallback
            paths = []
            for j in jobs:
                if j["id"] in images:
                    p = loc_dir / f"{j['id']}.png"
                    p.write_bytes(images[j["id"]])
                    paths.append(p)
            if not paths:
                continue  # a place without a reference still gets drawn from its description
            shutil.copy(paths[qa_cast(name, desc, paths)], lib_png)
        out[name] = loc_dir / f"{name}.png"
        shutil.copy(lib_png, out[name])
    return out


def key_art(sc: Script, video_dir: Path, refs: dict[str, Path], loc_refs: dict[str, Path],
            seeds=(7, 19, 31)) -> Path | None:
    """A painting made for the thumbnail (not a frame of the film), the most legible of three picked by Gemini."""
    import json

    from sf.script import Beat, _cast_text, _locations_text
    d = llm.complete(prompt("keyart", title=sc.title, bible=json.dumps(sc.bible, ensure_ascii=False)[:6000],
                            cast=_cast_text(sc.cast), locations=_locations_text(sc.locations)),
                     json_schema={}, temperature=0.8)
    b = Beat(id="keyart", words="", cast=[str(c).lower() for c in (d.get("cast") or []) if str(c).lower() in sc.cast],
             image=str(d["image"]), motion="", location=str(d.get("location") or "").lower(),
             expression=str(d.get("expression") or ""))
    text, used = beat_prompt(sc, b, refs, loc_refs)
    jobs = [{"id": f"keyart_{s}", "beat": "keyart", "n": i, "prompt": text, "seed": s, "refs": used,
             "w": 1344, "h": 768} for i, s in enumerate(seeds)]
    out_dir = Path(video_dir) / "keyart"
    out_dir.mkdir(parents=True, exist_ok=True)
    images = render(jobs, "short")
    paths, small = [], []
    for j in jobs:
        if j["id"] in images:
            p = out_dir / f"{j['id']}.png"
            p.write_bytes(images[j["id"]])
            sp = out_dir / f"{j['id']}_small.jpg"
            Image.open(p).convert("RGB").resize((320, 180), Image.LANCZOS).save(sp, quality=90)
            paths.append(p)
            small.append(sp)
    if not paths:
        return None
    try:
        res = llm.complete(prompt("pick_thumb", title=sc.title), json_schema={}, image_paths=small, temperature=0.1)
        best = int(res.get("best", 0))
    except (llm.LLMError, ValueError, TypeError, AttributeError):
        best = 0
    return paths[best if 0 <= best < len(paths) else 0]
