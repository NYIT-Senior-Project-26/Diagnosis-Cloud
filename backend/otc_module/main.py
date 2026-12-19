from otc_module.routers.ddinter import router as ddinter_router
from otc_module.routers.complete_safety import router as complete_safety_router
from otc_module.routers.otc_symptom_safety import router as symptom_safety_router
import os
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
app = FastAPI(title="OTC Medication API")
app.include_router(ddinter_router)
app.include_router(complete_safety_router)
app.include_router(symptom_safety_router)

from app.core.config import get_settings

settings = get_settings()

supabase_url = settings.supabase_url
supabase_key = settings.supabase_service_role_key

# Don't prevent the entire application from starting if
# OTC Supabase credentials haven't been configured.
supabase = (
    create_client(supabase_url, supabase_key)
    if supabase_url and supabase_key
    else None
)

@app.get("/")
def home():
    return {"message": "OTC Medication API is running"}
@app.get("/medications")
def get_medications():
    try:
        response = (
            supabase.table("medications")
            .select("medication_id, medication_name, active_ingredient")
            .limit(50)
            .execute()
        )
        return {"medications": response.data}
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve medications"
        )
    

@app.get("/otc/search")
def search_otc(name: str):
    try:
        response = (
            supabase.table("otc_products")
            .select(
                "product_ndc, brand_name, generic_name, "
                "active_ingredients, dosage_form, route"
            )
            .or_(
                f"brand_name.ilike.%{name}%,"
                f"generic_name.ilike.%{name}%"
            )
            .limit(20)
            .execute()
        )

        return {
            "search": name,
            "count": len(response.data),
            "medications": response.data
        }

    except Exception as e:
        print("Search error:", type(e).__name__, str(e))
        raise HTTPException(
            status_code=503,
            detail="Unable to search OTC medications"
        )


@app.get("/otc/details/{product_ndc}")
def get_otc_details(product_ndc: str):
    try:
        response = (
            supabase.table("otc_products")
            .select("*")
            .eq("product_ndc", product_ndc)
            .limit(1)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="OTC medication not found"
            )

        return {
            "medication": response.data[0]
        }

    except HTTPException:
        raise

    except Exception as e:
        print("Details error:", type(e).__name__, str(e))
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve medication details"
        )



import requests
from fastapi import Query

@app.get("/otc/label/{product_ndc}")
def get_otc_label(product_ndc: str):
    try:
        response = requests.get(
            "https://api.fda.gov/drug/label.json",
            params={
                "search": f'openfda.product_ndc:"{product_ndc}"',
                "limit": 1
            },
            timeout=15
        )

        if response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail="FDA label not found for this NDC"
            )

        response.raise_for_status()
        label = response.json()["results"][0]

        return {
            "product_ndc": product_ndc,
            "source": "openFDA Drug Label API",
            "effective_time": label.get("effective_time"),
            "purpose": label.get("purpose", []),
            "indications_and_usage": label.get(
                "indications_and_usage", []
            ),
            "warnings": label.get("warnings", []),
            "do_not_use": label.get("do_not_use", []),
            "ask_doctor": label.get("ask_doctor", []),
            "ask_doctor_or_pharmacist": label.get(
                "ask_doctor_or_pharmacist", []
            ),
            "stop_use": label.get("stop_use", []),
            "directions": label.get("directions", []),
            "active_ingredient": label.get(
                "active_ingredient", []
            )
        }

    except HTTPException:
        raise

    except (requests.RequestException, ValueError, KeyError):
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve FDA label"
        )

#3

@app.get("/otc/complete/{product_ndc}")
def get_complete_otc(product_ndc: str):
    try:
        # Step 1: Retrieve medication from Supabase
        response = (
            supabase.table("otc_products")
            .select("*")
            .eq("product_ndc", product_ndc)
            .limit(1)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="OTC medication not found"
            )

        medication = response.data[0]

        # Step 2: Retrieve FDA label using existing endpoint logic
        label = None
        label_status = "unavailable"

        try:
            label = get_otc_label(product_ndc)
            label_status = "available"
        except HTTPException as e:
            if e.status_code not in (404, 503):
                raise

        # Step 3: Return combined information
        return {
            "product_ndc": product_ndc,
            "medication": medication,
            "fda_label_status": label_status,
            "fda_label": label,
            "safety_note": (
                "FDA listing and labeling do not guarantee "
                "suitability for an individual. Missing label "
                "information does not mean the product is safe."
            )
        }

    except HTTPException:
        raise

    except Exception as e:
        print("Complete OTC error:", type(e).__name__, str(e))
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve complete OTC information"
        )

