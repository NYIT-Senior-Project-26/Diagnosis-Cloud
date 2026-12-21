"""Keeps OTC candidates to products whose label fits the person's age.

From each openFDA label this reads:
- the formulation: "infant" (brand says infant or baby), "child" (brand says children, kids,
  junior, pediatric or toddler, or the directions say the product "does not contain directions
  or complete warnings for adult use", the FDA wording on children's products), else "adult";
- the youngest age the directions allow, from wording such as "adults and children 5 years and
  over" or "children under 12 years: ask a doctor".

Rules (conservative; a product is hidden when the label doesn't settle it):
- Under 2: no OTC products at all; the workflow asks for a doctor's or pharmacist's advice.
- Infant products: hidden from everyone 2 and over (they're dosed in months, for under-2s).
- Children's products: only for ages 2–11, and not below the label's youngest age.
- Adult products: for under-12s only when the label gives a youngest age they meet; for 12 and
  over unless the label's youngest age is higher.
- Salicylates (aspirin, bismuth subsalicylate, ...): hidden under 18 (Reye's syndrome warning).
- Unknown age: treated as an adult, so children's and infant products are hidden.

This narrows research candidates only; it does not make any product suitable or safe.
"""

import re

NO_OTC_UNDER = 2  # years
ADULT_FROM = 12
SALICYLATE_FROM = 18

CHILD_ONLY_PHRASE = "does not contain directions or complete warnings for adult use"
INFANT_WORDS = re.compile(r"\b(?:infants?'?s?|baby|babies)\b")
CHILD_WORDS = re.compile(r"\b(?:child(?:ren)?'?s?|kids?'?|junior|jr|pediatric|toddlers?)\b")
SALICYLATES = ("aspirin", "acetylsalicylic acid", "salicylate")

AGE = r"(\d+)\s*years?(?:\s*of\s*age)?"
FLOOR = re.compile(r"under\s+" + AGE + r"\s*[:\-–—]?\s*(?:do not use|ask a doctor|consult a (?:doctor|physician))")
DOSE_FROM = re.compile(r"children\s+" + AGE + r"\s*(?:and\s+(?:over|older)|to\s+(?:under\s+)?\d+)")


def label_text(label: dict, field: str) -> str:
    value = label.get(field) or []
    return " ".join(value if isinstance(value, list) else [str(value)]).lower()


def age_info(label: dict, brand: str | None) -> dict:
    """{"age_formulation": "infant" | "child" | "adult", "label_min_age": int | None}."""
    name = (brand or "").lower()
    directions = label_text(label, "dosage_and_administration")
    if INFANT_WORDS.search(name):
        formulation = "infant"
    elif CHILD_WORDS.search(name) or CHILD_ONLY_PHRASE in directions:
        formulation = "child"
    else:
        formulation = "adult"
    return {"age_formulation": formulation, "label_min_age": youngest_age(directions)}


def youngest_age(directions: str) -> int | None:
    """Youngest age in years the directions allow; None when they don't say."""
    floors = [int(n) for n in FLOOR.findall(directions)]
    doses = [int(n) for n in DOSE_FROM.findall(directions)]
    if doses:
        return max([min(doses), *floors])
    return max(floors) if floors else None


def has_salicylate(product: dict | None) -> bool:
    for ingredient in (product or {}).get("active_ingredients") or []:
        name = str(ingredient.get("name", "") if isinstance(ingredient, dict) else "").lower()
        if any(s in name for s in SALICYLATES):
            return True
    return False


def passes_age_filter(candidate: dict, product: dict | None, age: int | None) -> bool:
    """True when the candidate's label fits `age` (None = unknown, treated as an adult)."""
    if age is not None and age < NO_OTC_UNDER:
        return False
    formulation = candidate.get("age_formulation", "adult")
    min_age = candidate.get("label_min_age")
    adult = age is None or age >= ADULT_FROM

    if formulation == "infant":
        return False
    if age is not None and age < SALICYLATE_FROM and (
        has_salicylate(product) or "aspirin" in str(candidate.get("brand_name") or "").lower()
    ):
        return False
    if formulation == "child":
        return not adult and min_age is not None and age >= min_age
    if adult:
        return min_age is None or age is None or age >= min_age
    return min_age is not None and age >= min_age
