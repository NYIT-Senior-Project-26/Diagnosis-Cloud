"""
Conservative relevance rules for preliminary OTC discovery.

These rules reduce mismatched products. They do not establish
clinical suitability, safety, or FDA approval.
"""

# Require appropriate administration routes for site-specific uses.
ALLOWED_ROUTES = {
    "itchy eyes": {"OPHTHALMIC"},
    "dry eyes": {"OPHTHALMIC"},
    "earwax": {"OTIC"},
    "athlete's foot": {"TOPICAL"},
    "ringworm": {"TOPICAL"},
    "jock itch": {"TOPICAL"},
    "acne": {"TOPICAL"},
    "dandruff": {"TOPICAL"},
    "warts": {"TOPICAL"},
    "head lice": {"TOPICAL"},
    "cold sores": {"TOPICAL"},
    "minor cuts": {"TOPICAL"},
    "itching": {"TOPICAL"},
}

# Do not treat site-specific products as general skin treatments.
EXCLUDED_INDICATIONS = {
    "itching": (
        "vaginal", "feminine", "hemorrhoid",
        "rectal", "anal", "genital",
    ),
}

# Conservative exclusions for preliminary minor-cut products.
EXCLUDED_INGREDIENTS = {
    "minor cuts": (
        "isopropyl alcohol",
        "ethyl alcohol",
        "witch hazel",
    ),
}


def _text(value):
    if isinstance(value, list):
        return " ".join(str(item) for item in value).casefold()
    return str(value or "").casefold()


def is_relevant_label(label, symptom):
    info = label.get("openfda") or {}

    # Exclude products identified as homeopathic.
    # A searchable drug label does not establish FDA approval.
    homeopathic_fields = (
        "purpose",
        "indications_and_usage",
        "package_label_principal_display_panel",
        "warnings",
        "description",
        "marketing_category",
    )

    if any(
        "homeopath" in _text(label.get(field))
        for field in homeopathic_fields
    ):
        return False

    required_routes = ALLOWED_ROUTES.get(symptom)

    if required_routes:
        routes = info.get("route") or []
        if isinstance(routes, str):
            routes = [routes]

        normalized_routes = {
            str(route).strip().upper()
            for route in routes
        }

        # For guarded categories, missing route is not sufficient.
        if not normalized_routes.intersection(required_routes):
            return False

    indications = _text(label.get("indications_and_usage"))

    for excluded in EXCLUDED_INDICATIONS.get(symptom, ()):
        if excluded in indications:
            return False

    ingredients = " ".join([
        _text(label.get("active_ingredient")),
        _text(info.get("generic_name")),
        _text(info.get("brand_name")),
    ])

    for excluded in EXCLUDED_INGREDIENTS.get(symptom, ()):
        if excluded in ingredients:
            return False

    return True
