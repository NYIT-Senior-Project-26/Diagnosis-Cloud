from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from shared import Allergy, BloodPressure, ConditionScore, ExistingCondition, Medication, SmokingStatus
from shared.base import NonEmptyStr
from triage.red_flags import RedFlagMatch


class PatientProfile(BaseModel):
    """The app's health profile, as the ML layer's shared models.

    Every field is optional: the profile setup steps can be skipped. Age and sex
    stay top-level on SymptomInput. Insurance is never sent.
    """

    model_config = ConfigDict(extra="forbid")

    blood_pressure: BloodPressure | None = None
    smoking_status: SmokingStatus | None = None
    # Complete entries (e.g. from the medication chat): name, dose, frequency, route
    medications: list[Medication] = Field(default_factory=list, max_length=50)
    # Typed during setup by name only, with no dose or frequency
    medication_names: list[NonEmptyStr] = Field(default_factory=list, max_length=50)
    allergies: list[Allergy] = Field(default_factory=list, max_length=50)
    conditions: list[ExistingCondition] = Field(default_factory=list, max_length=50)

    def summary(self) -> dict:
        """Readable lines for Claude, using the shared models' own formats."""
        return {
            "blood_pressure": self.blood_pressure.value if self.blood_pressure else "not given",
            "smoking": self.smoking_status.value if self.smoking_status else "not given",
            "medications": [str(m) for m in self.medications]
            + [f"{name} (dose and frequency not given)" for name in self.medication_names],
            "allergies": [str(a) for a in self.allergies],
            "conditions": [str(c) for c in self.conditions],
        }


class SymptomInput(BaseModel):
    # In plain words, e.g. the app's symptom chips. The backend matches them to the
    # ML model's symptoms (app/prediction/symptom_map.py); the rest go to Claude as unmatched.
    symptoms: list[str] = Field(min_length=1, max_length=50, examples=[["Headache", "Fever"]])
    # Follow-up question id → selected options, e.g. {"fever": ["Yes"]}
    follow_up_answers: dict[str, list[str]] = Field(
        default_factory=dict, max_length=100, examples=[{"fever": ["Yes"]}]
    )
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female", "other"] | None = None
    duration_days: int | None = Field(default=None, ge=0)
    notes: str | None = None
    profile: PatientProfile | None = None


# Claude's structured output requires "additionalProperties": false on every object,
# which extra="forbid" adds to the JSON schema.
class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    likelihood: Literal["low", "medium", "high"]
    # One plain sentence on what the condition is (the card's description in Figma 3.1)
    description: str
    # Reported symptoms that fit this condition, as short labels ("Fever", "No cough")
    matching_symptoms: list[str]
    # Why it fits this person's answers ("Why this match" in Figma 3.1)
    rationale: str


class PredictionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conditions: list[Condition]
    # Three levels, matching the triage banners. see_doctor covers both "in a day or two" and
    # "today at urgent care"; next_step and recommended_specialty say which.
    urgency: Literal["self_care", "see_doctor", "emergency"]
    # Short headline for "What to do next", e.g. "See a doctor within 24–48 hours"
    next_step: str
    recommended_specialty: str
    advice: str
    # Self-care only: when to see a doctor instead ("See a doctor if you notice"); else empty
    warning_signs: list[str]
    disclaimer: str = (
        "This is not a medical diagnosis. Consult a licensed clinician. "
        "If you think you have an emergency, call 911."
    )


class PredictionResponse(PredictionResult):
    """What /predict returns: Claude's result plus the ML ranking it was given.

    Kept separate from PredictionResult, which is the schema Claude fills in.
    """

    model_candidates: list[ConditionScore] = Field(default_factory=list)
    # Dataset symptoms the ranking is based on
    model_symptoms: list[str] = Field(default_factory=list)
    # Reported symptoms the model never saw (Claude assessed them on its own)
    unmatched_symptoms: list[str] = Field(default_factory=list)
    # Deterministic rules (triage/red_flags.py). When any fire, urgency is always "emergency".
    red_flags: list[RedFlagMatch] = Field(default_factory=list)
