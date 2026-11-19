"""The fake detector: show a finished clip to a vision model and ask what a careful viewer would find unnatural.
Gemini watches the actual video; the local backup sees evenly spaced frames."""
import base64, json, os, subprocess

FAKE_PROMPT = """You are a strict animation supervisor. This is a short cozy animated shot made from ONE painted still image:
the motion (rain, snow, wind in plants, water, clouds, light, particles, smoke) is added by a physics engine.
Find everything a careful viewer would notice as fake or wrong. Check especially:
- melting, warping, wobbling or stretching of things that must be rigid (buildings, people, animals, furniture, posts, faces)
- rain/snow where it cannot be (indoors, under a roof, in front of nearer objects it should be behind)
- frozen streaks or flakes painted into the image that do not move while other things do
- uniform, repetitive or grid-like patterns; seams; lines that appear and stay
- lights flickering that should be steady (electric lamps) or flames that do not flicker
- motion that disagrees with the wind direction, or the scene moving as a single sheet
- colours/brightness that do not match the time of day or the light
Answer JSON only: {"faults": [{"what": "...", "where": "...", "severity": 1-5}], "realism_1_10": n, "pass": true|false}
pass is false if any fault has severity >= 3."""


def _frames(video, n=6, ffmpeg="ffmpeg"):
    out = []
    dur = float(subprocess.run([ffmpeg, "-i", video], capture_output=True, text=True).stderr.split("Duration: ")[1].split(",")[0].split(":")[-1])
    for k in range(n):
        f = f"{video}.chk{k}.jpg"
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", f"{(k + 0.5) * dur / n:.2f}", "-i", video, "-frames:v", "1", "-vf", "scale=960:-2", f], check=True)
        out.append(f)
    return out


def check(video, ask_video=None, ask_local=None, ffmpeg="ffmpeg"):
    """ask_video(path, prompt) -> dict uses Gemini on a small proxy of the video; ask_local(frames, prompt) is the backup."""
    small = video + ".chk.mp4"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", video, "-vf", "scale=854:-2", "-c:v", "libx264", "-crf", "30", "-an", small], check=True)
    try:
        if ask_video:
            return dict(ask_video(small, FAKE_PROMPT), judge="gemini")
    except Exception as e:
        print("gemini fake check failed:", str(e)[:120])
    if ask_local:
        return dict(ask_local(_frames(video, ffmpeg=ffmpeg), FAKE_PROMPT + " The images are frames 0..5 of the clip in time order."), judge="local")
    return {"faults": [], "pass": None, "judge": "none"}
