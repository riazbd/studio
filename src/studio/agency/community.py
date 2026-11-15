"""What the channel's viewers write (16 Nov 2026; the owner: "any public interaction or automated replies must follow
configurable approval and safety rules"). Comments are read; the questions among them are gathered, as subjects for
follow-up films and for the next film's director; a reply is only ever drafted, for the owner to approve. Nothing here
writes to YouTube."""
from datetime import datetime

from studio.core import jsonio
from studio.providers import llm, youtube

DRAFTS = 10  # questions a reply is drafted for at most
MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash")
DRAFT = """You help the owner of a documentary YouTube channel answer viewers. For each question below, draft one short,
friendly, factual reply in the viewer's language. Never invent facts; if a question needs a whole film, say a film on it
is a good idea. Return JSON {{"replies": [{{"id": "...", "reply": "..."}}]}}.
Questions:
{questions}"""


def digest(channel, now: datetime) -> dict:
    found = youtube.comments(channel)
    questions = sorted((c for c in found if "?" in c["text"]), key=lambda c: -c["likes"])
    drafts = []
    if questions:
        got = llm.complete(DRAFT.format(questions="\n".join(f'{c["id"]}: {c["text"][:300]}' for c in questions[:DRAFTS])),
                           json_schema={}, temperature=0.3, models=MODELS)
        known = {c["id"] for c in questions}
        drafts = [{"id": r["id"], "reply": str(r.get("reply", ""))[:500], "status": "draft: needs the owner's approval"}
                  for r in (got.get("replies") if isinstance(got, dict) else None) or [] if isinstance(r, dict) and r.get("id") in known]
    out = {"at": now.isoformat(timespec="seconds"), "comments": len(found), "questions": questions[:50], "drafts": drafts}
    jsonio.write(channel.data / "agency" / "community.json", out)
    return out
