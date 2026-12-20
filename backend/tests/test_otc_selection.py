from otc_module.services.otc_selection import select_for_screening


def product(ndc, combination=False, verified=True):
    return {"product_ndc": ndc, "combination_product": combination, "catalog_verified": verified}


def group(symptom, *candidates):
    return {"symptom": symptom, "candidates": list(candidates)}


def test_every_symptom_gets_a_turn():
    results = [
        group("headache", *(product(f"h{i}") for i in range(15))),
        group("sore throat", product("s1"), product("s2")),
        group("cough", product("c1")),
    ]
    selected, remaining = select_for_screening(results, limit=10)
    # Before, the first 10 headache products filled every slot
    assert selected[:3] == ["h0", "s1", "c1"]
    assert selected[3:6] == ["h1", "s2", "h2"]
    assert len(selected) == 10
    assert remaining == [f"h{i}" for i in range(7, 15)]


def test_single_ingredient_before_combination_even_if_it_covers_more():
    cold_flu = product("combo", combination=True)  # found for both symptoms
    results = [
        group("headache", cold_flu, product("h1")),
        group("fever", cold_flu, product("f1")),
    ]
    selected, _ = select_for_screening(results, limit=10)
    assert selected == ["h1", "f1", "combo"]


def test_single_ingredient_covering_more_symptoms_comes_first():
    both = product("both")  # e.g. a pain reliever labeled for headache and fever
    results = [
        group("headache", product("h1"), both),
        group("fever", product("f1"), both),
    ]
    selected, _ = select_for_screening(results, limit=10)
    # "both" covers fever too, so fever's turn in round 1 goes to the next symptom (none)
    assert selected == ["both", "h1", "f1"]
    assert results[0]["candidates"][1]["covers_symptoms"] == ["headache", "fever"]


def test_unverified_and_skipped_symptoms_get_nothing():
    results = [
        group("leg pain", product("l1")),
        group("headache", product("h1", verified=False), product("h2")),
    ]
    selected, remaining = select_for_screening(results, skip_symptoms=["leg pain"])
    assert selected == ["h2"] and remaining == []


def test_limit_and_empty_input():
    assert select_for_screening([]) == ([], [])
    results = [group("headache", product("h1"), product("h2"))]
    assert select_for_screening(results, limit=1) == (["h1"], ["h2"])
