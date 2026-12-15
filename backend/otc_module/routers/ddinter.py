from otc_module.services.drug_normalizer import normalize_drug
import os

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from supabase import create_client

load_dotenv()


from app.core.config import get_settings

settings = get_settings()

supabase = (
    create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
    )
    if settings.supabase_url and settings.supabase_service_role_key
    else None
)

router = APIRouter(
    prefix="/otc",
    tags=["DDInter Drug Interactions"]
)


class DDInterCheckRequest(BaseModel):
    product_ndcs: list[str] = Field(
        min_length=1, max_length=10
    )
    current_medications: list[str] = Field(
        min_length=1, max_length=30
    )


def normalize_name(name):
    return " ".join(name.strip().casefold().split())


def lookup_pair(ingredient, medication):
    # Match either direction of a drug pair.
    # Reject SQL LIKE wildcards in user input.
    if any(c in ingredient + medication for c in ("%", "_", "*")):
        return []

    results = []

    for drug_a, drug_b in (
        (ingredient, medication),
        (medication, ingredient)
    ):
        response = (
            supabase.table("ddinter_interactions")
            .select(
                "drug_a,drug_b,severity_level,source"
            )
            .ilike("drug_a", drug_a)
            .ilike("drug_b", drug_b)
            .limit(10)
            .execute()
        )

        results.extend(response.data or [])

    return results


@router.post("/ddinter-check")
def ddinter_check(data: DDInterCheckRequest):
    try:
        response = (
            supabase.table("otc_products")
            .select(
                "product_ndc,brand_name,active_ingredients"
            )
            .in_("product_ndc", data.product_ndcs)
            .execute()
        )

        products = response.data or []

        found = {
            p["product_ndc"] for p in products
        }

        missing = [
            ndc for ndc in data.product_ndcs
            if ndc not in found
        ]

        matches = []
        unknown_pairs = []
        incomplete_products = []

        # Resolve prescription names using RxNorm
        medications = []
        normalization_results = []

        for medication in data.current_medications:
            medication = medication.strip()

            if not medication:
                continue

            result = normalize_drug(medication)
            normalization_results.append(result)

            if result["status"] != "identified":
                continue

            # Use normalized ingredient concepts,
            # not brand names or precise salt variants.
            ingredient_names = [
                normalize_name(item["name"])
                for item in result["ingredients"]
                if item["type"] == "IN"
            ]

            medications.extend(ingredient_names)

        medications = list(dict.fromkeys(medications))
        
        unresolved_medications = [
            result["input_name"]
            for result in normalization_results
            if result["status"] != "identified"
            or not any(
                item.get("type") == "IN"
                for item in result.get("ingredients", [])
            )
        ]
        # Identify medications that could not be resolved
        unresolved_medications = [
            result["input_name"]
            for result in normalization_results
            if result["status"] != "identified"
            or not any(
                item.get("type") == "IN"
                for item in result.get("ingredients", [])
            )
        ]
        for product in products:
            ndc = product["product_ndc"]
            ingredients = product.get(
                "active_ingredients"
            ) or []

            if not ingredients:
                incomplete_products.append(ndc)
                continue

            for item in ingredients:
                ingredient = normalize_name(
                    item.get("name", "")
                )

                if not ingredient:
                    incomplete_products.append(ndc)
                    continue

                for medication in medications:
                    records = lookup_pair(
                        ingredient, medication
                    )

                    if records:
                        matches.append({
                            "product_ndc": ndc,
                            "otc_ingredient": ingredient,
                            "prescription_medication": medication,
                            "interaction_records": records,
                            "interpretation": "requires_evidence_review"
                        })
                    else:
                        unknown_pairs.append({
                            "product_ndc": ndc,
                            "otc_ingredient": ingredient,
                            "prescription_medication": medication,
                            "status": "not_found_in_imported_subset"
                        })

        return {
            "products_checked": len(products),

            "medication_normalization": normalization_results,
            "unresolved_medications": unresolved_medications,
            "missing_products": missing,
            "incomplete_products": sorted(
                set(incomplete_products)
            ),
            "database_matches": matches,
            "unmatched_pairs": unknown_pairs,
            "screening_status": "partial_database_lookup",
            "interaction_clearance": False,
            "message": (
                "Research database lookup only. "
                "Imported DDInter datasets have incomplete clinical coverage. "
                "Exact name matches are not sufficient for "
                "clinical interaction screening. "
                "Unknown severity does not mean safe. "
                "Unmatched pairs do not establish safety."
            )
        }

    except HTTPException:
        raise

    except Exception as e:
        print("DDInter lookup failed:", type(e).__name__)
        raise HTTPException(
            status_code=503,
            detail="DDInter database lookup failed"
        )

