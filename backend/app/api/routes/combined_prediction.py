
import asyncio

from fastapi import APIRouter, HTTPException

from app.prediction import engine
from app.schemas.prediction import SymptomInput
from app.services.otc_bridge import prepare_otc_request

from otc_module.routers.otc_symptom_safety import (
    SymptomSafetyRequest,
    symptom_safety_workflow,
)

router = APIRouter(
    prefix="/combined",
    tags=["prediction-and-otc"],
)


@router.post("/predict")
async def predict_with_otc(data: SymptomInput):
    """Run team prediction and OTC research from one intake request."""

    try:
        prediction = await engine.predict(data)

    except RuntimeError as exc:
        raise HTTPException(
            status_code=502,
            detail="Prediction service unavailable",
        ) from exc

    prediction_data = prediction.model_dump(mode="json")

    # Do not automatically discover OTC products for cases
    # requiring medical assessment or emergency care.
    if prediction.urgency != "self_care":
        return {
            "prediction": prediction_data,
            "otc": {
                "status": "skipped_due_to_urgency",
                "urgency": prediction.urgency,
                "discovery_results": [],
                "approved_recommendations": [],
                "clinical_clearance": False,
                "requires_professional_review": True,
            },
        }

    otc_inputs = prepare_otc_request(data)

    otc_request = SymptomSafetyRequest(**otc_inputs)

    try:
        # OTC discovery makes synchronous external API calls.
        # Run it in a worker thread to avoid blocking FastAPI.
        otc_result = await asyncio.to_thread(
            symptom_safety_workflow,
            otc_request,
        )

        return {
            "prediction": prediction_data,
            "otc": otc_result,
        }

    except Exception:
        # OTC failure must not falsely imply medication safety
        # or discard a successful symptom prediction.
        return {
            "prediction": prediction_data,
            "otc": {
                "status": "unavailable",
                "discovery_results": [],
                "approved_recommendations": [],
                "clinical_clearance": False,
                "requires_professional_review": True,
                "message": "OTC screening is unavailable.",
            },
        }

