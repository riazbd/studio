"""The scene kinds of visuals v3 (10 Nov 2026) and the check each kind's data must pass before it is drawn.

Eight pilots showed that pictures found by search are where films go wrong: strangers, branch offices, event days,
a currency exchange in Armenia. So every scene is drawn by code from the film's own facts, except people, who are the
picture their Wikipedia editors chose. A number no fact holds never reaches the screen; a scene left with nothing to
show is refused, and the planner's other beats carry the time."""
import re

from studio.production import icons
from studio.production.shots import _backed, _fact_id

KINDS = ("map", "portrait", "picture", "drawing", "footage", "counter", "bars", "line", "versus", "timeline", "flow", "document", "icons", "title", "ranking")
PLANNED = tuple(k for k in KINDS if k not in ("icons", "footage"))  # what a new plan may ask for; old plans still draw icons and footage (stock left 16 Nov 2026)
ACTIONS = ("sell", "buy", "lend", "borrow", "pay", "owe", "attack", "defend", "move", "compete", "agree")
TITLE, NAME, NOTE, LABEL, UNIT, TEXT, DATE = 60, 30, 40, 20, 12, 50, 24
QUESTION = 90  # characters of a chapter title or question
NUMBER = 20  # characters of a number shown large: a 30-character one did not fit a counter at its smallest size
DRAWN = tuple(k for k in KINDS if k not in ("map", "portrait", "picture", "drawing", "footage"))  # scenes that draw their own words: nothing is laid over them
FRAMES = ("full", "inset", "split", "duo")  # how a photograph stands in the frame (visuals v4, 15 Nov 2026)
MOVES = ("push", "pull", "left", "right", "rise")  # the camera on it, chosen for what the picture shows
WINDOW = 60  # characters of a document shown either side of its marked words
SEARCH = 60  # characters of a footage search: 2 to 6 plain words of what the clip shows
SHOWS = 160  # characters of what a drawing shows: one concrete scene in plain words


def number(text: str) -> tuple[float | None, str]:
    """The value and unit of "$24 billion" (24.0, "$billion") or "15%" (15.0, "%")."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    if not m:
        return None, ""
    unit = text.replace(m.group(), "", 1).strip()
    unit = (unit[0] + unit[1:].strip()) if unit and unit[0] in "$£€" else unit  # "" is in every string
    return float(m.group().replace(",", "")), unit


def _short(raw, limit: int) -> str:
    """The text with its spaces tidied, or "" when it is longer than limit. Never cut: "16 September 1992" cut to 16
    characters said 199."""
    text = " ".join(str(raw or "").split())
    return text if len(text) <= limit else ""


def _held(text: str, fact_id, pack: list[dict], said: str) -> bool:
    """A number shown is held by its own fact when one is named, else by the narration or any fact."""
    facts = {e["id"]: e for e in pack}
    if fact_id is not None:
        return _backed(text, facts.get(_fact_id(fact_id, pack)))
    return _backed(text, {"quote": said + " " + " ".join(e["quote"] for e in pack)})


def _on(raw) -> dict:
    """The words an element arrives on, when the planner named them."""
    words = raw.get("on") if isinstance(raw, dict) else None
    return {"on": " ".join(words.split())} if isinstance(words, str) and 0 < len(words.strip()) <= 80 else {}


def _cited(*ids) -> list[str]:
    """The fact ids a scene's numbers come from, for the source line under it."""
    return sorted({str(i) for i in ids if i is not None})


def _values(raw_items, pack: list[dict], low: int, high: int) -> list[dict] | None:
    """Labelled values, every one held by its fact; None when any is not, or there are too few or too many."""
    items = raw_items if isinstance(raw_items, list) else []
    if not low <= len(items) <= high:
        return None
    out = []
    for it in items:
        if not isinstance(it, dict) or not isinstance(it.get("value"), (int, float)) or isinstance(it.get("value"), bool):
            return None
        if not _held(str(it["value"]), it.get("fact"), pack, ""):
            return None
        label = _short(it.get("label"), LABEL)
        if not label:  # a bar with no name says nothing
            return None
        out.append({"label": label, "value": it["value"], **_on(it)})
    return out


