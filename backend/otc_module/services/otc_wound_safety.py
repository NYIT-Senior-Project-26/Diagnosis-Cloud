import re

WOUND_PATTERN = (
    r"\b(?:cuts?|scrapes?|scraped|wounds?|lacerations?)\b"
)

DANGER_PATTERNS = [
    r"\b(?:deep|gaping|severe) (?:cuts?|wounds?|lacerations?)\b",
    r"\b(?:heavy|uncontrolled|spurting) bleeding\b",
    r"\bbleeding (?:won't|wont|will not|does not) stop\b",
    r"\bbleeding a lot\b",
]

MINOR_PATTERN = (
    r"\b(?:minor|small|shallow|superficial)"
    r"\s+(?:\w+\s+){0,2}"
    r"(?:cuts?|scrapes?|wounds?)\b"
)


def assess_wound_severity(symptoms):
    for original in symptoms:
        text = str(original).casefold()

        if not re.search(WOUND_PATTERN, text):
            continue

        if any(re.search(p, text) for p in DANGER_PATTERNS):
            return {
                "status": "concerning_wound",
                "block_otc_discovery": True,
                "requires_assessment": True,
                "message": (
                    "Possible serious wound or bleeding. "
                    "Seek urgent medical assessment. "
                    "Uncontrolled severe bleeding requires "
                    "emergency assistance."
                ),
            }

        if not re.search(MINOR_PATTERN, text):
            return {
                "status": "severity_unknown",
                "block_otc_discovery": True,
                "requires_assessment": True,
                "message": (
                    "A cut or wound was reported, but its "
                    "severity is unknown. Assess the wound "
                    "before displaying OTC first-aid products."
                ),
            }

    return {
        "status": "no_unassessed_wound_detected",
        "block_otc_discovery": False,
        "requires_assessment": False,
    }