@app.get("/otc/condition/{condition_name}")
def get_otc_by_condition(condition_name: str):
    try:
        # Find approved medication mappings
        response = (
            supabase.table("otc_condition_mapping")
            .select("product_ndc, supporting_source_url")
            .ilike("condition_name", condition_name)
            .eq("review_status", "approved")
            .limit(50)
            .execute()
        )

        medications = []

        for mapping in response.data:
            product_response = (
                supabase.table("otc_products")
                .select(
                    "product_ndc, brand_name, generic_name, "
                    "active_ingredients, dosage_form"
                )
                .eq("product_ndc", mapping["product_ndc"])
                .limit(1)
                .execute()
            )

            if product_response.data:
                product = product_response.data[0]
                product["supporting_source_url"] = (
                    mapping["supporting_source_url"]
                )
                medications.append(product)

        return {
            "condition": condition_name,
            "count": len(medications),
            "medications": medications,
            "safety_status": "not_screened",
            "note": (
                "These are reviewed condition mappings, not "
                "individualized treatment recommendations. "
                "Allergy and medication interaction checks "
                "have not been completed."
            )
        }

    except Exception as e:
        print("Condition lookup error:", type(e).__name__)
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve condition mappings"
        )

from pydantic import BaseModel, Field
from fastapi import Body

class SafetyCheckRequest(BaseModel):
    product_ndcs: list[str] = Field(min_length=1, max_length=10)
    allergies: list[str] = Field(default_factory=list, max_length=30)


@app.post("/otc/safety-check")
def safety_check(data: SafetyCheckRequest = Body(...)):
    try:
        response = (
            supabase.table("otc_products")
            .select("product_ndc, brand_name, active_ingredients")
            .in_("product_ndc", data.product_ndcs)
            .execute()
        )

        products = response.data
        warnings = []
        ingredient_products = {}

        found_ndcs = {p["product_ndc"] for p in products}
        missing = [
            ndc for ndc in data.product_ndcs
            if ndc not in found_ndcs
        ]

        for product in products:
            ingredients = product.get("active_ingredients") or []

            if not ingredients:
                warnings.append({
                    "type": "missing_ingredient_data",
                    "product_ndc": product["product_ndc"]
                })

            for ingredient in ingredients:
                name = ingredient.get("name", "").strip()
                if not name:
                    continue

                normalized = " ".join(name.lower().split())

                from otc_module.services.allergy_name_normalizer import canonical_allergen

                # Preliminary exact-name allergy match
                for allergy in data.allergies:
                    if canonical_allergen(normalized) == canonical_allergen(allergy):
                        warnings.append({
                            "type": "reported_allergy_match",
                            "ingredient": name,
                            "product_ndc": product["product_ndc"]
                        })

                ingredient_products.setdefault(
                    normalized, set()
                ).add(product["product_ndc"])

        for ingredient, ndcs in ingredient_products.items():
            if len(ndcs) > 1:
                warnings.append({
                    "type": "duplicate_active_ingredient",
                    "ingredient": ingredient,
                    "product_ndcs": sorted(ndcs)
                })

        return {
            "products_checked": len(products),
            "missing_products": missing,
            "warnings": warnings,
            "safety_status": "preliminary_screening_only",
            "message": (
                "This check only compares exact active ingredient "
                "names and identifies duplicate ingredients. "
                "It does not evaluate inactive ingredients, "
                "allergy synonyms, cross-reactivity, dosages, "
                "or drug interactions. No warning does not "
                "mean a medication is safe."
            )
        }

    except Exception as e:
        print("Safety check error:", type(e).__name__)
        raise HTTPException(
            status_code=503,
            detail="Unable to complete medication screening"
        )

from pydantic import BaseModel, Field

