import re

BODY_SITES = {
    "feet": r"\b(?:feet|foot|toes?)\b",
    "hands": r"\b(?:hands?|fingers?)\b",
    "arms": r"\barms?\b",
    "legs": r"\blegs?\b",
    "scalp": r"\bscalp\b",
    "skin": r"\bskin\b",
}

UNRELATED_SITES = {
    "feet": (
        "feminine", "vaginal", "vulvar", "genital",
        "hemorrhoid", "rectal", "anal", "scalp",
        "dandruff", "nail", "ophthalmic", "otic",
    ),
    "hands": ("vaginal", "feminine", "hemorrhoid", "rectal", "dandruff"),
    "arms": ("vaginal", "feminine", "hemorrhoid", "rectal", "dandruff"),
    "legs": ("vaginal", "feminine", "hemorrhoid", "rectal", "dandruff"),
}


def find_body_site(symptom, recognition_results):
    if symptom != "itching":
        return None

    descriptions = [
        str(item.get("input", ""))
        for item in recognition_results
        if symptom in item.get("recognized_symptoms", [])
    ]

    text = " ".join(descriptions).casefold()

    found = [
        site for site, pattern in BODY_SITES.items()
        if re.search(pattern, text)
    ]

    return found[0] if len(found) == 1 else None


def matches_body_site(label, symptom, body_site):
    if symptom != "itching" or not body_site:
        return True

    info = label.get("openfda") or {}

    def as_text(value):
        if isinstance(value, list):
            return " ".join(map(str, value)).casefold()
        return str(value or "").casefold()

    product_text = " ".join([
        as_text(info.get("brand_name")),
        as_text(label.get("purpose")),
        as_text(label.get("indications_and_usage")),
    ])

    # Do not infer a fungal infection from itching alone.
    # Explicit athlete's foot/ringworm categories remain available.
    purpose = as_text(label.get("purpose"))

    if re.search(r"\bantifungal\b", purpose):
        return False

    # Exclude products clearly targeting unrelated body areas.
    if body_site == "feet" and re.search(
        r"\b(?:belly|pregnan\w*|maternity|stretch marks?)\b",
        product_text,
    ):
        return False

    for term in UNRELATED_SITES.get(body_site, ()):
        if re.search(r"\b" + re.escape(term) + r"\w*\b", product_text):
            return False

    return True
