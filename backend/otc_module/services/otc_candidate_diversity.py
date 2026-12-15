
def select_diverse_candidates(candidates, catalog_products, limit=10):
    """
    Prefer verified OTC candidates with different active ingredients.
    Does not establish medication safety.
    """

    diverse = []
    remaining = []
    seen_ingredients = set()
    seen_ndcs = set()

    for candidate in candidates:
        ndc = candidate.get("product_ndc")
        product = catalog_products.get(ndc)

        if not ndc or not product or ndc in seen_ndcs:
            continue

        ingredients = product.get("active_ingredients") or []

        if not isinstance(ingredients, list) or not ingredients:
            continue

        names = frozenset(
            str(ingredient.get("name", "")).strip().lower()
            for ingredient in ingredients
            if isinstance(ingredient, dict)
            and ingredient.get("name")
        )

        if not names:
            continue

        seen_ndcs.add(ndc)

        if names.isdisjoint(seen_ingredients):
            diverse.append(candidate)
            seen_ingredients.update(names)
        else:
            remaining.append(candidate)

    return (diverse + remaining)[:limit]