class InteractionCheckRequest(BaseModel):
    product_ndcs: list[str] = Field(
        min_length=1, max_length=10
    )
    current_medications: list[str] = Field(
        default_factory=list, max_length=30
    )


@app.post("/otc/interaction-check")
def check_interactions(data: InteractionCheckRequest):

    warnings = []

    # Demonstration rule based on the FDA label
    # previously retrieved for product 73097-012.
    # This is NOT a comprehensive interaction database.
    reviewed_rules = {
        "73097-012": {
            "warfarin": {
                "message": (
                    "The FDA product label advises asking a "
                    "doctor or pharmacist before use if taking "
                    "the blood-thinning drug warfarin."
                ),
                "source": (
                    "https://api.fda.gov/drug/label.json"
                    "?search=openfda.product_ndc:%2273097-012%22"
                    "&limit=1"
                )
            }
        }
    }

    normalized_medications = {
        " ".join(name.casefold().split())
        for name in data.current_medications
    }

    for ndc in data.product_ndcs:
        product_rules = reviewed_rules.get(ndc, {})

        for medication, rule in product_rules.items():
            if medication in normalized_medications:
                warnings.append({
                    "type": "documented_label_warning",
                    "product_ndc": ndc,
                    "current_medication": medication,
                    "message": rule["message"],
                    "source": rule["source"]
                })

    return {
        "warnings": warnings,
        "screening_status": "limited_label_rule_screening",
        "interaction_clearance": False,
        "message": (
            "Only explicitly configured FDA label warning "
            "rules were checked. Other interactions, "
            "contraindications, and ingredient synonyms "
            "have not been evaluated. An empty warning "
            "list does not establish safety."
        )
    }



# STEP 15: Unified OTC Safety Screening

from fastapi import HTTPException
from pydantic import BaseModel, Field


class UnifiedSafetyRequest(BaseModel):
    product_ndcs: list[str] = Field(
        min_length=1, max_length=10
    )
    allergies: list[str] = Field(
        default_factory=list, max_length=30
    )
    current_medications: list[str] = Field(
        default_factory=list, max_length=30
    )


@app.post("/otc/unified-safety-check")
def unified_safety_check(data: UnifiedSafetyRequest):
    try:
        # Run existing ingredient and allergy checks
        ingredient_result = safety_check(
            SafetyCheckRequest(
                product_ndcs=data.product_ndcs,
                allergies=data.allergies
            )
        )

        # Run existing documented label-warning rules
        interaction_result = check_interactions(
            InteractionCheckRequest(
                product_ndcs=data.product_ndcs,
                current_medications=data.current_medications
            )
        )

        return {
            "products_checked": ingredient_result[
                "products_checked"
            ],
            "missing_products": ingredient_result[
                "missing_products"
            ],
            "allergy_and_ingredient_warnings":
                ingredient_result["warnings"],
            "documented_interaction_warnings":
                interaction_result["warnings"],
            "screening_status": (
    "incomplete_missing_products"
    if ingredient_result["missing_products"]
    else "partial_screening_completed"
),
            "interaction_clearance": False,
            "requires_professional_review": True,
            "message": (
                "Preliminary screening only. Allergy checks "
                "use exact ingredient names, and interaction "
                "checks cover only configured label rules. "
                "This does not establish that any medication "
                "is safe or appropriate for a patient."
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unified safety screening could not be completed"
        )



# STEP 19: Symptom-to-OTC Matching

from pydantic import BaseModel, Field
from fastapi import HTTPException


class SymptomMatchRequest(BaseModel):
    symptoms: list[str] = Field(
        min_length=1,
        max_length=10
    )


@app.post("/otc/symptom-match")
def symptom_match(data: SymptomMatchRequest):
    try:
        symptoms = list(dict.fromkeys(
            symptom.strip().lower()
            for symptom in data.symptoms
            if symptom.strip()
        ))

        if not symptoms:
            raise HTTPException(
                status_code=422,
                detail="Enter at least one valid symptom"
            )

        # Retrieve matching ingredient candidates
        response = (
            supabase.table("symptom_otc_mapping")
            .select(
                "symptom_name, active_ingredient, "
                "review_status, supporting_source_url"
            )
            .in_("symptom_name", symptoms)
            .execute()
        )

        mappings = response.data or []

        approved = [
            m for m in mappings
            if m["review_status"] == "approved"
        ]

        pending = [
            m for m in mappings
            if m["review_status"] == "pending"
        ]

        matched_symptoms = {
            m["symptom_name"] for m in mappings
        }

        return {
            "input_symptoms": symptoms,
            "matched_symptoms": sorted(matched_symptoms),
            "unmatched_symptoms": [
                s for s in symptoms
                if s not in matched_symptoms
            ],
            "approved_ingredients": approved,
            "pending_review_candidates": pending,
            "recommendation_status": (
                "candidates_require_safety_screening"
                if approved
                else "no_approved_options"
            ),
            "message": (
                "Pending mappings are for development "
                "and review only. Approved mappings "
                "still require product-label verification "
                "and individual safety screening."
            )
        }

    except HTTPException:
        raise

    except Exception as e:
        print("Symptom matching error:", type(e).__name__)
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve symptom mappings"
        )


