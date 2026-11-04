"""The channel's fixed visual style (from the approved Hachiko spike, spike/plan_v3.json)."""

_BASE = ("anime film still in the style of Studio Ghibli, hand-painted watercolor backgrounds, soft warm natural light, "
         "lush detailed scenery, gentle 1990s Japanese hand-drawn animation")
_FRAMING = {"short": "vertical 9:16 framing", "long": "wide cinematic 16:9 framing"}


def style(kind: str) -> str:
    return f"{_BASE}, clean cel shading, nostalgic atmosphere, {_FRAMING[kind]}"


def style_env(kind: str) -> str:
    """People-free shots: without 'cel shading' the model stops inventing faces."""
    return f"{_BASE}, nostalgic atmosphere, {_FRAMING[kind]}"
