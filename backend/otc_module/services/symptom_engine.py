
import re


# Symptom categories used for recognition.
# These are NOT medication recommendations.
SYMPTOM_PATTERNS = {
    "leg pain": [
        r"\bleg pain\b",
        r"\blegs? (?:hurt|hurts|aching|ache|painful)\b",
        r"\bpain in (?:my |the )?legs?\b",
    ],
    "cough": [
        r"\bcough(?:ing|s)?\b",
        r"\bkeep coughing\b",
    ],
    "sore throat": [
        r"\bsore throat\b",
        r"\bthroat irritation\b",
        r"\bthroat (?:hurts|aches|pain)\b",
        r"\bpain (?:in|when swallowing)\b.*\bthroat\b",
    ],
    "headache": [
        r"\bheadaches?\b",
        r"\bhead (?:hurts|aches)\b",
        r"\bpain in (?:my |the )?head\b",
    ],
    "fever": [
        r"\bfever\b",
        r"\bfeverish\b",
    ],
    "nasal congestion": [
        r"\b(?:stuffy|blocked|congested) nose\b",
        r"\bnasal congestion\b",
    ],
    "runny nose": [
        r"\brunny nose\b",
        r"\bnose (?:is )?running\b",
    ],
    "heartburn": [
        r"\bheartburn\b",
        r"\bacid reflux\b",
    ],
    "diarrhea": [
        r"\bdiarrh(?:ea|oea)\b",
        r"\bloose stools?\b",
    ],
    "muscle pain": [
        r"\bmuscle (?:pain|ache|aches|soreness)\b",
        r"\bmy muscles hurt\b",
        r"\bbody (?:pain|ache|aches|soreness)\b",
    ],
    "back pain": [
        r"\bback pain\b",
        r"\bback (?:hurts|aches)\b",
    ],
    "nausea": [
        r"\bnausea\b",
        r"\bnauseous\b",
        r"\bfeel (?:like vomiting|sick to my stomach)\b",
    ],
}


from otc_module.services.otc_coverage import SYMPTOM_ADDITIONS
SYMPTOM_PATTERNS.update(SYMPTOM_ADDITIONS)

from otc_module.services.otc_context_rules import EXTRA_PATTERNS, refine_matches
for category, patterns in EXTRA_PATTERNS.items():
    SYMPTOM_PATTERNS[category].extend(patterns)


def normalize_text(text: str) -> str:
    text = text.casefold().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def recognize_symptoms(symptoms: list[str]) -> dict:
    results = []

    for original in symptoms:
        cleaned = normalize_text(original)
        matches = []

        for category, patterns in SYMPTOM_PATTERNS.items():
            if any(re.search(pattern, cleaned) for pattern in patterns):
                matches.append(category)

        matches = refine_matches(cleaned, matches)

        results.append({
            "input": original,
            "recognized_symptoms": matches,
            "status": "recognized" if matches else "unrecognized"
        })

    return {
        "results": results,
        "recognized_categories": list(dict.fromkeys(
            category
            for item in results
            for category in item["recognized_symptoms"]
        )),
        "medication_recommendations": [],
        "clinical_assessment": "not_performed",
        "message": (
            "Symptom recognition only. No diagnosis, "
            "medication suitability assessment, or safety "
            "screening has been performed."
        )
    }