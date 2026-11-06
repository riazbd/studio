"""Fills the publish buffer one resumable step at a time: 1 film ready, then the 2 Shorts cut from it."""
import hashlib
import json
import shutil
import subprocess
from urllib.parse import quote
from pathlib import Path

from datetime import datetime, timedelta, timezone

from sf import (cf_image, jsonio, keys, llm, meta, render_local, review, runtime, script, sfx, sound, story,
                speech, telegram, thumb, voice)
from sf import timeline as tl
from sf.render_local import BudgetWait
from sf.script import Script, prompt, tokens
from sf.state import STEPS, VideoStore, next_step

BUFFER = {"long": 1, "short": 2}
# Modal $ a whole new video needs before it is started; a Short also leaves the next film's reserve untouched
START_RESERVE = {"long": 4.0, "short": 0.8}
MAX_FAILS = 6        # with backoff this spans ~2 hours of retries before a video is dropped
HALT_AFTER_DROPS = 2  # this many dropped videos within HALT_WINDOW stops new videos for HALT_FOR
HALT_WINDOW_H, HALT_FOR_H = 48, 24
CLIP_OK = 7  # Gemini clip score (1-10) a clip needs to stay in the film
REVIEW_MIN = 6                    # director scores for story and visuals below this are not published
MAX_REDO = {"long": 8, "short": 3}  # beats re-rendered after the director's review, once
REVIEW_FPS = {"long": 2, "short": 6}  # 1 fps (the default) misses a glitch that lasts half a second


# ---------------------------------------------------------------- steps: each returns the dict recorded for the step

def _script(store, v) -> Script:
    return Script.from_dict(json.loads((store.workdir(v) / "script.json").read_text(encoding="utf-8")))


def step_story(store, v):
    return story.pick(v.kind, store)


def step_script(store, v):
    st = v.steps["story"]
    if v.kind == "short" and st.get("segment"):  # a trailer cut from its film
        film = Script.from_dict(json.loads((store.workdir(store.get(st["teaser_of"])) / "script.json")
                                           .read_text(encoding="utf-8")))
        sc = script.from_segment(film, *st["segment"], teaser_of=st["teaser_of"])
    else:
        sc = script.write(st, v.kind)
    (store.workdir(v) / "script.json").write_text(json.dumps(sc.to_dict(), indent=1, ensure_ascii=False),
                                                  encoding="utf-8")
    return {"title": sc.title, "beats": len(sc.beats), "words": len(tokens(sc.narration))}


def step_cast(store, v):
    sc = _script(store, v)
    refs = keys.cast_refs(sc, store.workdir(v))
    locs = keys.location_refs(sc, store.workdir(v)) if sc.locations else {}
    return {"refs": {k: str(p) for k, p in refs.items()}, "locations": {k: str(p) for k, p in locs.items()}}


def step_keys(store, v):
    refs = {k: Path(p) for k, p in v.steps["cast"]["refs"].items()}
    locs = {k: Path(p) for k, p in v.steps["cast"].get("locations", {}).items()}
    files = keys.make(_script(store, v), store.workdir(v), v.kind, refs=refs, loc_refs=locs)
    return {"files": {k: str(p) for k, p in files.items()}}


