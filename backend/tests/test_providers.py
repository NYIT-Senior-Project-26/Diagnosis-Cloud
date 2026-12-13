import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.services.external import google_places, npi_registry

client = TestClient(app)
PARAMS = {"specialty": "Primary care", "lat": 40.7, "lng": -74.0}


def test_nearby_without_api_key_is_503(monkeypatch):
    monkeypatch.setattr(google_places, "get_settings", lambda: Settings(google_places_api_key=""))
    r = client.get("/api/v1/providers/nearby", params=PARAMS)
    assert r.status_code == 503
    assert "GOOGLE_PLACES_API_KEY" in r.json()["detail"]


def test_nearby_asks_google_for_the_fields_the_app_shows(monkeypatch):
    monkeypatch.setattr(google_places, "get_settings", lambda: Settings(google_places_api_key="test-key"))
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["mask"] = request.headers["X-Goog-FieldMask"]
        sent["body"] = request.read()
        return httpx.Response(200, json={"places": [{"id": "p1", "currentOpeningHours": {"openNow": True}}]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        google_places.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )

    r = client.get("/api/v1/providers/nearby", params=PARAMS)
    assert r.status_code == 200
    assert r.json() == [{"id": "p1", "currentOpeningHours": {"openNow": True}}]
    for field in ("location", "userRatingCount", "websiteUri", "primaryTypeDisplayName", "currentOpeningHours.openNow"):
        assert f"places.{field}" in sent["mask"]
    assert b"Primary care" in sent["body"]


# ── NPI Registry search (/providers/search) ──────────────────────────────────

def npi_result(npi, first, last, desc, zip9, *, sex="F", credential="MD", other_desc=None):
    taxonomies = [{"desc": desc, "primary": True}]
    if other_desc:
        taxonomies.insert(0, {"desc": other_desc, "primary": False})
    return {
        "number": npi,
        "enumeration_type": "NPI-1",
        "basic": {"first_name": first, "last_name": last, "credential": credential, "sex": sex},
        "addresses": [
            {"address_purpose": "MAILING", "postal_code": "999990000"},
            {
                "address_purpose": "LOCATION",
                "address_1": "31 EAST 31ST STREET",
                "address_2": "SUITE 4D",
                "city": "NEW YORK",
                "state": "NY",
                "postal_code": zip9,
                "telephone_number": "212-725-5744",
            },
        ],
        "taxonomies": taxonomies,
    }


def mock_registry(monkeypatch, respond):
    """`respond(params) -> list of results`; records every request's params."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        calls.append(params)
        return httpx.Response(200, json={"result_count": 0, "results": respond(params)})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        npi_registry.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    return calls


@pytest.mark.parametrize(
    ("text", "label", "matched"),
    [
        ("Primary care", "Primary care", True),
        ("ENT (Otolaryngology)", "Ear, nose & throat", True),
        ("Urgent care", "Urgent care", True),
        ("Gastroenterology", "Gastroenterology", True),
        ("OB/GYN", "OB-GYN", True),
        ("Internal medicine", "Internal medicine", True),
        ("Podiatry", "Primary care", False),
    ],
)
def test_match_specialty(text, label, matched):
    specialty, ok = npi_registry.match_specialty(text)
    assert (specialty.label, ok) == (label, matched)


def test_match_specialty_needs_whole_short_words():
    # "ent" must not match inside "urgent" or "gastroenterology"
    assert npi_registry.match_specialty("Gastroenterology")[0].label == "Gastroenterology"
    assert npi_registry.match_specialty("Dental pain")[1] is False


def test_search_cleans_up_and_filters_results(monkeypatch):
    results = [
        npi_result("1", "MARCELLA", "ALLEN", "Family Medicine", "100164337"),
        # The term only in the group part of the label: a rheumatologist isn't primary care
        npi_result("2", "STEVEN", "ABRAMSON", "Internal Medicine, Rheumatology", "100162772", sex="M"),
        # Practice address in another ZIP (the registry matched a different address)
        npi_result("3", "SMITA", "AWASTHI", "Family Medicine", "958163370"),
        # A role that doesn't take appointments
        npi_result("4", "JO", "NURSE", "Registered Nurse, Family Medicine", "10016", credential="RN"),
        # Matches through a secondary taxonomy
        npi_result("5", "OMAR", "AHMED", "Pediatrics", "10016", sex="M", other_desc="Internal Medicine"),
    ]
    calls = mock_registry(monkeypatch, lambda p: results if p["postal_code"] == "10016" else [])

    r = client.get("/api/v1/providers/search", params={"specialty": "Primary care", "zip": "10016"})
    assert r.status_code == 200
    body = r.json()
    assert body["specialty"] == "Primary care" and body["specialty_matched"] is True
    assert [p["npi"] for p in body["providers"]] == ["1", "5"]
    allen = body["providers"][0]
    assert allen == {
        "npi": "1",
        "name": "Marcella Allen",
        "credential": "MD",
        "is_organization": False,
        "sex": "female",
        "specialty": "Family Medicine",
        "address": "31 East 31st Street, Suite 4D, New York, NY 10016",
        "zip": "10016",
        "phone": "212-725-5744",
    }
    assert body["providers"][1]["specialty"] == "Internal Medicine"
    first = calls[0]
    assert first["enumeration_type"] == "NPI-1" and first["address_purpose"] == "LOCATION"
    assert {c["taxonomy_description"] for c in calls} == {"Family Medicine", "Internal Medicine", "Primary Care"}


def test_search_widens_to_nearby_zips_when_few_results(monkeypatch):
    def respond(params):
        if params["postal_code"] == "1001*":
            return [npi_result(str(i), "A", f"DOC{i}", "Dermatology", "10010") for i in range(12)]
        return []

    calls = mock_registry(monkeypatch, respond)
    body = client.get("/api/v1/providers/search", params={"specialty": "Dermatology", "zip": "10016"}).json()
    assert body["area"] == "nearby" and len(body["providers"]) == 12
    assert [c["postal_code"] for c in calls] == ["10016", "1001*"]


def test_search_rejects_a_bad_zip():
    r = client.get("/api/v1/providers/search", params={"specialty": "Primary care", "zip": "1001"})
    assert r.status_code == 422


def test_search_registry_error_is_502(monkeypatch):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        npi_registry.httpx,
        "AsyncClient",
        lambda **kw: real_client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"Errors": [{"description": "x"}]})), **kw
        ),
    )
    r = client.get("/api/v1/providers/search", params={"specialty": "Primary care", "zip": "10016"})
    assert r.status_code == 502