# STEP 20: Symptoms to FDA product candidates

@app.post("/otc/symptom-products")
def symptom_products(data: SymptomMatchRequest):
    try:
        matching = symptom_match(data)

        pending_candidates = []

        for mapping in matching["pending_review_candidates"]:
            ingredient = mapping["active_ingredient"]

            products_response = supabase.rpc(
                "find_otc_by_ingredient",
                {
                    "ingredient_name": ingredient,
                    "result_limit": 5
                }
            ).execute()

            pending_candidates.append({
                "symptom": mapping["symptom_name"],
                "active_ingredient": ingredient,
                "review_status": "pending",
                "products": products_response.data or []
            })

        return {
            "input_symptoms": matching["input_symptoms"],
            "pending_review_candidates": pending_candidates,
            "recommendations": [],
            "recommendation_status": "not_approved",
            "safety_screening": "not_performed",
            "message": (
                "These are development candidates only. "
                "Product-specific FDA indications, "
                "contraindications, and clinical review "
                "are required before recommending them."
            )
        }

    except HTTPException:
        raise

    except Exception as e:
        print("Symptom products error:", type(e).__name__)
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve OTC product candidates"
        )
    

# STEP 21: FDA Label Indication Screening

import re
import requests
from fastapi import HTTPException
from pydantic import BaseModel, Field


class LabelCheckRequest(BaseModel):
    product_ndc: str
    symptom: str = Field(min_length=1, max_length=100)