def step_voice(store, v):
    sc = _script(store, v)
    chapters = [" ".join(b.words for b in sc.beats if b.chapter == c) for c in sorted({b.chapter for b in sc.beats})]
    parts = voice.chunks(sc.narration, voice.chapter_breaks(chapters), speech.MAX_WORDS)
    texts = [t for t, _ in parts]
    # a file per chunk text: a resumed step keeps what was read, an edited script re-reads only what changed
    files = [f"vo/{i:03d}-{hashlib.sha1((speech.VOICE + t).encode()).hexdigest()[:8]}.wav" for i, t in enumerate(texts)]
    wd = store.workdir(v)
    pin = wd / "vo" / "model.txt"  # the model that read the first chunk reads them all
    owed = wd / "vo" / "redo.json"  # chunks found wrong but not yet read again (the quota ran out first)
    pending = set(json.loads(owed.read_text())) if owed.exists() else set()
    redo = set(range(len(texts)))
    for attempt in range(3):
        fresh = {}
        for i in sorted(redo):
            path = wd / files[i]
            if attempt or not path.exists() or i in pending:
                path.parent.mkdir(parents=True, exist_ok=True)
                wav, model = speech.synth(texts[i], (pin.read_text().strip(),) if pin.exists() else speech.MODELS)
                path.write_bytes(wav)
                pin.write_text(model)
                pending.discard(i)
                owed.write_text(json.dumps(sorted(pending)))
            fresh[files[i]] = path
        render_local.upload_files(v.id, fresh)
        res = render_local.narrate(v.id, files, [g for _, g in parts], sc.narration)
        cov, extra = speech.coverage(texts, res["words"]), speech.extras(texts, res["words"])
        redo = {i for i in range(len(texts)) if cov[i] < speech.MIN_COVERAGE or extra[i] > speech.MAX_EXTRA}
        # whisper base.en misspells names and drops lines; Gemini listens again before a chunk is read again
        redo = {i for i in redo if not speech.heard_right((wd / files[i]).read_bytes(), texts[i])}
        if not redo:
            owed.unlink(missing_ok=True)
            break
        pending = set(redo)
        owed.write_text(json.dumps(sorted(pending)))
        print("narrator skipped or added words, reading again:", sorted(redo))
    else:
        raise llm.LLMError(f"narrator still skips or adds words in chunks {sorted(redo)}; trying again later")
    (wd / "voice.json").write_text(json.dumps(res))
    total = res["seconds"] + 0.6
    windows = tl.beat_windows(res["words"], [max(1, len(tokens(b.words))) for b in sc.beats], total,
                              [b.words for b in sc.beats])
    return {"seconds": res["seconds"], "windows": windows}


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _sample_frames(clip: Path, out_dir: Path, n=3) -> list[Path]:
    out = []
    for k, frac in enumerate([0.15, 0.5, 0.92][:n]):
        p = out_dir / f"{clip.stem}_f{k}.jpg"
        # -sseof needs a duration; a fixed fps-based select is simpler: pick frames by percentage of 160 max
        subprocess.run([_ffmpeg(), "-v", "error", "-y", "-i", str(clip), "-vf",
                        f"select='eq(n\\,{int(frac * 70)})',scale=360:-2", "-frames:v", "1", str(p)], check=False)
        if p.exists():
            out.append(p)
    return out


def _check_clips(store, v, sc: Script, ids) -> list[str]:
    """Gemini watches each clip at 8 fps; a clip that fails is removed from the work volume. Returns the failures."""
    by = {b.id: b for b in sc.beats}
    bad = []
    for bid in sorted(ids):
        path = render_local.download(v.id, f"clips/{bid}.mp4", store.workdir(v) / "clips" / f"{bid}.mp4")
        try:
            verdict = review.clip_check(path, by[bid].motion)
        except review.QuotaExhausted:
            raise
        except (review.LLMError, ValueError, OSError) as e:
            print("clip check unavailable, dropping the clip to be safe:", bid, e)
            verdict = {"score": 0}
        if review.num(verdict.get("score"), 0) < CLIP_OK:
            bad.append(bid)
            render_local.remove(v.id, f"clips/{bid}.mp4")
    return bad


def step_motion(store, v):
    """Wan only for safe motion; Gemini watches every clip at 8 fps and a clip that melts, morphs or doubles a
    character is thrown away: that beat becomes a parallax painting (re-rendering mostly fails the same way)."""
    sc, wd = _script(store, v), store.workdir(v)
    key_files = v.steps["keys"]["files"]
    windows = v.steps["voice"]["windows"]
    render_local.upload_files(v.id, {f"keys/{bid}.png": Path(p) for bid, p in key_files.items()})
    animated = [(b, e - s) for b, (s, e) in zip(sc.beats, windows) if b.animate]
    tasks = render_local.motion_tasks([b.__dict__ for b, _ in animated], [w for _, w in animated], v.kind)
    res = render_local.motion(v.id, tasks, v.kind, stills=[f"{bid}.png" for bid in key_files])
    done = set(res["done"])
    bad = _check_clips(store, v, sc, done)
    clips = sorted(done - set(bad))
    stills = [b.id for b in sc.beats if b.id not in clips and b.camera == "parallax"]
    depth = render_local.depth(v.id, [f"{bid}.png" for bid in stills])["done"] if stills else []
    return {"clips": clips, "stills": sorted(bad), "depth": depth, "checked": len(done)}