def _side(raw, pack: list[dict], said: str) -> dict | None:
    if not isinstance(raw, dict) or not _short(raw.get("name"), NAME):
        return None
    side = {"name": _short(raw.get("name"), NAME), "note": _short(raw.get("note"), NOTE), **_on(raw)}
    shown = _short(raw.get("number"), NUMBER)
    if re.search(r"\d", shown) and _held(shown, raw.get("fact"), pack, said):
        side["number"] = shown
    return side


def _actor(raw) -> dict | None:
    if not isinstance(raw, dict) or not _short(raw.get("name"), NAME):
        return None
    return {"name": _short(raw.get("name"), NAME), "icon": icons.name(raw.get("icon")), **_on(raw)}


def quote_window(quote: str, mark: str) -> str:
    """The marked words with about WINDOW characters either side, cut on spaces."""
    i = quote.index(mark)
    lo, hi = max(0, i - WINDOW), min(len(quote), i + len(mark) + WINDOW)
    lo = quote.rfind(" ", 0, lo) + 1 if lo else 0
    hi = quote.find(" ", hi) if hi < len(quote) and quote.find(" ", hi) != -1 else len(quote)
    return ("…" if lo else "") + quote[lo:hi].strip() + ("…" if hi < len(quote) else "")


def _picture(raw: dict, pack: list[dict], said: str, place: str, pictures) -> dict | None:
    """One of the film's photographs, framed and moved as the planner chose: whole, in a mount, beside a number its fact
    holds, or beside another of the film's photographs."""
    pics = {x.get("id"): x for x in pictures}
    pic = pics.get(raw.get("picture"))
    if not pic:
        return None
    out = {"kind": "picture", "picture": pic["id"], **{k: pic[k] for k in ("image", "credit", "source_title", "caption") if k in pic}, "place": place,
           "frame": raw.get("frame") if raw.get("frame") in FRAMES else "full", "move": raw.get("move") if raw.get("move") in MOVES else "push"}
    if pic.get("object") and out["frame"] == "full":
        out["frame"] = "inset"  # a scanned note cropped to fill the frame loses its edges and reads as wallpaper
    if out["frame"] == "split":
        shown, label = _short(raw.get("number"), NUMBER), _short(raw.get("label"), NOTE)
        if re.search(r"\d", shown) and label and raw.get("fact") is not None and _held(shown, raw.get("fact"), pack, said):
            out.update({"number": shown, "label": label, "facts": _cited(_fact_id(raw.get("fact"), pack)), **_on(raw)})
        else:
            out["frame"] = "full"  # a number no fact holds never reaches the screen; the picture still does
    if out["frame"] == "duo":
        other = pics.get(raw.get("with"))
        if other and other["id"] != pic["id"]:
            out.update({"with": other["id"], "image2": other["image"], "credit2": other.get("credit", "")})
        else:
            out["frame"] = "full"
    return out


