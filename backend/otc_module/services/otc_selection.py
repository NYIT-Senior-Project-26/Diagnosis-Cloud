"""Chooses which OTC candidates go on to safety screening, and in what order.

Discovery returns up to 30 candidates per symptom, in the order the symptoms were reported.
Taking the first 10 of that list (the screening limit) let the first symptom fill every slot,
so someone with a headache and a sore throat saw only headache products. Instead:

1. Every symptom gets a turn: candidates are picked round by round, one per symptom per round,
   in the order the symptoms were reported. Within a round, a symptom already covered by a
   product picked that round is skipped, so its slot goes to the next symptom.
2. Within a symptom, single-ingredient products come first, then products that cover more of
   the person's symptoms. A combination product never moves ahead just because it covers more:
   extra ingredients mean more interaction and allergy risk, and medicine for symptoms the
   person may not have.
3. Otherwise discovery's order is kept (it already prefers different active ingredients).

A product covers a symptom when it was found in that symptom's search. This ranks research
candidates only; it does not make any product suitable or safe.
"""


def annotate_coverage(symptom_results: list[dict]) -> dict[str, list[str]]:
    """Sets `covers_symptoms` on every candidate: the searched symptoms whose results include
    its NDC, in reported order. Returns NDC → covered symptoms."""
    coverage: dict[str, list[str]] = {}
    for group in symptom_results:
        for candidate in group["candidates"]:
            symptoms = coverage.setdefault(candidate["product_ndc"], [])
            if group["symptom"] not in symptoms:
                symptoms.append(group["symptom"])
    for group in symptom_results:
        for candidate in group["candidates"]:
            candidate["covers_symptoms"] = list(coverage[candidate["product_ndc"]])
    return coverage


def _rank(candidates: list[dict], coverage: dict[str, list[str]]) -> list[dict]:
    """Single-ingredient first, then more symptoms covered; ties keep discovery's order."""
    return sorted(
        candidates,
        key=lambda c: (
            c.get("combination_product") is not False,  # unknown counts as a combination
            -len(coverage[c["product_ndc"]]),
        ),
    )


def select_for_screening(
    symptom_results: list[dict],
    skip_symptoms: list[str] = (),
    limit: int = 10,
) -> tuple[list[str], list[str]]:
    """Orders the catalog-verified candidates for screening.

    Returns (selected NDCs, up to `limit`, in order; the remaining eligible NDCs).
    Symptoms in `skip_symptoms` (e.g. ones that need assessment) get no products.
    """
    coverage = annotate_coverage(symptom_results)
    queues = [
        (group["symptom"], _rank([c for c in group["candidates"] if c.get("catalog_verified")], coverage))
        for group in symptom_results
        if group["symptom"] not in skip_symptoms
    ]

    selected: list[str] = []
    chosen: set[str] = set()
    positions = [0] * len(queues)
    while len(selected) < limit:
        picked_this_round = False
        covered_this_round: set[str] = set()
        for i, (symptom, queue) in enumerate(queues):
            if len(selected) == limit:
                break
            if symptom in covered_this_round:
                continue
            while positions[i] < len(queue) and queue[positions[i]]["product_ndc"] in chosen:
                positions[i] += 1
            if positions[i] == len(queue):
                continue
            ndc = queue[positions[i]]["product_ndc"]
            positions[i] += 1
            selected.append(ndc)
            chosen.add(ndc)
            covered_this_round.update(coverage[ndc])
            picked_this_round = True
        if not picked_this_round:
            break

    remaining = list(
        dict.fromkeys(c["product_ndc"] for _, queue in queues for c in queue if c["product_ndc"] not in chosen)
    )
    return selected, remaining
