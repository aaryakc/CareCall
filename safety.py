"""Emergency phrase screening for CareCall's prototype conversation flow.

This is a conservative phrase detector, not a clinically validated triage system.
Clinical rules and wording must be reviewed before real-world use.
"""

import re

# Phrase list includes the draft reference's fever and wound emergency signs,
# alongside the existing prototype's broader emergency phrases.
EMERGENCY_KEYWORDS = [
    # Breathing / circulation
    "difficulty breathing", "trouble breathing", "can't breathe",
    "cannot breathe", "hard to breathe", "shortness of breath",
    "gasping for air", "choking", "turning blue", "blue lips",
    "very fast breathing", "grunting", "chest sucking in",
    "tummy sucking in", "cold clammy skin", "cold and clammy",
    "fainting", "fainted", "passed out",
    # Fever / infection / neurological warning signs
    "confusion", "confused", "slurred speech", "not making sense",
    "rash that does not fade", "rash doesn't fade", "non blanching rash",
    "stiff neck", "seizure", "convulsion", "fitting",
    "hard to wake", "difficult to wake", "not responding", "unresponsive",
    "floppy", "blue grey skin", "blue skin", "grey skin", "blotchy skin",
    "severe worsening headache", "worst headache of my life",
    "sudden severe headache", "sudden confusion", "face drooping",
    "facial drooping", "weakness on one side", "numbness on one side",
    "sudden weakness", "sudden numbness", "sudden vision loss",
    "sudden loss of vision",
    # Dengue warning signs from the reference
    "severe abdominal pain", "severe stomach pain",
    "repeated vomiting", "vomiting repeatedly", "bleeding from gums",
    "bleeding from nose", "drowsy", "restless", "cold clammy skin",
    "no urine for 4 hours", "no urine for 5 hours", "no urine for 6 hours",
    # Wound emergencies from the reference
    "bleeding won't stop", "bleeding will not stop", "won't stop bleeding",
    "will not stop bleeding", "blood spurting", "blood squirting",
    "spurting blood", "object stuck in the wound", "something stuck in the wound",
    "embedded object", "numbness near the wound", "can't move my finger",
    "cannot move my finger", "can't move my hand", "cannot move my hand",
    "deep wound", "deep cut", "exposed bone",
    # Existing broad emergency phrases retained
    "chest pain", "chest pressure", "tightness in chest", "crushing chest pain",
    "heart attack", "unconscious", "not waking up", "repeated seizures",
    "severe allergic reaction", "anaphylaxis", "throat swelling",
    "tongue swelling", "swelling of the throat", "vomiting blood",
    "blood in vomit", "black tarry stool", "severe dehydration",
    "purple rash", "poisoning", "swallowed poison", "overdose",
    "took too much medicine", "chemical ingestion", "drank a chemical",
    "heavy bleeding during pregnancy", "severe abdominal pain during pregnancy",
    "pregnant and having seizures",
]

# A denial only negates a phrase when it occurs immediately before that phrase
# in the same clause. A contrast such as "no chest pain, but trouble breathing"
# starts a new assertion and therefore still triggers.
NEGATION_RE = re.compile(
    r"\b(?:no|not|don't|do not|doesn't|does not|haven't|have not|"
    r"hasn't|has not|without|denies|denied)\b(?:\W+\w+){0,3}\W*$",
    re.IGNORECASE,
)


def _normalise_message(message: str) -> str:
    return message.lower().replace("’", "'").strip()


def _is_negated(message: str, start: int) -> bool:
    # Only inspect the current clause and text after the latest contrast word.
    prefix = message[:start]
    clause_start = max(prefix.rfind("."), prefix.rfind("!"), prefix.rfind("?"), prefix.rfind(" but "))
    prefix = prefix[clause_start + 1:]
    return bool(NEGATION_RE.search(prefix))


def check_emergency(user_message: str) -> dict:
    """Return an emergency flag when a listed warning phrase is affirmed."""
    message = _normalise_message(user_message)

    for keyword in sorted(set(EMERGENCY_KEYWORDS), key=len, reverse=True):
        pattern = re.compile(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", re.IGNORECASE)
        for match in pattern.finditer(message):
            if not _is_negated(message, match.start()):
                return {
                    "emergency": True,
                    "matched_phrase": keyword,
                    "message": (
                        "This could be serious and may require urgent medical attention. "
                        "Please call 102 for an ambulance "
                        "or go to the nearest hospital emergency department now. "
                        "Do not wait to finish these questions."
                    ),
                }

    return {"emergency": False, "matched_phrase": None, "message": None}
