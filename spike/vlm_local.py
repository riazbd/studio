"""Backup vision model on the Kaggle GPU (Qwen2.5-VL-7B-Instruct, Apache-2.0, 4-bit). Used when Gemini is
unavailable. Takes one or more images (several frames of a clip count as a short video)."""
import json, re

_VLM = {}


def _load():
    if "m" in _VLM:
        return _VLM["m"], _VLM["p"]
    import torch
    from transformers import AutoProcessor, BitsAndBytesConfig, Qwen2_5_VLForConditionalGeneration
    name = "Qwen/Qwen2.5-VL-7B-Instruct"
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16, bnb_4bit_quant_type="nf4")
    m = Qwen2_5_VLForConditionalGeneration.from_pretrained(name, quantization_config=q, device_map="cuda:0", torch_dtype=torch.float16)
    p = AutoProcessor.from_pretrained(name, min_pixels=256 * 28 * 28, max_pixels=1024 * 28 * 28)
    _VLM.update(m=m, p=p)
    return m, p


def unload():
    import gc, torch
    _VLM.clear(); gc.collect(); torch.cuda.empty_cache()


def ask_local(images, prompt, max_new_tokens=1500, sample=False):
    from PIL import Image
    m, p = _load()
    ims = [Image.open(i).convert("RGB") if isinstance(i, str) else i for i in (images if isinstance(images, (list, tuple)) else [images])]
    content = [{"type": "image"} for _ in ims] + [{"type": "text", "text": prompt}]
    text = p.apply_chat_template([{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True)
    inp = p(text=[text], images=ims, return_tensors="pt").to(m.device)
    gen = dict(do_sample=True, temperature=0.5, top_p=0.9) if sample else dict(do_sample=False)
    out = m.generate(**inp, max_new_tokens=max_new_tokens, **gen)
    ans = p.batch_decode(out[:, inp["input_ids"].shape[1]:], skip_special_tokens=True)[0]
    j = re.search(r"\{.*\}", ans, re.S)
    if not j:
        raise ValueError("no JSON from local VLM: " + ans[:200])
    s = re.sub(r"//[^\n]*", "", j.group(0))                     # tolerate comments copied from the schema
    s = re.sub(r",\s*([}\]])", r"\1", s)
    s = re.sub(r"\btrue\|false\b|\bTrue\b", "true", s).replace("False", "false").replace("None", "null")
    for cand in (s, s[:s.rfind("}") + 1], re.sub(r"(?<=[{,\s])'([^']*)'\s*:", r'"\1":', s)):
        try:
            return _normalise(json.loads(cand), *_seen_size(ims[0]))
        except Exception:
            continue
    raise ValueError("unparseable JSON from local VLM")


def _seen_size(im, f=28, max_px=1024 * 28 * 28, min_px=256 * 28 * 28):
    """The size Qwen2.5-VL actually looked at (its smart_resize); its boxes are in these pixels."""
    import math
    w, h = im.size
    hb, wb = max(f, round(h / f) * f), max(f, round(w / f) * f)
    if hb * wb > max_px:
        b = math.sqrt(h * w / max_px); hb, wb = math.floor(h / b / f) * f, math.floor(w / b / f) * f
    elif hb * wb < min_px:
        b = math.sqrt(min_px / (h * w)); hb, wb = math.ceil(h * b / f) * f, math.ceil(w * b / f) * f
    return wb, hb


def _normalise(d, W, H):
    """Boxes and points to 0..1 fractions of the picture, which is what the engine works in."""
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "box" and isinstance(v, list) and len(v) == 4 and all(isinstance(x, (int, float)) for x in v) and max(v) > 1.5:
                    o[k] = [min(1.0, max(0.0, v[0] / W)), min(1.0, max(0.0, v[1] / H)), min(1.0, max(0.0, v[2] / W)), min(1.0, max(0.0, v[3] / H))]
                elif k in ("x", "y") and isinstance(v, (int, float)) and v > 1.5:
                    o[k] = min(1.0, v / (W if k == "x" else H))
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        return o
    return walk(d)
