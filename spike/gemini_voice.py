"""Gemini TTS samples (same text as the Kokoro samples) for the owner to compare by ear."""
import base64, json, sys, time, urllib.request, urllib.error, wave
from env import load
from voice_samples_text import TEXT

STYLES = {
    "": "Read this like a warm, gentle bedtime storyteller: slow, intimate, with soft pauses. ",
    "slow_whisper": "Read this very slowly and softly, almost a whisper, like telling a story to someone falling asleep, with long gentle pauses: ",
    "tender": "Read this with quiet tenderness and a little ache in the voice, as if remembering someone you miss, unhurried: ",
    "natural": "Read this naturally and warmly, like a friend telling a small true story, at a calm conversational pace: ",
}
ALL = ["Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede", "Callirrhoe", "Autonoe", "Enceladus", "Iapetus",
       "Umbriel", "Algieba", "Despina", "Erinome", "Algenib", "Rasalgethi", "Laomedeia", "Achernar", "Alnilam", "Schedar",
       "Gacrux", "Pulcherrima", "Achird", "Zubenelgenubi", "Vindemiatrix", "Sadachbia", "Sadaltager", "Sulafat"]
DONE = {"Sulafat", "Achernar", "Vindemiatrix", "Algieba"}
JOBS = [("Sulafat", k) for k in ("slow_whisper", "tender", "natural")] + [(v, "") for v in ALL if v not in DONE]
MODELS = ["gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
keys = load()["GEMINI_KEYS"]
import os
os.makedirs("../test-results/voices/more", exist_ok=True)
for v, style in JOBS:
    STYLE = STYLES[style]
    out = f"../test-results/voices/more/{'Sulafat_' + style if style else v}.wav"
    if os.path.exists(out):
        continue
    done = False
    for m in MODELS:
        for k in keys:
            body = {"contents": [{"parts": [{"text": STYLE + TEXT}]}],
                    "generationConfig": {"responseModalities": ["AUDIO"],
                                         "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}}}}
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                         data=json.dumps(body).encode(), headers={"x-goog-api-key": k, "Content-Type": "application/json"})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=120))
                pcm = base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
                with wave.open(out, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
                print(os.path.basename(out), "ok", f"{len(pcm) / 48000:.1f}s", flush=True); done = True; break
            except urllib.error.HTTPError as e:
                last = f"{m} {e.code} {e.read()[:120]!r}"
            except Exception as e:
                last = f"{m} {type(e).__name__}"
        if done:
            break
    if not done:
        print(v, "FAILED:", last)
