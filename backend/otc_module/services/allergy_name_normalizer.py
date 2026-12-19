import re

# Known alternative names and common spelling mistakes.
# Unknown names are never guessed.
ALIASES = {
    "acetemophene": "acetaminophen",
    "acetemophen": "acetaminophen",
    "acetaminophene": "acetaminophen",
    "acetaminophin": "acetaminophen",
    "paracetamol": "acetaminophen",
    "tylenol": "acetaminophen",
}

def canonical_allergen(name):
    cleaned = re.sub(
        r"[^a-z0-9]+", " ",
        str(name or "").casefold()
    ).strip()
    return ALIASES.get(cleaned, cleaned)
