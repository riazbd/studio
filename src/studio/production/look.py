"""A look per film (visuals v3, 10 Nov 2026). YouTube penalises mass-produced films that differ by little; a channel's
films should share a brand and still each look like themselves. So every film draws a palette and a type pairing from
fixed sets, never the palette of either of the last two films and never the whole look of any of the last six. The
brand amber stays in every look. The choice is fixed by the film's id, so a re-run draws the same film."""
import hashlib

from studio.core import jsonio

ACCENT = "#f2a31c"  # the channel's amber, in every look
PALETTES = {
    "harbour": {"--accent2": "#c8372d", "--dark1": "#18293d", "--dark2": "#0c1726", "--dark3": "#070c14", "--sea": "#24506e", "--land": "#e6dfcf", "--border": "#b4a98f", "--lit2": "#f7c873"},
    "slate": {"--accent2": "#2f7fb8", "--dark1": "#23272d", "--dark2": "#15181c", "--dark3": "#0b0d10", "--sea": "#2c4a5f", "--land": "#e9e4d8", "--border": "#b8b0a0", "--lit2": "#f6d08a"},
    "forest": {"--accent2": "#2e8b6e", "--dark1": "#17302a", "--dark2": "#0e1f1b", "--dark3": "#08120f", "--sea": "#1f4b57", "--land": "#e5e1cf", "--border": "#b0aa92", "--lit2": "#f5cf7e"},
    "plum": {"--accent2": "#b0466e", "--dark1": "#2a2136", "--dark2": "#1a1424", "--dark3": "#0f0b15", "--sea": "#2a3f63", "--land": "#ebe3d4", "--border": "#bcae9a", "--lit2": "#f7c67a"},
    "rust": {"--accent2": "#3a7ca5", "--dark1": "#2e231b", "--dark2": "#1e1712", "--dark3": "#110d0a", "--sea": "#284f66", "--land": "#ece4d1", "--border": "#bdb096", "--lit2": "#f8cd85"},
}
TYPES = {  # all under the SIL Open Font License, kept in page/fonts with their licences
    "classic": {"sans": "Barlow Condensed", "serif": "Source Serif 4"},
    "press": {"sans": "Oswald", "serif": "Lora"},
    "modern": {"sans": "Roboto Condensed", "serif": "Libre Baskerville"},
}
RECENT_PALETTES, RECENT_LOOKS = 2, 6


def look(palette: str, kind: str) -> dict:
    fonts = TYPES[kind]
    tokens = {"--accent": ACCENT, **PALETTES[palette], "--sans": f"'{fonts['sans']}'", "--serif": f"'{fonts['serif']}'"}
    return {"palette": palette, "type": kind, "tokens": tokens, "fonts": dict(fonts)}


def choose(past: list[dict], seed: str) -> dict:
    """A look for a new film. past: the channel's earlier films' looks, oldest first."""
    no_palette = {x.get("palette") for x in past[-RECENT_PALETTES:]}
    no_look = {(x.get("palette"), x.get("type")) for x in past[-RECENT_LOOKS:]}
    options = [(p, t) for p in PALETTES for t in TYPES if p not in no_palette and (p, t) not in no_look]
    options.sort(key=lambda o: hashlib.sha256(f"{seed}|{o[0]}|{o[1]}".encode()).hexdigest())
    return look(*options[0])  # never empty: 5 palettes x 3 types less 2 palettes and 6 looks leaves at least 3


def past_looks(store, p) -> list[dict]:
    """The looks of the channel's other films, oldest first."""
    out = []
    for q in sorted(store.all(), key=lambda q: (q.created, q.id)):
        if q.id == p.id:
            continue
        plan = jsonio.read(store.workdir(q) / "shots.json", {})
        if isinstance(plan, dict) and plan.get("look"):
            out.append(plan["look"])
    return out
