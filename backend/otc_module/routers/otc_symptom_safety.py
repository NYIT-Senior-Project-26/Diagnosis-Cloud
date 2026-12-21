from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from otc_module.routers.complete_safety import (
    CompleteSafetyRequest,
    complete_safety_check,
)
from otc_module.services.otc_age import NO_OTC_UNDER
from otc_module.services.otc_selection import select_for_screening
from otc_module.services.otc_symptom_workflow import find_otc_candidates
from otc_module.services.otc_wound_safety import assess_wound_severity
from otc_module.services.symptom_red_flags import check_emergency_symptoms

router = APIRouter(
    prefix="/otc",
    tags=["Symptom and Safety Workflow"]
)

# CompleteSafetyRequest supports a maximum of 10 NDCs.
SCREENING_LIMIT = 10

UNDER_AGE_MESSAGE = (
    "Over-the-counter medicines for children under 2 should only be "
    "given on a doctor's or pharmacist's advice."
)

RESULT_MESSAGE = (
    "Research prototype. Symptom and FDA label "
    "keyword matching do not establish clinical "
    "appropriateness. Screening is incomplete, "
    "and no product is approved or cleared for "
    "individual use by this response."
)

SHARED_INGREDIENT_MEANING = (
    "Shared ingredient across alternative "
    "search results. This does not mean "
    "the products are being taken together."
)


class SymptomSafetyRequest(BaseModel):
    symptoms: list[str] = Field(min_length=1, max_length=5)
    allergies: list[str] = Field(default_factory=list, max_length=30)
    current_medications: list[str] = Field(
        default_factory=list, max_length=30
    )
    # From the profile; products are filtered to the label's age range (otc_age.py)
    age: int | None = Field(default=None, ge=0, le=120)


def _no_discovery(catalog_status: str, message: str, assessment: list[str], **extra) -> dict:
    """Response when no products are looked up: red flags, a wound to assess, or under 2."""
    return {
        **extra,
        "symptom_recognition": {
            "recognized": [],
            "details": [],
        },
        "symptoms_requiring_assessment": assessment,
        "discovery_results": [],
        "catalog_status": catalog_status,
        "products_submitted_for_screening": [],
        "products_not_screened_due_to_limit": [],
        "safety_results": None,
        "shared_ingredients_across_alternatives": [],
        "products_are_alternatives": False,
        "approved_recommendations": [],
        "clinical_clearance": False,
        "requires_professional_review": True,
        "message": message,
    }


def _ingredient_warnings(safety_result: dict | None, warning_type: str) -> list[dict]:
    if not safety_result:
        return []
    warnings = (
        safety_result
        .get("allergy_and_label_screening", {})
        .get("allergy_and_ingredient_warnings", [])
    )
    return [w for w in warnings if w.get("type") == warning_type]


def _mark_candidates(symptom_results: list[dict], selected_ndcs: list[str], allergy_ndcs: set[str]) -> None:
    """Adds screening and review flags to every candidate. None is clinically cleared."""
    for item in symptom_results:
        for candidate in item["candidates"]:
            ndc = candidate["product_ndc"]
            candidate["allergy_warning"] = ndc in allergy_ndcs
            candidate["safety_screening_attempted"] = ndc in selected_ndcs
            # The ingredient-complexity flag from discovery, or an allergy match.
            candidate["ingredient_complexity_review_needed"] = (
                candidate.get("requires_additional_review", True)
                or candidate["allergy_warning"]
            )
            # Clinical screening is incomplete for every candidate.
            candidate["requires_additional_review"] = True
            candidate["requires_clinical_review"] = True
            candidate["clinical_clearance"] = False
            candidate["review_status"] = "not_clinically_cleared"
            candidate["approved_recommendation"] = False


@router.post("/symptom-safety-workflow")
def symptom_safety_workflow(data: SymptomSafetyRequest):
    try:
        emergency = check_emergency_symptoms(data.symptoms)
        if emergency["block_otc_discovery"]:
            return _no_discovery(
                "skipped_emergency",
                emergency["message"],
                emergency["detected_categories"],
                emergency_warning=emergency,
            )

        wound = assess_wound_severity(data.symptoms)
        if wound["block_otc_discovery"]:
            return _no_discovery(
                "skipped_wound_assessment",
                wound["message"],
                data.symptoms,
                emergency_warning=emergency,
                wound_assessment=wound,
            )

        if data.age is None:
            return _no_discovery(
                "skipped_age_assessment",
                "Please provide the patient's age before viewing OTC options. "
                "A pharmacist or clinician can help assess appropriate products.",
                data.symptoms,
                emergency_warning=emergency,
            )

        if data.age is not None and data.age < NO_OTC_UNDER:
            return _no_discovery(
                "skipped_age_assessment",
                UNDER_AGE_MESSAGE,
                data.symptoms,
                emergency_warning=emergency,
            )

        workflow = find_otc_candidates(data.symptoms, allergies=data.allergies, age=data.age)

        # Don't treat unsupported symptoms as treatment requests.
        assessment_needed = [s for s in workflow["recognized_symptoms"] if s == "leg pain"]

        # Every symptom gets a turn, single-ingredient products first (otc_selection.py).
        selected_ndcs, unscreened_ndcs = select_for_screening(
            workflow["symptom_results"],
            skip_symptoms=assessment_needed,
            limit=SCREENING_LIMIT,
        )

        safety_result = None
        if selected_ndcs:
            safety_result = complete_safety_check(
                CompleteSafetyRequest(
                    product_ndcs=selected_ndcs,
                    allergies=data.allergies,
                    current_medications=data.current_medications,
                )
            )

        allergy_ndcs = {
            w["product_ndc"] for w in _ingredient_warnings(safety_result, "reported_allergy_match")
        }
        _mark_candidates(workflow["symptom_results"], selected_ndcs, allergy_ndcs)

        # Products are alternatives, not drugs selected together.
        shared_ingredients = [
            {
                "ingredient": w["ingredient"],
                "product_ndcs": w["product_ndcs"],
                "meaning": SHARED_INGREDIENT_MEANING,
            }
            for w in _ingredient_warnings(safety_result, "duplicate_active_ingredient")
        ]

        return {
            "shared_ingredients_across_alternatives": shared_ingredients,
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
            "products_not_screened_due_to_limit": unscreened_ndcs,
            "safety_results": safety_result,
            "approved_recommendations": [],
            "clinical_clearance": False,
            "requires_professional_review": True,
            "message": RESULT_MESSAGE,
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Symptom and safety workflow could not complete."
        )
