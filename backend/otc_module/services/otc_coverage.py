"""
Expanded symptom vocabulary and FDA label indication terms.

These mappings support preliminary OTC product discovery.
They do not establish a diagnosis or medication suitability.
"""

OTC_COVERAGE = {
    # Pain
    "joint pain": (
        [r"\bjoint(?:s)? (?:pain|ache|aches|hurt|hurts)\b",
         r"\b(?:knee|elbow|shoulder|wrist) pain\b"],
        ["joint pain", "arthritis pain", "minor aches"]
    ),
    "toothache": (
        [r"\btoothache\b", r"\btooth pain\b",
         r"\b(?:tooth|teeth) (?:hurt|hurts|ache)\b"],
        ["toothache", "tooth pain"]
    ),
    "menstrual cramps": (
        [r"\b(?:period|menstrual) (?:cramps?|pain)\b"],
        ["menstrual cramps", "menstrual pain"]
    ),

    # Skin symptoms
    "itching": (
        [r"\bitch(?:es|ing)?\b",
         r"\bitchy (?:skin|feet|foot|body|hands?|arms?|legs?)\b",
         r"\b(?:feet|foot|skin|hands?|arms?|legs?) itch(?:es)?\b"],
        ["itching", "itchy skin"]
    ),
    "rash": (
        [r"\brash(?:es)?\b", r"\bskin irritation\b"],
        ["rash", "skin irritation"]
    ),
    "insect bites": (
        [r"\b(?:insect|bug|mosquito) bites?\b"],
        ["insect bites", "bug bites"]
    ),
    "poison ivy": (
        [r"\bpoison (?:ivy|oak|sumac)\b"],
        ["poison ivy", "poison oak"]
    ),
    "dry skin": (
        [r"\bdry skin\b", r"\bflaky skin\b"],
        ["dry skin", "chapped skin"]
    ),
    "sunburn": (
        [r"\bsunburn(?:ed)?\b"],
        ["sunburn"]
    ),
    "minor burns": (
        [r"\bminor burns?\b", r"\bsmall burns?\b"],
        ["minor burns"]
    ),
    "minor cuts": (
        [r"\b(?:minor|small) (?:cuts?|scrapes?)\b"],
        ["minor cuts", "minor scrapes"]
    ),
    "acne": (
        [r"\bacne\b", r"\bpimples?\b", r"\bblackheads?\b"],
        ["acne", "acne treatment"]
    ),
    "dandruff": (
        [r"\bdandruff\b", r"\bflaky scalp\b"],
        ["dandruff"]
    ),

    # Explicitly reported fungal conditions
    "athlete's foot": (
        [r"\bathlete s foot\b", r"\bfoot fungus\b"],
        ["athlete's foot"]
    ),
    "ringworm": (
        [r"\bringworm\b"],
        ["ringworm"]
    ),
    "jock itch": (
        [r"\bjock itch\b"],
        ["jock itch"]
    ),

    # Other skin conditions
    "warts": (
        [r"\bwarts?\b"],
        ["common warts", "plantar warts"]
    ),
    "cold sores": (
        [r"\bcold sores?\b", r"\bfever blisters?\b"],
        ["cold sores", "fever blisters"]
    ),
    "head lice": (
        [r"\b(?:head )?lice\b"],
        ["head lice", "lice"]
    ),

    # Eyes, ears and mouth
    "dry eyes": (
        [r"\bdry eyes?\b"],
        ["dry eyes", "dry eye"]
    ),
    "itchy eyes": (
        [r"\bitchy eyes?\b", r"\beyes? itch(?:es|ing)?\b",
         r"\beyes?\s+(?:(?:is|are|feel|feels)\s+)?(?:very\s+)?itchy\b"],
        ["itchy eyes", "eye itching"]
    ),
    "earwax": (
        [r"\bear ?wax\b", r"\bblocked ears? from wax\b"],
        ["earwax", "ear wax"]
    ),
    "mouth sores": (
        [r"\b(?:canker|mouth) sores?\b"],
        ["canker sores", "mouth sores"]
    ),

    # Allergy symptoms
    "seasonal allergies": (
        [r"\bhay fever\b", r"\bseasonal allergies\b",
         r"\ballergy symptoms\b"],
        ["hay fever", "allergy symptoms"]
    ),
    "sneezing": (
        [r"\bsneez(?:e|es|ing)\b"],
        ["sneezing"]
    ),

    # Digestive symptoms
    "constipation": (
        [r"\bconstipat(?:ed|ion)\b",
         r"\bdifficulty passing stool\b"],
        ["constipation", "occasional constipation"]
    ),
    "gas and bloating": (
        [r"\bbloat(?:ed|ing)\b", r"\b(?:intestinal|stomach) gas\b",
         r"\bgassy\b"],
        ["gas", "bloating"]
    ),
    "indigestion": (
        [r"\bindigestion\b", r"\bupset stomach\b"],
        ["acid indigestion", "indigestion"]
    ),
    "motion sickness": (
        [r"\bmotion sickness\b", r"\bcar sickness\b",
         r"\bseasick(?:ness)?\b"],
        ["motion sickness"]
    ),
    "hemorrhoids": (
        [r"\bhemorrhoids?\b", r"\bhaemorrhoids?\b"],
        ["hemorrhoids"]
    ),

    # Other common OTC uses
    "occasional sleeplessness": (
        [r"\b(?:trouble|difficulty) sleeping\b",
         r"\boccasional sleeplessness\b"],
        ["occasional sleeplessness", "sleeplessness"]
    ),
    "chapped lips": (
        [r"\bchapped lips?\b", r"\bdry lips?\b"],
        ["chapped lips", "dry lips"]
    ),
}

SYMPTOM_ADDITIONS = {
    category: patterns
    for category, (patterns, terms) in OTC_COVERAGE.items()
}

LABEL_ADDITIONS = {
    category: terms
    for category, (patterns, terms) in OTC_COVERAGE.items()
}
