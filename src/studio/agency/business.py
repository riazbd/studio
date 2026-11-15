"""Sponsorship and business development (16 Nov 2026; the owner: "identify relevant potential sponsors and affiliate
opportunities ... prepare outreach drafts, sponsorship packages, and disclosure requirements. Never send outreach, make
commitments, or publish promotional content without owner approval"). From the channel's real numbers: whether it is
large enough to approach anyone yet (a sponsor buys an audience; a channel of a few hundred views has none to sell),
the kinds of sponsor and affiliate programme that fit its niche and viewers (a model's suggestion, each to be checked
before any contact), a media kit of measured numbers only, an outreach draft, and the disclosure rules any paid mention
must follow. Nothing here is ever sent."""
from datetime import datetime

from studio.core import jsonio
from studio.core.errors import LLMError
from studio.providers import llm

READY_SUBSCRIBERS = 1000  # below this the agency does not approach sponsors: there is too little audience to offer
READY_VIEWS = 1000  # typical views a video, the other thing a sponsor pays for
MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash")
DISCLOSURE = ("Tick YouTube's \"includes paid promotion\" box on any video with a sponsor, product placement or endorsement (YouTube policy).",
              "Say it in the video and the description, clearly and before the mention: \"This video is sponsored by ...\" (US FTC Endorsement Guides; UK ASA rules).",
              "Affiliate links are disclosed beside the link, every time, not only at the end of the description.",
              "No sponsor for financial products the viewer could lose money on without the regulator's warning, and never a sponsor's claim the film's facts do not hold.")
ASK = """A documentary YouTube channel: {channel}. {audience}
Suggest 3 to 6 kinds of sponsor or affiliate programme that fit its viewers and subjects. For each: the kind, why it fits,
a fit score 1 to 5, and 1 to 3 example kinds of company (generic, not named brands unless they run a public programme).
Return JSON {{"categories": [{{"kind": "", "why": "", "fit": 3, "examples": [""]}}]}}"""


def run(channel, stats: dict, analytics: dict, now: datetime) -> dict:
    subs = int(stats.get("subscribers") or 0)
    views = [int(v.get("views") or 0) for v in analytics.get("videos") or []]
    typical = sorted(views)[len(views) // 2] if views else 0
    ready = subs >= READY_SUBSCRIBERS and typical >= READY_VIEWS
    try:
        got = llm.complete(ASK.format(channel=f"{channel.name}, a channel of {channel.niche or channel.format}",
                                      audience=f"Its viewers: {channel.audience}." if channel.audience else ""), json_schema={}, temperature=0.4, models=MODELS)
    except LLMError:
        got = {}
    cats = [{"kind": str(c["kind"])[:80], "why": str(c.get("why", ""))[:200], "fit": int(c.get("fit") or 0) if str(c.get("fit", "")).isdigit() else 0,
             "examples": [str(x)[:60] for x in c.get("examples") or []][:3], "check": "verify the programme and its terms before any contact"}
            for c in (got.get("categories") if isinstance(got, dict) else None) or [] if isinstance(c, dict) and c.get("kind")][:6]
    kit = {"channel": channel.name, "niche": channel.niche, "subscribers": subs, "videos": len(views), "typical_views": typical,
           "measured": now.isoformat(timespec="seconds")}
    out = {"at": now.isoformat(timespec="seconds"), "ready": ready,
           "why": ("large enough to approach sponsors" if ready else
                   f"not yet: {subs} subscribers and about {typical} views a video; a sponsor buys an audience, so the agency waits for "
                   f"{READY_SUBSCRIBERS} subscribers and {READY_VIEWS} views a video before approaching anyone"),
           "categories": cats, "media_kit": kit, "disclosure": list(DISCLOSURE),
           "outreach": {"status": "draft: never sent; the owner approves and sends", "text":
                        f"Hello, I run {channel.name}, a documentary channel of {channel.niche or channel.format}. Our videos reach about "
                        f"{typical} viewers each, and {subs} subscribers follow the channel. If our viewers fit yours, I would be glad to "
                        "talk about a clearly disclosed sponsorship. [owner: check the numbers and the company before sending]"}}
    jsonio.write(channel.data / "agency" / "business.json", out)
    return out
