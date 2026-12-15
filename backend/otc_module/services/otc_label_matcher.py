
import re


# Specific labeled-use terms for candidate discovery.
# These are NOT automatic treatment recommendations.
LABEL_TERMS = {
    "headache": ["headache", "headaches"],
    "back pain": ["backache", "back pain"],
    "muscle pain": [
        "muscular aches",
        "muscle aches",
        "muscle pain",
    ],
    "fever": ["reduces fever", "reduce fever"],
    "sore throat": ["sore throat"],
    "cough": ["cough"],
    "nasal congestion": ["nasal congestion"],
    "runny nose": ["runny nose"],
    "heartburn": ["heartburn"],
    "diarrhea": ["diarrhea"],
    "nausea": ["nausea"],
}


from otc_module.services.otc_coverage import LABEL_ADDITIONS
LABEL_TERMS.update(LABEL_ADDITIONS)


def clean_text(value):
    return re.sub(
        r"\s+", " ", str(value).casefold()
    ).strip()


def match_label_to_symptoms(label, symptoms):
    indications = label.get("indications_and_usage") or []

    if isinstance(indications, str):
        indications = [indications]

    if not indications:
        return {
            "product_ndc": label.get("product_ndc"),
            "matched_symptoms": [],
            "label_evidence": [],
            "status": "missing_indications",
            "approved_recommendation": False
        }

    text = clean_text(" ".join(indications))

    matched = []
    evidence = []

    for symptom in symptoms:
        terms = LABEL_TERMS.get(symptom, [])

        for term in terms:
            if re.search(
                r"(?<!\w)" + re.escape(term) + r"(?!\w)",
                text
            ):
                matched.append(symptom)
                evidence.append({
                    "symptom": symptom,
                    "matched_term": term,
                    "source": "FDA indications_and_usage"
                })
                break

    return {
        "product_ndc": label.get("product_ndc"),
        "matched_symptoms": matched,
        "label_evidence": evidence,
        "status": (
            "label_candidate_found"
            if matched else "no_supported_label_match"
        ),
        "approved_recommendation": False,
        "requires_safety_screening": True,
        "message": (
            "Keyword-based FDA label candidate discovery only. "
            "This does not establish clinical suitability, "
            "diagnosis, or medication safety."
        )
    }
