"""One reel's arc on one face (the owner, 16 Nov 2026: despair, regret, sadness and the rest follow the topic and the line,
in the face and in how the person sits). Four states of the host at one place, closer than the pose sheet (seen from the
knees up the face was too small to read on a phone), drawn from the character sheet, every hand checked:

    uv run python scripts/expression_sheet.py <character sheet.png> <out dir>
"""
import sys
from pathlib import Path

import pose_sheet

PLACE = "a lonely glass bus shelter at night in the rain, one streetlight above, wet street"
pose_sheet.POSES = {
    "despair": (PLACE, "sits hunched forward, elbows on his knees, his forehead resting on his clasped hands, eyes shut, exhausted"),
    "regret": (PLACE, "sits slumped, his head bowed and his eyes cast down at the wet ground, lips pressed together, heavy with regret"),
    "realisation": (PLACE, "sits and slowly lifts his head, a quiet dawning understanding in his eyes, brows gently raised, calm, not afraid"),
    "relief": (PLACE, "sits upright and leans back, eyes closed, a clear gentle smile of relief, his face turned up into the warm streetlight"),
}
pose_sheet.LEAD = ("A medium shot of one seated man from the waist up (the owner's choice, 17 Nov 2026): his head and upper "
                   "body fill the lower half of the vertical frame, his face clearly readable, cut off at the waist, no legs and "
                   "no feet. Around and above him, clearly visible: ")
pose_sheet.FRAMING = "seen from the waist up, the place around him"

if __name__ == "__main__":
    pose_sheet.main(Path(sys.argv[1]), Path(sys.argv[2]))