def step_music(store, v):
    sc = _script(store, v)
    windows, total = v.steps["voice"]["windows"], v.steps["voice"]["seconds"] + 0.6
    if v.kind == "short":
        render_local.music(v.id, sc.music, total + 2, "music_0")
        return {"tracks": 1}
    starts = []
    for b, (s, _) in zip(sc.beats, windows):
        if len(starts) <= b.chapter:
            starts.append(s)
    ends = starts[1:] + [total]
    captions = sc.music if isinstance(sc.music, list) else [sc.music] * len(starts)
    tail = tl.offsets(v.kind)[1]  # the last track also plays under the end screen
    for c, (s, e) in enumerate(zip(starts, ends)):
        extra = tail if c == len(starts) - 1 else 0.0
        render_local.music(v.id, captions[min(c, len(captions) - 1)], e - s + 4 + extra, f"music_{c}", seed=42 + c)
    return {"tracks": len(starts), "chapter_starts": starts}


def step_sound(store, v):
    """Films: ambience beds per scene and spot effects from the Sonniss library (sf.sound), read by the cut."""
    if v.kind != "long":
        return {"skipped": "short"}
    index = sfx.load_index()
    if not index:
        return {"skipped": "no sound library yet"}
    sc = _script(store, v)
    p = sound.plan([b.__dict__ for b in sc.beats], v.steps["voice"]["windows"], index)
    path = store.workdir(v) / "sound.json"
    path.write_text(sound.dumps(p))
    render_local.upload_files(v.id, {"sound.json": path})
    return {"beds": len(p["beds"]), "spots": len(p["spots"])}


def _cut_opts(v) -> dict:
    if v.kind == "short" and v.steps.get("story", {}).get("teaser_of"):
        return {"end_card": "Full story on the channel"}
    return {}


def step_cut(store, v):
    """The work dir stays in the volume until the review is done (a redo re-renders a few beats and recuts)."""
    sc = _script(store, v)
    res = render_local.cut(v.id, sc.to_dict(), v.kind, v.steps["voice"]["seconds"], _cut_opts(v))
    render_local.download(v.id, "final.mp4", store.workdir(v) / "final.mp4")
    return {k: res[k] for k in ("seconds", "overflow", "beats", "lead", "story") if k in res}


def _beat_ids(store, v) -> list[str]:
    return [b.id for b in _script(store, v).beats]


def _redo(store, v, ids: list[str]) -> None:
    """Re-render the flagged beats with new seeds (keyframe, clip or still, depth) and recut."""
    from dataclasses import replace
    sc, wd = _script(store, v), store.workdir(v)
    refs = {k: Path(p) for k, p in v.steps["cast"]["refs"].items()}
    locs = {k: Path(p) for k, p in v.steps["cast"].get("locations", {}).items()}
    sub = replace(sc, beats=[b for b in sc.beats if b.id in ids])
    files = keys.make(sub, wd, v.kind, refs=refs, loc_refs=locs, candidates=3, rounds=2, seed_offset=1000)
    v.steps["keys"]["files"].update({k: str(p) for k, p in files.items()})
    store.save(v)
    render_local.upload_files(v.id, {f"keys/{bid}.png": Path(p) for bid, p in files.items()})
    for bid in ids:
        for rel in (f"clips/{bid}.mp4", f"stills/{bid}.png", f"depth/{bid}.png"):
            render_local.remove(v.id, rel)
    by = {b.id: (b, e - s) for b, (s, e) in zip(sc.beats, v.steps["voice"]["windows"])}
    animated = [by[bid] for bid in ids if bid in by and (v.kind == "short" or by[bid][0].animate)]
    tasks = render_local.motion_tasks([b.__dict__ for b, _ in animated], [w for _, w in animated], v.kind)
    for t in tasks:
        t["seed"] += 50
    done = set(render_local.motion(v.id, tasks, v.kind, stills=[f"{bid}.png" for bid in ids])["done"])
    moving = done - set(_check_clips(store, v, sc, done))  # a re-rendered clip is checked like any other
    still = [bid for bid in ids if bid in by and bid not in moving and by[bid][0].camera == "parallax"]
    if still:
        render_local.depth(v.id, [f"{bid}.png" for bid in still])
    render_local.cut(v.id, sc.to_dict(), v.kind, v.steps["voice"]["seconds"], _cut_opts(v))
    render_local.download(v.id, "final.mp4", wd / "final.mp4")


