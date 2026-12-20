from otc_module.services.otc_age import passes_age_filter
from otc_module.services.otc_allergy_prefilter import passes_allergy_prefilter
from otc_module.services.otc_body_context import find_body_site
from otc_module.services.symptom_engine import recognize_symptoms
from otc_module.services.fda_product_discovery import discover_fda_products
from otc_module.services.otc_catalog_verifier import verify_otc_catalog
from otc_module.services.otc_candidate_diversity import select_diverse_candidates


def find_otc_candidates(symptoms: list[str], allergies: list[str] | None = None, age: int | None = None):
    recognition = recognize_symptoms(symptoms)

    categories = recognition["recognized_categories"]

    results = []
    all_ndcs = []

    # Keep the research lookup deliberately limited.
    for symptom in categories[:5]:
        body_site = find_body_site(symptom, recognition['results'])
        discovery = discover_fda_products(
            symptom, limit=30, body_site=body_site
        )

        results.append({
            "symptom": symptom,
            "discovery_status": discovery["status"],
            "candidates": discovery["candidates"],
        })

        for candidate in discovery["candidates"]:
            all_ndcs.append(candidate["product_ndc"])

    # Remove duplicate product NDCs.
    all_ndcs = list(dict.fromkeys(all_ndcs))

    # Track external FDA lookup failures separately from empty results.
    fda_lookup_failed = any(
        result["discovery_status"] == "fda_lookup_failed"
        for result in results
    )


    catalog = verify_otc_catalog(all_ndcs)

    verified_ndcs = {
        product["product_ndc"]
        for product in catalog["verified_products"]
    }

    # Look up the catalog records for additional review flags.
    catalog_products = {
        product["product_ndc"]: product
        for product in catalog["verified_products"]
    }

    for result in results:
        for candidate in result["candidates"]:
            product = catalog_products.get(candidate["product_ndc"])

            ingredients = (
                product.get("active_ingredients") or []
                if product else []
            )

            candidate["active_ingredient_count"] = (
                len(ingredients) if isinstance(ingredients, list) else None
            )

            candidate["combination_product"] = (
                len(ingredients) > 1
                if isinstance(ingredients, list) else None
            )

            candidate["requires_additional_review"] = (
                candidate["combination_product"] is not False
            )


    for result in results:
        for candidate in result["candidates"]:
            candidate["catalog_verified"] = (
                catalog["catalog_status"] == "lookup_completed"
                and candidate["product_ndc"] in verified_ndcs
            )

    # Exclude reported active-ingredient allergy matches and
    # products with insufficient ingredient information.
    for result in results:
        result["candidates"] = [
            candidate
            for candidate in result["candidates"]
            if passes_allergy_prefilter(
                catalog_products.get(candidate["product_ndc"]),
                allergies or [],
            )
        ]

    # Keep products whose label fits the person's age (see otc_age.py).
    for result in results:
        result["candidates"] = [
            candidate
            for candidate in result["candidates"]
            if passes_age_filter(candidate, catalog_products.get(candidate["product_ndc"]), age)
        ]

    # Prefer candidates with different active ingredients.
    # Only verified products are eligible for this selection.
    for result in results:
        result["candidates"] = select_diverse_candidates(
            result["candidates"],
            catalog_products,
            limit=30,
        )


    return {
        "input_symptoms": symptoms,
        "recognized_symptoms": categories,
        "recognition_results": recognition["results"],
        "symptom_results": results,
        "catalog_status": catalog["catalog_status"],

        "fda_lookup_failed": fda_lookup_failed,
        "discovery_status": (
            "fda_lookup_failed"
            if fda_lookup_failed
            else "completed"
        ),

        "missing_ndcs": catalog["missing_ndcs"],
        "approved_recommendations": [],
        "safety_screened": False,
        "requires_clinical_review": True,
        "message": (
            "Research candidates only. FDA label keyword "
            "matches and catalog membership do not establish "
            "clinical suitability. No allergy or drug "
            "interaction screening has been performed. "
            "Some symptoms may require urgent assessment."
        ),
    }
