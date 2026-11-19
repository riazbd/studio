"""Join the effect clips with crossfades and a calm music bed into one preview video.
Usage: python make_preview.py <clips_dir> <out.mp4>"""
import glob, os, subprocess, sys

clips_dir, out = sys.argv[1], sys.argv[2]
order = ["night", "sunshower", "storm", "snowfall", "snow", "autumn", "interior", "night_fireflies", "interior_rain"]
clips = [os.path.join(clips_dir, f"{n}.mp4") for n in order if os.path.exists(os.path.join(clips_dir, f"{n}.mp4"))]
music = sorted(glob.glob(os.path.join(os.path.dirname(__file__), "..", "assets", "music", "calm", "*.mp3")))[0]
clip_len, fade = 10.0, 1.2

inputs, chain = [], ""
for c in clips:
    inputs += ["-i", c]
last = "[0:v]"
for i in range(1, len(clips)):
    off = i * (clip_len - fade)
    tag = f"[v{i}]"
    chain += f"{last}[{i}:v]xfade=transition=fade:duration={fade}:offset={off:.2f}{tag};"
    last = tag
total = len(clips) * clip_len - (len(clips) - 1) * fade
chain += f"{last}fade=t=in:st=0:d=1,fade=t=out:st={total - 1.5:.2f}:d=1.5[vout];"
chain += f"[{len(clips)}:a]atrim=0:{total:.2f},volume=0.6,afade=t=in:st=0:d=2,afade=t=out:st={total - 2.5:.2f}:d=2.5[aout]"
cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-i", music, "-filter_complex", chain,
       "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "192k", "-shortest", out]
subprocess.run(cmd, check=True)
print("wrote", out, f"{total:.1f}s", "music:", os.path.basename(music))
