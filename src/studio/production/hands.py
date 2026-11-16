"""Whole hands and whole bodies in every drawn person (the owner, 16 Nov 2026: "AI changes the number of fingers"; the
guest's legs came out wrong). A model reads the whole drawing for each hand and for any fault of the body, then reads
each hand cut out and enlarged, where a finger can be counted; a drawing passes only when every hand is whole. A drawing
is made more than once and the first that passes is used (best); none passing means drawing again."""
import json
from pathlib import Path

from PIL import Image

from studio.core.errors import LLMError
from studio.providers import llm

MODELS = ("gemini-3.6-flash", "gemini-3.8-flash")
PAD = 0.35  # of a hand's box on every side: the wrist and the fingertips stay in the cut
SIDE = 512  # a hand is read at this size

FIND_HEAD = "Find every human hand in this illustration"
FIND = FIND_HEAD + """, and any fault in the people's bodies.
- hands: every visible hand, even a partly hidden one, as a box [ymin, xmin, ymax, xmax] on a 0-1000 scale.
- body: each fault of anatomy you can see: an extra or missing arm or leg, a limb bent the wrong way or joined wrongly, a
  twisted neck, a face that melts, two people fused. Empty when the bodies are right.
Return JSON: {"hands": [{"box": [0, 0, 0, 0]}], "body": ["..."]}"""
FOUND = {"type": "object", "properties": {"hands": {"type": "array", "items": {"type": "object", "properties": {
    "box": {"type": "array", "items": {"type": "integer"}}}, "required": ["box"]}}, "body": {"type": "array", "items": {"type": "string"}}},
    "required": ["hands", "body"]}

READ = """This is one hand cut from an illustration and enlarged. Count its fingers, the thumb included: count only the
fingers you can see. If the cut shows two hands together (clasped, folded, interlaced), judge each hand on its own and give
the most fingers any one of them shows: two clasped hands showing six between them are not a six-fingered hand (17 Nov
2026: whole clasped hands failed as "6 fingers, the anatomy appears normal"). Say whether some are hidden behind an
object, another hand or the edge. Say whether the hand is
wrong in any way a viewer would notice: more than five fingers, two thumbs, fingers fused or melted together, a finger
bending the wrong way, a finger growing from the wrong place.
Return JSON: {"fingers": 5, "hidden": false, "wrong": false, "why": "..."}"""
READ_SCHEMA = {"type": "object", "properties": {"fingers": {"type": "integer"}, "hidden": {"type": "boolean"}, "wrong": {"type": "boolean"},
                                                "why": {"type": "string"}}, "required": ["fingers", "hidden", "wrong"]}


def _cut(path: Path, box: list, i: int) -> Path:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    y0, x0, y1, x1 = (max(0, min(1000, int(v))) for v in box)
    py, px = (y1 - y0) * PAD, (x1 - x0) * PAD
    crop = im.crop((int(max(0, x0 - px) * w / 1000), int(max(0, y0 - py) * h / 1000),
                    int(min(1000, x1 + px) * w / 1000), int(min(1000, y1 + py) * h / 1000)))
    crop.thumbnail((SIDE, SIDE))
    if max(crop.size) < SIDE:
        k = SIDE / max(crop.size)
        crop = crop.resize((max(1, int(crop.width * k)), max(1, int(crop.height * k))), Image.LANCZOS)
    out = path.parent / f"hand_{path.stem}_{i}.png"
    crop.save(out)
    return out


def _reads(cut: Path) -> list[dict]:
    """The hand read by each model on its own; a model that cannot answer now is left out."""
    out = []
    for m in MODELS:
        try:
            r = llm.complete(READ, json_schema=READ_SCHEMA, image_paths=[cut], temperature=0.0, models=(m,))
        except LLMError:
            continue
        out.append(r if isinstance(r, dict) else {})
    return out


def check(path: Path) -> dict:
    """{"ok", "hands": how many, "why"}. No model to read it is no pass: an unread drawing is not a checked one."""
    path = Path(path)
    try:
        found = llm.complete(FIND, json_schema=FOUND, image_paths=[path], temperature=0.0, models=MODELS)
    except LLMError as e:
        return {"ok": False, "hands": 0, "why": f"not read: {e}"[:200]}
    found = found if isinstance(found, dict) else {}
    faults = [str(x) for x in found.get("body") or [] if str(x).strip()]
    boxes = [h["box"] for h in found.get("hands") or [] if isinstance(h, dict) and isinstance(h.get("box"), list) and len(h["box"]) == 4]
    for i, box in enumerate(boxes):
        cut = _cut(path, box, i)
        try:
            reads = _reads(cut)
        finally:
            cut.unlink(missing_ok=True)
        if not reads:
            return {"ok": False, "hands": len(boxes), "why": f"hand {i + 1} not read"}
        for read in reads:  # every reader must find the hand whole: one model alone let a fused hand through (17 Nov 2026)
            n = read.get("fingers")
            if read.get("wrong") or not isinstance(n, int) or n > 5 or (n < 5 and not read.get("hidden")):
                faults.append(f"hand {i + 1}: {n} fingers{', ' + str(read.get('why')) if read.get('why') else ''}")
                break
    return {"ok": not faults, "hands": len(boxes), "why": "; ".join(faults)[:300]}


def best(paths: list[Path]) -> Path | None:
    """The first drawing whose hands and body are whole, or None."""
    for p in paths:
        if check(Path(p))["ok"]:
            return Path(p)
    return None


def report(paths: list[Path]) -> str:
    return json.dumps({Path(p).name: check(Path(p)) for p in paths}, indent=1)
