from otc_module.services.allergy_name_normalizer import canonical_allergen


def passes_allergy_prefilter(product, allergies):
    """
    Preliminary active-ingredient check against reported allergies.
    False also means ingredient information is incomplete.
    """
    if not product:
        return False

    # Require a recognized OTC marketing category.
    # Exclude unapproved and homeopathic products.
    # Unknown categories are excluded, not assumed safe.
    category = str(
        product.get("marketing_category") or ""
    ).strip().upper()

    allowed = (
        "OTC MONOGRAPH",
        "NDA",
        "ANDA",
        "BLA",
    )

    if not category.startswith(allowed):
        return False

    ingredients = product.get("active_ingredients")

    if not isinstance(ingredients, list) or not ingredients:
        return False

    allergy_names = {
        canonical_allergen(name)
        for name in allergies
        if isinstance(name, str) and name.strip()
    }

    for ingredient in ingredients:
        if not isinstance(ingredient, dict):
            return False

        name = ingredient.get("name")
        if not isinstance(name, str) or not name.strip():
            return False

        if canonical_allergen(name) in allergy_names:
            return False

    # Conservative NSAID precaution for reported allergies.
    # Cross-reactivity is possible, but not universal.
    common_nsaids = {
        "ibuprofen",
        "naproxen",
        "naproxen sodium",
        "aspirin",
        "acetylsalicylic acid",
        "ketoprofen",
    }

    if allergy_names.intersection(common_nsaids):
        for ingredient in ingredients:
            ingredient_name = canonical_allergen(
                ingredient.get("name", "")
            )
            if ingredient_name in common_nsaids:
                return False

    return True
