"""Assemble the new physical engine into one Kaggle script and push it.
Usage: python build_engine.py shots.json      (shots.json: {name: {"image": file, "intent": {...}, "desc": {...}, "seconds": 10}})"""
import json, os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
shots = json.load(open(sys.argv[1], encoding="utf-8"))
old = open(os.path.join(here, "kaggle_fx", "fx.py"), encoding="utf-8").read()
header = old[:old.index("# ---------------------------------------------------------------- effects")]   # installs, models, analyse()

def module(name):
    src = open(os.path.join(here, name), encoding="utf-8").read()
    if 'if __name__ == "__main__":' in src:
        src = src[:src.index('if __name__ == "__main__":')]
    lines = [l for l in src.splitlines() if "# local-import" not in l]
    return f"\n# ================================================================ {name}\n" + "\n".join(lines) + "\n"

kaggle_env = '''
def load():
    p = glob.glob("/kaggle/input/**/gemini_keys.txt", recursive=True)
    return {"GEMINI_KEYS": [k.strip() for k in open(p[0]).read().split(",") if k.strip()] if p else []}
'''
body = kaggle_env + "".join(module(m) for m in ("vlm_local.py", "fake_check.py", "scene_understand.py", "lightmodel.py", "seasonmodel.py", "derive.py", "world.py", "rain2.py",
                                    "engine_fx.py", "glass.py", "beams.py", "audio_engine.py", "engine_main.py"))
main = '''
# ================================================================ run
import re
def _ffmpeg():
    import shutil, imageio_ffmpeg
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

sh(f"{sys.executable} -m pip install -q bitsandbytes")   # transformers is already imported; Kaggle's is new enough
for _name, _cfg in CONFIG.items():                     # 1. read every image (Gemini, else the local model)
    _cfg["image_path"] = glob.glob(f"/kaggle/input/**/{_cfg['image']}", recursive=True)[0]
    if not _cfg.get("desc"):
        _t = time.time()
        for _try in range(3):
            try:
                _cfg["desc"] = ask(_cfg["image_path"])
                break
            except Exception as _ex:
                log(_name, f"scene read attempt {_try + 1} failed", repr(_ex)[:120])
        if not _cfg.get("desc"):
            # never drop a shot: a conservative reading from the story's own picture description
            _hint = (_cfg.get("hint") or "").lower()
            _indoor = bool(re.search(r"\\b(inside|indoors?|kitchen|room|bedroom|interior|hallway|attic|cafe|shop|office)\\b", _hint))
            _cfg["desc"] = {"setting": "indoor" if _indoor else "outdoor", "camera_behind_glass": _indoor, "regions": [],
                            "light_sources": [], "wind": {"direction": "none", "strength": 0}, "fallback": True}
            log(_name, "scene read FALLBACK", "indoor" if _indoor else "outdoor")
        json.dump(_cfg["desc"], open(f"{OUT}/{_name}_desc.json", "w"), indent=1)
        log(_name, f"scene read in {time.time() - _t:.0f}s")
unload()
for _name, _cfg in CONFIG.items():                     # 2. render
    if not _cfg.get("desc"):
        continue
    try:
        render_shot(_name, _cfg, analyse, dev, OUT, _ffmpeg())
        _ev = json.load(open(f"{OUT}/{_name}_events.json"))
        write_wav(f"{OUT}/{_name}_amb.wav", mix(_ev, _ev["seconds"], seed=abs(hash(_name)) % 1000))
        sh(f"{_ffmpeg()} -y -loglevel error -i {OUT}/{_name}.mp4 -i {OUT}/{_name}_amb.wav -c:v copy -c:a aac -b:a 192k -shortest {OUT}/{_name}_sound.mp4")
    except Exception as _ex:
        import traceback; traceback.print_exc(); log(_name, "FAILED", repr(_ex))
    torch.cuda.empty_cache()
_report = {}
for _name in CONFIG:                                   # 3. the fake detector watches every finished clip
    _v = f"{OUT}/{_name}.mp4"
    if os.path.exists(_v) and not SKIP_FAKE:
        try:
            _report[_name] = check(_v, ask_video=ask_video, ask_local=ask_local, ffmpeg=_ffmpeg())
        except Exception as _ex:
            _report[_name] = {"error": repr(_ex)[:300]}
        log(_name, "fake check:", json.dumps(_report[_name])[:600])
        for _f in glob.glob(_v + ".chk*"):
            os.remove(_f)
json.dump(_report, open(f"{OUT}/fake_report.json", "w"), indent=1)
log("all done")
'''
SOURCES = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--sources=")),
               ["mdnuruddinriaz/cozy-scenes-9b", "mdnuruddinriaz/cozy-storm-9b", "mdnuruddinriaz/cozy-cands-9b", "mdnuruddinriaz/cozy-snowfall-9b"])
SKIP_FAKE = "--no-fake-check" in sys.argv
script = f"SKIP_FAKE = {SKIP_FAKE}\nFX_CONFIG_JSON = {json.dumps(json.dumps(shots))}\n" + header + body + main
build = os.path.join(here, "kaggle_engine_build")
os.makedirs(build, exist_ok=True)
open(os.path.join(build, "engine_run.py"), "w", encoding="utf-8").write(script)
import ast; ast.parse(script)
json.dump({"id": "mdnuruddinriaz/cozy-engine", "title": "cozy-engine", "code_file": "engine_run.py", "language": "python",
           "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
           "dataset_sources": ["mdnuruddinriaz/cozy-secrets"], "kernel_sources": SOURCES,
           "competition_sources": [], "machine_shape": "NvidiaTeslaT4"}, open(os.path.join(build, "kernel-metadata.json"), "w"), indent=1)
print("assembled", len(script.splitlines()), "lines;", list(shots))
if "--push" in sys.argv:
    sys.exit(subprocess.run([sys.executable, os.path.join(here, "kg.py"), "kernels", "push", "-p", build]).returncode)
