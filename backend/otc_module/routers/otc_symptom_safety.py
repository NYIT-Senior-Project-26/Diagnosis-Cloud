from otc_module.services.otc_wound_safety import assess_wound_severity
from otc_module.services.symptom_red_flags import check_emergency_symptoms
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from otc_module.services.otc_symptom_workflow import find_otc_candidates
from otc_module.routers.complete_safety import (
    CompleteSafetyRequest,
    complete_safety_check,
)

router = APIRouter(
    prefix="/otc",
    tags=["Symptom and Safety Workflow"]
)


class SymptomSafetyRequest(BaseModel):
    symptoms: list[str] = Field(min_length=1, max_length=5)
    allergies: list[str] = Field(default_factory=list, max_length=30)
    current_medications: list[str] = Field(
        default_factory=list, max_length=30
    )


@router.post("/symptom-safety-workflow")
def symptom_safety_workflow(data: SymptomSafetyRequest):

    try:

        emergency = check_emergency_symptoms(data.symptoms)

        if emergency["block_otc_discovery"]:
            return {
                "emergency_warning": emergency,
                "symptom_recognition": {
                    "recognized": [],
                    "details": [],
                },
                "symptoms_requiring_assessment": emergency["detected_categories"],
                "discovery_results": [],
                "catalog_status": "skipped_emergency",
                "products_submitted_for_screening": [],
                "products_not_screened_due_to_limit": [],
                "safety_results": None,
                "shared_ingredients_across_alternatives": [],
                "products_are_alternatives": False,
                "approved_recommendations": [],
                "clinical_clearance": False,
                "requires_professional_review": True,
                "message": emergency["message"],
            }
        wound = assess_wound_severity(data.symptoms)

        if wound["block_otc_discovery"]:
            return {
                "emergency_warning": emergency,
                "wound_assessment": wound,
                "symptom_recognition": {
                    "recognized": [],
                    "details": [],
                },
                "symptoms_requiring_assessment": data.symptoms,
                "discovery_results": [],
                "catalog_status": "skipped_wound_assessment",
                "products_submitted_for_screening": [],
                "products_not_screened_due_to_limit": [],
                "safety_results": None,
                "shared_ingredients_across_alternatives": [],
                "products_are_alternatives": False,
                "approved_recommendations": [],
                "clinical_clearance": False,
                "requires_professional_review": True,
                "message": wound["message"],
            }

        workflow = find_otc_candidates(data.symptoms, allergies=data.allergies)

        # Don't treat unsupported symptoms as treatment requests.
        assessment_needed = [
            s for s in workflow["recognized_symptoms"]
            if s == "leg pain"
        ]

        eligible = []
        for item in workflow["symptom_results"]:
            if item["symptom"] in assessment_needed:
                continue

            for candidate in item["candidates"]:
                if candidate.get("catalog_verified"):
                    eligible.append(candidate)

        # Keep unique product identifiers.
        ndcs = list(dict.fromkeys(
            p["product_ndc"] for p in eligible
        ))

        # CompleteSafetyRequest supports a maximum of 10 NDCs.
        selected_ndcs = ndcs[:10]

        safety_result = None

        if selected_ndcs:
            safety_result = complete_safety_check(
                CompleteSafetyRequest(
                    product_ndcs=selected_ndcs,
                    allergies=data.allergies,
                    current_medications=data.current_medications,
                )
            )

        # Attach allergy warnings to individual OTC products.
        allergy_ndcs = set()

        if safety_result:
            allergy_warnings = (
                safety_result
                .get("allergy_and_label_screening", {})
                .get("allergy_and_ingredient_warnings", [])
            )

            for warning in allergy_warnings:
                if warning.get("type") == "reported_allergy_match":
                    allergy_ndcs.add(warning["product_ndc"])

        for item in workflow["symptom_results"]:
            for candidate in item["candidates"]:
                ndc = candidate["product_ndc"]

                candidate["allergy_warning"] = ndc in allergy_ndcs

                candidate["requires_additional_review"] = (
                    candidate.get("requires_additional_review", True)
                    or candidate["allergy_warning"]
                )

                candidate["safety_screening_attempted"] = (
                    ndc in selected_ndcs
                )

                # Preserve the original ingredient-complexity review flag.
                candidate["ingredient_complexity_review_needed"] = (
                    candidate.get("requires_additional_review", True)
                )

                # Clinical screening is incomplete for every candidate.
                candidate["requires_additional_review"] = True
                candidate["requires_clinical_review"] = True
                candidate["clinical_clearance"] = False
                candidate["review_status"] = "not_clinically_cleared"


                candidate["approved_recommendation"] = False             

        # Products are alternatives, not drugs selected together.
        shared_ingredients_across_alternatives = []

        if safety_result:
            warnings = (
                safety_result
                .get("allergy_and_label_screening", {})
                .get("allergy_and_ingredient_warnings", [])
            )

            for warning in warnings:
                if warning.get("type") == "duplicate_active_ingredient":
                    shared_ingredients_across_alternatives.append({
                        "ingredient": warning["ingredient"],
                        "product_ndcs": warning["product_ndcs"],
                        "meaning": (
                            "Shared ingredient across alternative "
                            "search results. This does not mean "
                            "the products are being taken together."
                        )
                    })

        return {
                        "shared_ingredients_across_alternatives": (
                shared_ingredients_across_alternatives
            ),
            "products_are_alternatives": True,

            "symptom_recognition": {
                "recognized": workflow["recognized_symptoms"],
                "details": workflow["recognition_results"],
            },
            "symptoms_requiring_assessment": assessment_needed,
            "discovery_results": workflow["symptom_results"],
            "catalog_status": workflow["catalog_status"],
            "fda_lookup_failed": workflow["fda_lookup_failed"],
            "discovery_status": workflow["discovery_status"],
            "products_submitted_for_screening": selected_ndcs,
            "products_not_screened_due_to_limit": ndcs[10:],
            "safety_results": safety_result,
            "approved_recommendations": [],
            "clinical_clearance": False,
            "requires_professional_review": True,
            "message": (
                "Research prototype. Symptom and FDA label "
                "keyword matching do not establish clinical "
                "appropriateness. Screening is incomplete, "
                "and no product is approved or cleared for "
                "individual use by this response."
            ),
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Symptom and safety workflow could not complete."
        )
        

