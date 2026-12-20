
from app.schemas.prediction import SymptomInput


def prepare_otc_request(data: SymptomInput) -> dict:
    """Convert team intake data into OTC workflow inputs."""

    medications = []
    allergies = []

    if data.profile is not None:
        medications = [
            medication.name
            for medication in data.profile.medications
        ]

        medications.extend(data.profile.medication_names)

        allergies = [
            allergy.allergen
            for allergy in data.profile.allergies
        ]

    medications = list(
        dict.fromkeys(
            name.strip()
            for name in medications
            if name and name.strip()
        )
    )

    allergies = list(
        dict.fromkeys(
            name.strip()
            for name in allergies
            if name and name.strip()
        )
    )

    return {
        "symptoms": data.symptoms[:5],
        "current_medications": medications,
        "allergies": allergies,
        "age": data.age,
    }

