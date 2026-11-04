"""Fills the publish buffer one resumable step at a time: 1 long video ready, then 2 Shorts ready."""
import json
import shutil
import subprocess
from pathlib import Path

from datetime import datetime, timedelta, timezone

from sf import cf_image, jsonio, keys, llm, meta, render_local, runtime, script, sfx, sound, story, telegram, thumb
from sf import timeline as tl
from sf.render_local import BudgetWait
from sf.script import Script, prompt, tokens
from sf.state import STEPS, VideoStore, next_step

BUFFER = {"long": 1, "short": 2}
START_RESERVE = {"long": 2.5, "short": 1.2}  # Modal $ a whole new video needs before it is started
SHORT_COST = 0.75  # measured Modal $ per Short (end-to-end run, conservative ledger); daily Shorts get their money before a long video does
MAX_FAILS = 6        # with backoff this spans ~2 hours of retries before a video is dropped
HALT_AFTER_DROPS = 2  # this many dropped videos within HALT_WINDOW stops new videos for HALT_FOR
HALT_WINDOW_H, HALT_FOR_H = 48, 24
CLIP_QA_KEEP = 5


# ---------------------------------------------------------------- steps: each returns the dict recorded for the step

def _script(store, v) -> Script:
    return Script.from_dict(json.loads((store.workdir(v) / "script.json").read_text(encoding="utf-8")))


def step_story(store, v):
    return story.pick(v.kind, store)


def step_script(store, v):
    sc = script.write(v.steps["story"], v.kind)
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
    res = render_local.narrate(v.id, sc.narration)
    (store.workdir(v) / "voice.json").write_text(json.dumps(res))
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


def clip_qa(sc: Script, clips: dict[str, Path], qa_dir: Path) -> dict[str, float]:
    """Vision-LLM check of sampled frames: morphing, extra limbs, acting against the prompt, literal metaphors."""
    qa_dir.mkdir(parents=True, exist_ok=True)
    beats = {b.id: b for b in sc.beats}
    scores = {}
    ids = list(clips)
    for g in range(0, len(ids), 3):
        images, legend = [], []
        for bid in ids[g:g + 3]:
            frames = _sample_frames(clips[bid], qa_dir)
            if not frames:
                continue
            first = len(images) + 1
            images += frames
            legend.append(f"Clip {bid} = images {first}-{len(images)} (start, middle, end). Intended motion: "
                          f"{beats[bid].motion}")
        if not images:
            continue
        try:
            res = llm.complete(prompt("qa_clips", legend="\n".join(legend)), json_schema={"results": []},
                               image_paths=images, temperature=0.1)
            for r in llm.keyed(res, "results").get("results", []):
                if r.get("clip") in clips:
                    scores[r["clip"]] = float(r.get("score", 10))
        except (llm.LLMError, ValueError, TypeError) as e:
            print("clip QA unavailable:", e)
    return scores


def step_motion(store, v):
    sc, wd = _script(store, v), store.workdir(v)
    key_files = v.steps["keys"]["files"]
    windows = v.steps["voice"]["windows"]
    render_local.upload_files(v.id, {f"keys/{bid}.png": Path(p) for bid, p in key_files.items()})
    animated = [(b, e - s) for b, (s, e) in zip(sc.beats, windows) if v.kind == "short" or b.animate]
    tasks = render_local.motion_tasks([b.__dict__ for b, _ in animated], [w for _, w in animated], v.kind)
    res = render_local.motion(v.id, tasks, v.kind, stills=[f"{bid}.png" for bid in key_files])
    done = set(res["done"])
    missing = [t for t in tasks if t["output_filename"] not in done]
    if missing:  # one retry with another seed for clips that didn't come out
        for t in missing:
            t["seed"] += 100
        done |= set(render_local.motion(v.id, missing, v.kind, stills=[])["done"])
    # clip QA: re-render bad clips once with a calmer prompt, then fall back to a pan
    clip_dir = wd / "clips"
    clips = {bid: render_local.download(v.id, f"clips/{bid}.mp4", clip_dir / f"{bid}.mp4") for bid in sorted(done)}
    bad = [bid for bid, s in clip_qa(sc, clips, wd / "qa").items() if s < CLIP_QA_KEEP]
    panned = []
    if bad:
        retry = [dict(t, seed=t["seed"] + 7, force=True, prompt="slow subtle motion, every person, animal and object keeps its "
                      "shape, " + t["prompt"]) for t in tasks if t["output_filename"] in bad]
        render_local.motion(v.id, retry, v.kind, stills=[])
        again = {bid: render_local.download(v.id, f"clips/{bid}.mp4", clip_dir / f"{bid}.mp4") for bid in bad}
        still_bad = [bid for bid, s in clip_qa(sc, again, wd / "qa2").items() if s < CLIP_QA_KEEP]
        for bid in still_bad:
            render_local.remove(v.id, f"clips/{bid}.mp4")
            panned.append(bid)
    depth = []
    if v.kind == "long":  # still beats get a 2.5D parallax move from a depth map
        stills = [b.id for b in sc.beats if b.id not in done - set(panned) and b.camera == "parallax"]
        if stills:
            depth = render_local.depth(v.id, [f"{bid}.png" for bid in stills])["done"]
    return {"clips": sorted(done - set(panned)), "panned": panned, "rerendered": bad, "depth": depth}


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


def step_cut(store, v):
    sc = _script(store, v)
    res = render_local.cut(v.id, sc.to_dict(), v.kind, v.steps["voice"]["seconds"])
    render_local.download(v.id, "final.mp4", store.workdir(v) / "final.mp4")
    render_local.cleanup(v.id)
    return {k: res[k] for k in ("seconds", "overflow", "beats") if k in res}


def step_meta(store, v):
    sc, wd = _script(store, v), store.workdir(v)
    long_url = None
    if sc.teaser_of:
        try:
            up = store.get(sc.teaser_of).steps.get("upload", {})
            long_url = f"https://youtu.be/{up['video_id']}" if up.get("privacy") == "public" else None
        except (OSError, TypeError, KeyError):
            pass
    m = meta.write(sc, v.kind, v.steps.get("music", {}).get("chapter_starts"), long_url)
    if v.kind == "long":
        first = sc.beats[0].id
        thumb.make(Path(v.steps["keys"]["files"][first]), m["thumb_words"] or sc.title, wd / "thumb.jpg")
    return m


STEP_FNS = {"story": step_story, "script": step_script, "cast": step_cast, "keys": step_keys, "voice": step_voice,
            "motion": step_motion, "music": step_music, "sound": step_sound, "cut": step_cut, "meta": step_meta}


# ---------------------------------------------------------------- scheduling

def _buffer(vids, kind) -> int:
    return sum(v.kind == kind and v.status == "ready" for v in vids)


def _shorts_reserve(vids, ledger) -> float:
    import calendar
    now = ledger.now()
    days_left = calendar.monthrange(now.year, now.month)[1] - now.day + 1
    return max(0, days_left - _buffer(vids, "short")) * SHORT_COST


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
        spare = ledger.modal_left() - (_shorts_reserve(vids, ledger) if kind == "long" else 0)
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
