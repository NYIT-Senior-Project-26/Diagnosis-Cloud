import pytest

from otc_module.routers.otc_symptom_safety import SymptomSafetyRequest, symptom_safety_workflow
from otc_module.services.otc_age import age_info, passes_age_filter, youngest_age

CHILD_DIRECTIONS = "Directions this product does not contain directions or complete warnings for adult use. Dosing chart"
COUGH_DROP_DIRECTIONS = (
    "Directions adults and children 5 years and over - dissolve 1 lozenge slowly in mouth. "
    "children under 5 years - ask a doctor"
)
ADULT_12_DIRECTIONS = "adults and children 12 years and over: take 1 tablet. children under 12 years: ask a doctor"


def candidate(brand, directions="", ingredients=("acetaminophen",)):
    label = {"dosage_and_administration": [directions]}
    c = {"brand_name": brand, **age_info(label, brand)}
    product = {"active_ingredients": [{"name": n} for n in ingredients]}
    return c, product


@pytest.mark.parametrize(
    "directions, expected",
    [
        (COUGH_DROP_DIRECTIONS, 5),
        (ADULT_12_DIRECTIONS, 12),
        ("children 6 to under 12 years: 1 tablet. children under 6 years: do not use", 6),
        ("take as directed", None),
    ],
)
def test_youngest_age(directions, expected):
    assert youngest_age(directions.lower()) == expected


def test_formulation_from_brand_or_child_only_wording():
    assert candidate("Topcare Infants Ibuprofen")[0]["age_formulation"] == "infant"
    assert candidate("Childrens Pain Relief")[0]["age_formulation"] == "child"
    # "leader Ibuprofen" is a children's liquid; only its directions say so
    assert candidate("leader Ibuprofen", CHILD_DIRECTIONS)[0]["age_formulation"] == "child"
    assert candidate("Naproxen Sodium 220mg", ADULT_12_DIRECTIONS)[0]["age_formulation"] == "adult"


@pytest.mark.parametrize(
    "age, infant, child, adult_12, cough_drop, no_label_age",
    [
        (None, False, False, True, True, True),  # unknown age is treated as an adult
        (35, False, False, True, True, True),
        (12, False, False, True, True, True),
        (8, False, False, False, True, False),
        (3, False, False, False, False, False),
        (1, False, False, False, False, False),  # under 2: nothing
    ],
)
def test_passes_age_filter(age, infant, child, adult_12, cough_drop, no_label_age):
    cases = {
        "infant": candidate("Infants Ibuprofen"),
        "child": candidate("Childrens Pain Relief", CHILD_DIRECTIONS),
        "adult_12": candidate("Pain Reliever", ADULT_12_DIRECTIONS),
        "cough_drop": candidate("Honey Lemon Cough Drops", COUGH_DROP_DIRECTIONS, ("menthol",)),
        "no_label_age": candidate("Pain Reliever", "take as directed"),
    }
    expected = dict(infant=infant, child=child, adult_12=adult_12, cough_drop=cough_drop, no_label_age=no_label_age)
    assert {k: passes_age_filter(c, p, age) for k, (c, p) in cases.items()} == expected


def test_childrens_product_respects_its_youngest_age():
    c, p = candidate("Childrens Cough", "children 6 to under 12 years: 10 mL. children under 6 years: do not use")
    assert c["age_formulation"] == "child"
    assert passes_age_filter(c, p, 7) and not passes_age_filter(c, p, 4)


def test_no_aspirin_under_18():
    c, p = candidate("Rapidol Aspirin", ADULT_12_DIRECTIONS, ("aspirin",))
    assert not passes_age_filter(c, p, 15)
    assert passes_age_filter(c, p, 18)
    c, p = candidate("Stomach Relief", ADULT_12_DIRECTIONS, ("bismuth subsalicylate",))
    assert not passes_age_filter(c, p, 16)


def test_under_two_gets_no_products(monkeypatch):
    from otc_module.routers import otc_symptom_safety

    def fail(*args, **kwargs):
        raise AssertionError("no product search for under-2s")

    monkeypatch.setattr(otc_symptom_safety, "find_otc_candidates", fail)
    result = symptom_safety_workflow(SymptomSafetyRequest(symptoms=["Fever"], age=1))
    assert result["catalog_status"] == "skipped_age_assessment"
    assert result["discovery_results"] == [] and "under 2" in result["message"]


def test_child_without_min_age_is_not_offered():
    c, p = candidate("Childrens Pain Relief", CHILD_DIRECTIONS)
    assert c["label_min_age"] is None
    assert not passes_age_filter(c, p, 5)


def test_missing_age_blocks_otc_discovery(monkeypatch):
    from otc_module.routers import otc_symptom_safety

    def fail(*args, **kwargs):
        raise AssertionError("No product search when age is missing")

    monkeypatch.setattr(
        otc_symptom_safety, "find_otc_candidates", fail
    )

    result = symptom_safety_workflow(
        SymptomSafetyRequest(symptoms=["headache"], age=None)
    )

    assert result["catalog_status"] == "skipped_age_assessment"
    assert result["products_submitted_for_screening"] == []
    assert result["clinical_clearance"] is False
