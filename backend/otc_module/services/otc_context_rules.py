import re

# Additional everyday phrases for existing OTC categories.
EXTRA_PATTERNS = {
    "itchy eyes": [
        r"\beyes?\s+(?:(?:is|are|feel|feels)\s+)?(?:very\s+)?(?:itchy|itching)\b",
        r"\bitching\s+(?:in|around)\s+(?:my\s+|the\s+)?eyes?\b",
    ],
    "minor cuts": [
        r"\b(?:have|has|got)\s+(?:a\s+)?cut\b",
        r"\bcut\s+(?:my|the)\s+(?:finger|hand|knee|arm|leg|foot|toe)\b",
        r"\bscrap(?:e|ed)\s+(?:my|the)\s+(?:finger|hand|knee|arm|leg|foot|toe)\b",
    ],
}


def refine_matches(text, matches):
    # Prefer eye-specific itching over general itching.
    # Retain both if a separate skin location is also itching.
    if "itchy eyes" in matches and "itching" in matches:
        other_itch = re.search(
            r"\b(?:skin|feet|foot|hands?|arms?|legs?|body|scalp)\b"
            r"(?:\s+\w+){0,3}\s+itch(?:es|ing|y)?\b",
            text,
        )

        if not other_itch:
            matches = [m for m in matches if m != "itching"]

    return matches
