from otc_module.services.otc_body_context import matches_body_site

import requests

from otc_module.services.otc_label_matcher import (
    LABEL_TERMS,
    match_label_to_symptoms,
)

from otc_module.services.otc_relevance import is_relevant_label
from otc_module.services.otc_age import age_info

FDA_URL = "https://api.fda.gov/drug/label.json"


def discover_fda_products(symptom, limit=5, body_site=None):
    """
    Discover FDA-labeled product candidates.
    This does not establish medication suitability.
    """

    terms = LABEL_TERMS.get(symptom, [])

    if not terms:
        return {
            "symptom": symptom,
            "status": "unsupported_symptom",
            "candidates": [],
            "approved_recommendations": [],
        }

    labels = []
    successful_lookups = 0
    last_error = None

    # Search multiple FDA indication terms instead of just one.
    for search_term in terms[:3]:
        try:
            response = requests.get(
                FDA_URL,
                params={
                    "search": f'indications_and_usage:"{search_term}"',
                    "limit": 100,
                },
                timeout=20,
            )

            # FDA returns 404 when no records match a search.
            if response.status_code == 404:
                successful_lookups += 1
                continue

            response.raise_for_status()
            labels.extend(response.json().get("results", []))
            successful_lookups += 1

        except (requests.RequestException, ValueError) as exc:
            last_error = type(exc).__name__

    if successful_lookups == 0:
        return {
            "symptom": symptom,
            "status": "fda_lookup_failed",
            "candidates": [],
            "approved_recommendations": [],
            "error": last_error or "UnknownError",
        }

    candidates = []
    seen_ndcs = set()

    for label in labels:

        # Only consider labels explicitly identified as OTC.
        # Unknown product types are excluded.
        product_types = (
            label.get("openfda", {}).get("product_type") or []
        )

        if isinstance(product_types, str):
            product_types = [product_types]

        if not any(
            "OTC" in value.upper()
            for value in product_types
        ):
            continue

        if not is_relevant_label(label, symptom):
            continue

        if not matches_body_site(label, symptom, body_site):
            continue

        info = label.get("openfda") or {}
        ndcs = info.get("product_ndc") or []

        if not ndcs:
            continue

        brands = info.get("brand_name") or []
        # Formulation and youngest labeled age, for otc_age.passes_age_filter
        ages = age_info(label, brands[0] if brands else None)

        for ndc in ndcs:
            if ndc in seen_ndcs:
                continue

            match = match_label_to_symptoms(
                {
                    "product_ndc": ndc,
                    "indications_and_usage": label.get(
                        "indications_and_usage", []
                    ),
                },
                [symptom],
            )

            if match["status"] != "label_candidate_found":
                continue

            seen_ndcs.add(ndc)

            candidates.append({
                "product_ndc": ndc,
                "brand_name": (
                    brands[0] if brands else None
                ),
                "matched_symptoms": match[
                    "matched_symptoms"
                ],
                "label_evidence": match[
                    "label_evidence"
                ],
                **ages,
                "catalog_verified": False,
                "safety_screened": False,
                "approved_recommendation": False,
            })

            if len(candidates) >= limit:
                break

        if len(candidates) >= limit:
            break

    return {
        "symptom": symptom,
        "status": (
            "candidates_found"
            if candidates else "no_verified_label_candidates"
        ),
        "candidates": candidates,
        "approved_recommendations": [],
        "message": (
            "Preliminary FDA label keyword matches only. "
            "Catalog membership, full labeling, clinical "
            "suitability, and medication safety remain "
            "unverified."
        ),
    }