def _num(x, default=10.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def step_review(store, v):
    """Gemini watches the cut like a director; flagged beats are re-rendered once; low scores are not published."""
    wd = store.workdir(v)
    final = wd / "final.mp4"
    cut = v.steps.get("cut", {})
    windows = v.steps["voice"]["windows"]
    lead, story_s = cut.get("lead", 0.0), cut.get("story", v.steps["voice"]["seconds"] + 0.6)
    ids = _beat_ids(store, v)
    text = prompt("review", title=v.steps.get("script", {}).get("title", ""),
                  format="films" if v.kind == "long" else "Shorts")
    checks = review.auto_checks(final, lead, lead + story_s)
    try:
        first = review.watch(final, text, fps=REVIEW_FPS[v.kind])
    except review.QuotaExhausted:
        raise
    except (review.LLMError, ValueError, OSError) as e:
        render_local.cleanup(v.id)
        return {"skipped": f"review unavailable: {e}"[:300], "checks": checks}
    frozen = [{"start": t, "end": t + 4, "severity": "high", "issue": "frozen picture"} for t in checks["freeze"]]
    flagged = review.beats_at((first.get("problems") or []) + frozen, windows, lead, story_s, ids)
    flagged = flagged[:MAX_REDO[v.kind]]
    last = first
    if flagged:
        _redo(store, v, flagged)
        try:
            last = review.watch(final, text, fps=REVIEW_FPS[v.kind])
        except (review.LLMError, ValueError, OSError):
            last = first
    render_local.cleanup(v.id)
    scores = {k: _num(x) for k, x in (last.get("scores") or {}).items()}
    low = [k for k in ("story", "visuals") if scores.get(k, 10.0) < REVIEW_MIN]
    if low:
        raise review.Rejected(f"director scores too low ({', '.join(f'{k} {scores[k]:.0f}' for k in low)}): "
                              f"{str(last.get('summary', ''))[:300]}")
    return {"scores": scores, "first": {k: _num(x) for k, x in (first.get("scores") or {}).items()},
            "redone": flagged, "problems": (last.get("problems") or [])[:20],
            "summary": str(last.get("summary", ""))[:500], "checks": checks}


def step_meta(store, v):
    sc, wd = _script(store, v), store.workdir(v)
    long_url = None
    if sc.teaser_of:
        try:
            up = store.get(sc.teaser_of).steps.get("upload", {})
            long_url = f"https://youtu.be/{up['video_id']}" if up.get("privacy") == "public" else None
        except (OSError, TypeError, KeyError):
            pass
    lead = v.steps.get("cut", {}).get("lead", 0.0)  # chapter stamps count the logo bumper
    starts = [s + lead for s in v.steps.get("music", {}).get("chapter_starts") or []] or None
    st = v.steps.get("story", {})
    wiki = st.get("wikipedia") if st.get("true_story") else ""
    url = f"https://en.wikipedia.org/wiki/{quote(wiki.replace(' ', '_'))}" if wiki else None
    m = meta.write(sc, v.kind, starts, long_url, sources_url=url)
    if v.kind == "long":
        art = None
        try:
            refs = {k: Path(p) for k, p in v.steps["cast"]["refs"].items()}
            locs = {k: Path(p) for k, p in v.steps["cast"].get("locations", {}).items()}
            art = keys.key_art(sc, wd, refs, locs)
        except (llm.LLMError, KeyError, ValueError, TypeError, OSError, RuntimeError) as e:
            print("key art unavailable, using the first keyframe:", e)
        key = art or Path(v.steps["keys"]["files"][sc.beats[0].id])
        thumb.make(key, m["thumb_words"] or sc.title, wd / "thumb.jpg", font="cinzel")
        m["thumb_from"] = "keyart" if art else "keyframe"
    return m


STEP_FNS = {"story": step_story, "script": step_script, "cast": step_cast, "keys": step_keys, "voice": step_voice,
            "motion": step_motion, "music": step_music, "sound": step_sound, "cut": step_cut,
            "review": step_review, "meta": step_meta}


# ---------------------------------------------------------------- scheduling

def _buffer(vids, kind) -> int:
    return sum(v.kind == kind and v.status == "ready" for v in vids)


def backoff_s(fails: int) -> int:
    return min(3600, 60 * 2 ** fails)


def _drops_path():
    return runtime.cfg().data_dir / "producer.json"


def _halted(now: datetime) -> str | None:
    st = jsonio.read(_drops_path(), {"drops": []})
    recent = [d for d in st["drops"] if now - datetime.fromisoformat(d) < timedelta(hours=HALT_WINDOW_H)]
    if len(recent) >= HALT_AFTER_DROPS:
        until = max(datetime.fromisoformat(d) for d in recent) + timedelta(hours=HALT_FOR_H)
        if now < until:
            return until.strftime("%Y-%m-%d %H:%M UTC")
    return None


def _record_drop(now: datetime) -> None:
    st = jsonio.read(_drops_path(), {"drops": []})
    st["drops"] = (st["drops"] + [now.isoformat()])[-20:]
    jsonio.write(_drops_path(), st)
    until = _halted(now)
    if until:
        telegram.send(f"{HALT_AFTER_DROPS} videos failed within {HALT_WINDOW_H} h, so new videos are halted until {until} "
                      "to protect the free credit. Check `python -m sf status`.")


def _choose(store, ledger):
    vids = store.all()
    working = [v for v in vids if v.status in ("new", "working")]
    for kind in ("long", "short"):
        if _buffer(vids, kind) >= BUFFER[kind]:
            continue
        mine = [v for v in working if v.kind == kind]
        if mine:
            return mine[0]
        if _halted(datetime.now(timezone.utc)):
            continue
        if kind == "short" and story.film_to_cut(store) is None:
            continue  # Shorts are only ever cut from a film
        spare = ledger.modal_left() - (START_RESERVE["long"] if kind == "short" else 0)
        if spare >= START_RESERVE[kind]:
            return store.new(kind)
    return None


def run_once(store: VideoStore, ledger=None) -> str:
    ledger = ledger or runtime.ledger()
    c = runtime.cfg()
    if c.require_gemini and not c.gemini_key:
        return "waiting for setup: add GEMINI_API_KEY to .env (docs/SETUP.md step 2)"
    v = _choose(store, ledger)
    if v is None:
        vids = store.all()
        if all(_buffer(vids, k) >= BUFFER[k] for k in BUFFER):
            return "idle: buffer full"
        until = _halted(datetime.now(timezone.utc))
        if until:
            return f"waiting: new videos halted until {until} after repeated failures"
        return f"waiting for credit reset (${ledger.modal_left():.2f} left this month)"
    step = next_step(v)
    try:
        result = STEP_FNS[step](store, v) or {}
    except (BudgetWait, cf_image.BudgetExceeded, llm.QuotaExhausted) as e:
        v.note = str(e)
        store.save(v)
        return f"waiting for credit reset: {e}"
    except review.Rejected as e:
        v.status, v.note = "failed", f"review: {e}"[:500]
        store.save(v)
        telegram.send(f"The director's review stopped a {v.kind} video: {e}")
        _record_drop(datetime.now(timezone.utc))
        return f"rejected {v.id}: {e}"
    except Exception as e:  # noqa: BLE001 - any step failure is recorded and retried
        v.fails += 1
        v.note = f"{step} failed: {type(e).__name__}: {str(e)[:400]}"
        if v.fails >= MAX_FAILS:
            v.status = "failed"
            store.save(v)
            if step in ("motion", "music", "cut"):
                render_local.cleanup(v.id)  # don't leave a dropped video's files billing in the work volume
            telegram.send(f"A {v.kind} video failed at step '{step}' after {v.fails} tries and was dropped:\n{v.note}")
            _record_drop(datetime.now(timezone.utc))
        store.save(v)
        return f"error (retry in {backoff_s(v.fails)}s): {v.id} {v.note}"
    v.fails, v.note = 0, ""
    store.mark(v, step, **result)
    if step == "meta":
        v.status = "ready"
        store.save(v)
        telegram.send(f"Ready to publish ({v.kind}): {result.get('title', '')}")
    return f"did {v.kind} {v.id} {step}"