def scene(raw, pack: list[dict], sentence: str, said: str, place: str, pictures: list[dict] = ()) -> dict | None:
    """The checked scene, or None. sentence: the words the scene starts on; said: the whole narration; pictures: the
    film's own photographs (production.pictures), the only ones a picture scene may show."""
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    if kind == "drawing":  # the channel's drawn style (16 Nov 2026): what the scene shows; assets draws it
        shows = _short(raw.get("shows"), SHOWS)
        move = raw.get("move") if raw.get("move") in MOVES else "push"
        return {"kind": "drawing", "shows": shows, "move": move, "place": place} if shows else None
    if kind == "footage":  # real activity in motion (visuals v5); assets finds a clip a model judges on subject, or drops it
        search = _short(raw.get("search"), SEARCH)
        return {"kind": "footage", "search": search, "place": _short(raw.get("place"), NAME) or place} if search else None
    if kind == "archive":  # the eight pilots' photo searches: no longer planned, and never the story's map in their place
        return None
    if kind not in KINDS and kind != "paper":
        return None
    if kind == "paper":
        return {"kind": "paper"}
    if kind == "map":
        places = [_short(p, NAME) for p in raw.get("places") or [] if _short(p, NAME)]
        if not places:
            return None
        route = [_short(p, NAME) for p in raw.get("route") or [] if _short(p, NAME)]
        return {"kind": "map", "places": places, **({"route": route} if len(route) == 2 else {})}
    if kind == "picture":
        return _picture(raw, pack, said, place, pictures)
    if kind == "portrait":
        who = _short(raw.get("entity"), NAME)
        return {"kind": "portrait", "entity": who, "place": place} if who else None
    if kind == "counter":
        shown = re.sub(r"^(~|about |around |nearly |almost )", "", _short(raw.get("number"), NUMBER), flags=re.I).strip()  # "25 ~%" on screen
        value, unit = number(shown)
        if value is None or re.search(r"\d", unit) or (not unit and value.is_integer() and 1500 <= value <= 2100) or not _held(shown, raw.get("fact"), pack, said) or raw.get("fact") is None or not _short(raw.get("label"), NOTE):
            return None  # a bare number says nothing: the sixteenth pilot showed "£1 billion" counting nothing
        return {"kind": "counter", "number": shown, "value": value, "unit": unit, "label": _short(raw.get("label"), NOTE), "facts": _cited(_fact_id(raw.get("fact"), pack)), **_on(raw)}
    if kind in ("bars", "ranking"):
        low, high, key = (2, 5, "bars") if kind == "bars" else (3, 6, "items")
        values = _values(raw.get(key), pack, low, high)
        if values is None:
            return None
        return {"kind": kind, "title": _short(raw.get("title"), TITLE), "unit": _short(raw.get("unit"), UNIT), key: values,
                "facts": _cited(*(_fact_id(x.get("fact"), pack) for x in raw.get(key)))}
    if kind == "line":
        points = _values(raw.get("points"), pack, 3, 12)
        if points is None:
            return None
        mark = raw.get("mark")
        if not isinstance(mark, int) or isinstance(mark, bool):
            steps = [abs(b["value"] - a["value"]) for a, b in zip(points, points[1:])]
            mark = steps.index(max(steps)) + 1
        return {"kind": "line", "title": _short(raw.get("title"), TITLE), "unit": _short(raw.get("unit"), UNIT), "points": points,
                "mark": min(max(mark, 0), len(points) - 1), "facts": _cited(*(_fact_id(x.get("fact"), pack) for x in raw.get("points")))}
    if kind == "versus":
        left, right = _side(raw.get("left"), pack, said), _side(raw.get("right"), pack, said)
        if not left or not right or "number" not in left or "number" not in right:
            return None  # half a comparison is an empty block (visuals v5, 15 Nov 2026)
        ids = [_fact_id(x.get("fact"), pack) for x, side in ((raw.get("left"), left), (raw.get("right"), right)) if "number" in side and x.get("fact") is not None]
        return {"kind": "versus", "title": _short(raw.get("title"), TITLE), "left": left, "right": right, "facts": _cited(*ids)}
    if kind == "timeline":
        events = []
        for e in raw.get("events") or []:
            date = _short((e or {}).get("date"), DATE) if isinstance(e, dict) else ""
            if re.search(r"\d", date) and _held(date, None, pack, said) and _short(e.get("text"), TEXT):
                events.append({"date": date, "text": _short(e.get("text"), TEXT), "on": e.get("on")})
        return {"kind": "timeline", "events": events[:6]} if len(events) >= 2 else None
    if kind == "flow":
        source, target = _actor(raw.get("source")), _actor(raw.get("target"))
        if not source or not target:
            return None
        amount = _short(raw.get("amount"), NUMBER)
        if not (re.search(r"\d", amount) and _held(amount, raw.get("fact"), pack, said)):
            return None  # two discs and an arrow with no amount drew "Department -> COMPETE -> Google" (15 Nov 2026)
        return {"kind": "flow", "source": source, "target": target, "label": _short(raw.get("label"), NOTE), **_on(raw), "amount": amount,
                "facts": _cited(_fact_id(raw.get("fact"), pack)) if raw.get("fact") is not None else []}
    if kind == "document":
        fact = {e["id"]: e for e in pack}.get(_fact_id(raw.get("fact"), pack))
        mark = str(raw.get("mark") or "").strip()
        if not fact or not mark or mark not in fact["quote"]:
            return None
        return {"kind": "document", "fact": fact["id"], "mark": mark, "quote": quote_window(fact["quote"], mark), "source": fact.get("source", "")}
    if kind == "icons":
        return None  # visuals v4: generic icon discs joined by a verb read as a website (the owner, 15 Nov 2026); old plans still draw
    text = _short(raw.get("text"), QUESTION)
    return {"kind": "title", "text": text} if text else None