@app.post("/otc/verify-label")
def verify_label(data: LabelCheckRequest):
    try:
        # Check that the product exists in Supabase
        result = (
            supabase.table("otc_products")
            .select("product_ndc, brand_name, generic_name")
            .eq("product_ndc", data.product_ndc)
            .limit(1)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Medication not found in database"
            )

        product = result.data[0]

        # Retrieve FDA label information
        try:
            label = get_otc_label(data.product_ndc)
        except HTTPException as error:
            if error.status_code in (404, 503):
                return {
                    "product": product,
                    "symptom": data.symptom,
                    "verification_status": "label_unavailable",
                    "requires_review": True,
                    "indications": [],
                    "warnings": [],
                    "message": "FDA label could not be verified."
                }
            raise

        indications = label.get("indications_and_usage") or []
        indications_text = " ".join(indications)

        symptom = " ".join(data.symptom.casefold().split())

        # Text match is only a screening aid,
        # NOT clinical indication verification.
        pattern = r"(?<!\w)" + re.escape(symptom) + r"(?!\w)"

        keyword_found = bool(
            re.search(
                pattern,
                indications_text.casefold()
            )
        )

        status = (
            "keyword_found_needs_review"
            if keyword_found
            else "indication_not_verified"
        )

        return {
            "product": product,
            "symptom": symptom,
            "verification_status": status,
            "requires_review": True,
            "indications": indications,
            "warnings": label.get("warnings", []),
            "label_effective_time": label.get("effective_time"),
            "message": (
                "Keyword matching is preliminary. "
                "A clinical reviewer must verify the exact "
                "labeled indication, formulation, "
                "restrictions, and suitability. "
                "No automatic treatment approval."
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to complete label verification"
        )
    

# STEP 22: Automatic Symptom-to-OTC Label Screening

@app.post("/otc/symptom-label-check")
def symptom_label_check(data: SymptomMatchRequest):
    try:
        # Reuse our symptom-to-product endpoint
        matching = symptom_products(data)

        results = []
        checked = 0
        max_products = 8

        for candidate in matching["pending_review_candidates"]:
            symptom = candidate["symptom"]
            ingredient = candidate["active_ingredient"]

            for product in candidate["products"]:

                if checked >= max_products:
                    break

                ndc = product["product_ndc"]
                checked += 1

                try:
                    label_result = verify_label(
                        LabelCheckRequest(
                            product_ndc=ndc,
                            symptom=symptom
                        )
                    )

                    results.append({
                        "symptom": symptom,
                        "active_ingredient": ingredient,
                        "product_ndc": ndc,
                        "brand_name": product.get("brand_name"),
                        "verification_status": label_result[
                            "verification_status"
                        ],
                        "indications": label_result.get(
                            "indications", []
                        ),
                        "review_status": "pending",
                        "requires_review": True
                    })

                except HTTPException:
                    results.append({
                        "symptom": symptom,
                        "product_ndc": ndc,
                        "verification_status": "verification_error",
                        "review_status": "pending",
                        "requires_review": True
                    })

            if checked >= max_products:
                break

        return {
            "input_symptoms": matching["input_symptoms"],
            "products_examined": checked,
            "candidate_results": results,
            "recommendations": [],
            "recommendation_status": "not_approved",
            "safety_screening": "not_performed",
            "coverage_status": "limited_sample",
            "message": (
                "Development-only candidate screening. "
                "Keyword matches are not clinical verification. "
                "Only a limited number of products were checked. "
                "No products are approved for patient use."
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Symptom label screening failed"
        )


# STEP 23: Symptom Normalization

@app.post("/otc/normalize-symptoms")
def normalize_symptoms(data: SymptomMatchRequest):
    try:
        input_symptoms = list(dict.fromkeys(
            " ".join(s.strip().lower().split())
            for s in data.symptoms
            if s.strip()
        ))

        if not input_symptoms:
            raise HTTPException(
                status_code=422,
                detail="At least one symptom is required"
            )

        response = (
            supabase.table("symptom_aliases")
            .select("alias, canonical_symptom")
            .in_("alias", input_symptoms)
            .execute()
        )

        aliases = {
            row["alias"]: row["canonical_symptom"]
            for row in response.data
        }

        normalized = list(dict.fromkeys(
            aliases.get(s, s)
            for s in input_symptoms
        ))

        unrecognized = [
            s for s in input_symptoms
            if s not in aliases
        ]

        return {
            "original_symptoms": input_symptoms,
            "normalized_symptoms": normalized,
            "unrecognized_expressions": unrecognized,
            "normalization_status": "completed",
            "message": (
                "Terminology normalization only. "
                "No condition has been diagnosed."
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Symptom normalization unavailable"
        )

# STEP 24: Normalized Symptom-to-OTC Workflow

@app.post("/otc/normalized-symptom-match")
def normalized_symptom_match(data: SymptomMatchRequest):
    try:
        # Step 1: Normalize the patient's symptom words
        normalization = normalize_symptoms(data)

        normalized = normalization["normalized_symptoms"]

        # Step 2: Match normalized symptoms to OTC products
        matching = symptom_label_check(
            SymptomMatchRequest(symptoms=normalized)
        )

        return {
            "original_symptoms": normalization[
                "original_symptoms"
            ],
            "normalized_symptoms": normalized,
            "unrecognized_expressions": normalization[
                "unrecognized_expressions"
            ],
            "candidate_results": matching[
                "candidate_results"
            ],
            "products_examined": matching[
                "products_examined"
            ],
            "recommendations": [],
            "recommendation_status": "not_approved",
            "safety_screening": "not_performed",
            "requires_review": True,
            "message": (
                "Development-only symptom-to-OTC matching. "
                "These products are unreviewed candidates, "
                "not personalized recommendations. "
                "Clinical verification and medication safety "
                "checks are required."
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Normalized symptom matching failed"
        )


