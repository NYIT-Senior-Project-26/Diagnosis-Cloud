from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from otc_module.routers.ddinter import (
    DDInterCheckRequest,
    ddinter_check,
)

router = APIRouter(
    prefix="/otc",
    tags=["Complete Medication Safety"]
)


class CompleteSafetyRequest(BaseModel):
    product_ndcs: list[str] = Field(
        min_length=1,
        max_length=10
    )

    allergies: list[str] = Field(
        default_factory=list,
        max_length=30
    )

    current_medications: list[str] = Field(
        default_factory=list,
        max_length=30
    )


@router.post("/complete-safety-check")
def complete_safety_check(data: CompleteSafetyRequest):

    # Import here to avoid circular imports with main.py
    from otc_module.main import (
        UnifiedSafetyRequest,
        unified_safety_check,
    )

    # Step 1: Existing allergy and FDA-label checks
    unified_result = unified_safety_check(
        UnifiedSafetyRequest(
            product_ndcs=data.product_ndcs,
            allergies=data.allergies,
            current_medications=data.current_medications
        )
    )

    # Step 2: DDInter and RxNorm screening
    ddinter_result = None
    ddinter_status = "not_performed"
    ddinter_error = None

    if data.current_medications:

        try:
            ddinter_result = ddinter_check(
                DDInterCheckRequest(
                    product_ndcs=data.product_ndcs,
                    current_medications=data.current_medications
                )
            )

            ddinter_status = "partial_database_lookup"

        except Exception:
            # Never turn screening failures into safety clearance.
            ddinter_status = "screening_failed"
            ddinter_error = (
                "DDInter screening could not be completed."
            )

    # Step 3: Combined research screening response
    return {
        "products_requested": data.product_ndcs,
        "allergies_provided": len(data.allergies),
        "current_medications_provided": len(
            data.current_medications
        ),

        "allergy_and_label_screening": unified_result,

        "ddinter_screening": {
            "status": ddinter_status,
            "result": ddinter_result,
            "error": ddinter_error
        },

        "screening_status": "incomplete_clinical_screening",
        "interaction_clearance": False,
        "requires_professional_review": True,

        "message": (
            "Research prototype only. "
            "Allergy screening and interaction lookup "
            "are incomplete and are not proof of safety. "
            "Unmatched drug pairs, unrecognized medications, "
            "and missing warnings do not establish that "
            "a medication is safe or appropriate."
        )
    }
