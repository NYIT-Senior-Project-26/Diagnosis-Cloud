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

def npi_result(npi, first, last, desc, zip9, *, sex="F", credential="MD", other_desc=None, basic=None):
    taxonomies = [{"desc": desc, "primary": True}]
    if other_desc:
        taxonomies.insert(0, {"desc": other_desc, "primary": False})
    return {
        "number": npi,
        "enumeration_type": "NPI-1",
        "basic": {"first_name": first, "last_name": last, "credential": credential, "sex": sex, **(basic or {})},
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
        "last_updated": None,
        "distance_miles": 0.0,
    }
    assert body["providers"][1]["specialty"] == "Internal Medicine"
    first = calls[0]
    assert first["enumeration_type"] == "NPI-1" and first["address_purpose"] == "LOCATION"
    assert {c["taxonomy_description"] for c in calls} == {"Family Medicine", "Internal Medicine", "Primary Care"}


def test_search_sorts_by_last_update_and_drops_deactivated(monkeypatch):
    results = [
        npi_result("old", "A", "OLD", "Dermatology", "10016", basic={"status": "A", "last_updated": "2012-09-04"}),
        npi_result("new", "B", "NEW", "Dermatology", "10016", basic={"status": "A", "last_updated": "2026-08-13"}),
        npi_result("mid", "C", "MID", "Dermatology", "10016", basic={"status": "A", "last_updated": "2023-11-14"}),
        npi_result("gone", "D", "GONE", "Dermatology", "10016", basic={"status": "D", "last_updated": "2026-12-01"}),
        npi_result("ended", "E", "END", "Dermatology", "10016", basic={"deactivation_date": "2025-01-01"}),
    ]
    mock_registry(monkeypatch, lambda p: results if p["postal_code"] == "10016" else [])
    body = client.get("/api/v1/providers/search", params={"specialty": "Dermatology", "zip": "10016"}).json()
    assert [p["npi"] for p in body["providers"]] == ["new", "mid", "old"]
    assert body["providers"][0]["last_updated"] == "2026-08-13"


def test_search_sorts_closest_first_then_newest(monkeypatch):
    def respond(params):
        if params["postal_code"] == "1001*":
            return [
                # 10019 (Midtown West) is farther from 10016 than 10010 (Gramercy)
                npi_result("far", "A", "FAR", "Dermatology", "100190000", basic={"last_updated": "2026-12-01"}),
                npi_result("near", "B", "NEAR", "Dermatology", "100100000", basic={"last_updated": "2020-01-01"}),
                npi_result("here-old", "C", "HEREOLD", "Dermatology", "100160000", basic={"last_updated": "2019-01-01"}),
                npi_result("here-new", "D", "HERENEW", "Dermatology", "100160000", basic={"last_updated": "2026-01-01"}),
                # 10015 has no Census ZCTA, so its distance is unknown and it goes last
                npi_result("unknown", "E", "UNKNOWN", "Dermatology", "100150000", basic={"last_updated": "2026-12-12"}),
            ]
        return []

    mock_registry(monkeypatch, respond)
    body = client.get("/api/v1/providers/search", params={"specialty": "Dermatology", "zip": "10016"}).json()
    providers = body["providers"]
    assert [p["npi"] for p in providers] == ["here-new", "here-old", "near", "far", "unknown"]
    assert providers[0]["distance_miles"] == 0.0
    assert 0 < providers[2]["distance_miles"] < providers[3]["distance_miles"] < 5
    assert providers[4]["distance_miles"] is None


def miles(a, b):
    from app.services.external.zip_distance import miles_between

    return miles_between(a, b)


def test_zip_distance():
    assert miles("10016", "10016") == 0.0
    assert 2400 < miles("10016", "90210") < 2500  # New York to Beverly Hills
    assert miles("10016", "00000") is None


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


# ── Provider listings (/providers/listing, Google Places) ─────────────────────

NO_LISTING = {"website": None, "permanently_closed": False}
WEBSITE_PARAMS = {
    "npi": "1234567890",
    "name": "Marcella Allen, MD",
    "address": "31 East 31st Street, Suite 4D, New York, NY 10016",
    "zip": "10016",
}


def mock_places(monkeypatch, places):
    monkeypatch.setattr(google_places, "get_settings", lambda: Settings(google_places_api_key="test-key"))
    monkeypatch.setattr(google_places, "_website_cache", {})
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append({"mask": request.headers["X-Goog-FieldMask"], "body": request.read()})
        return httpx.Response(200, json={"places": places})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        google_places.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    return sent


def test_website_when_google_has_the_same_address(monkeypatch):
    sent = mock_places(
        monkeypatch,
        [{"websiteUri": "https://allenmd.example", "formattedAddress": "31 E 31st St #4D, New York, NY 10016, USA"}],
    )
    r = client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS)
    assert r.status_code == 200 and r.json() == {"website": "https://allenmd.example", "permanently_closed": False}
    assert sent[0]["mask"] == "places.displayName,places.formattedAddress,places.websiteUri,places.businessStatus"
    assert b"Marcella Allen" in sent[0]["body"]

    # A second lookup for the same NPI comes from the cache
    client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS)
    assert len(sent) == 1


@pytest.mark.parametrize(
    "address",
    ["500 E 31st St, New York, NY 10016, USA", "31 E 31st St, Brooklyn, NY 11201, USA"],
)
def test_no_website_when_google_matched_another_address(monkeypatch, address):
    mock_places(monkeypatch, [{"websiteUri": "https://other.example", "formattedAddress": address}])
    assert client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS).json() == NO_LISTING


@pytest.mark.parametrize(
    "address",
    ["500 E 31st St, New York, NY 10016, USA", "31 E 31st St, Brooklyn, NY 11201, USA"],
)
def test_closure_at_another_address_doesnt_hide_the_provider(monkeypatch, address):
    mock_places(monkeypatch, [{"businessStatus": "CLOSED_PERMANENTLY", "formattedAddress": address}])
    assert client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS).json() == NO_LISTING


def test_no_website_when_google_has_none(monkeypatch):
    mock_places(monkeypatch, [{"formattedAddress": "31 E 31st St, New York, NY 10016, USA"}])
    assert client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS).json() == NO_LISTING


@pytest.mark.parametrize(("status", "closed"), [("CLOSED_PERMANENTLY", True), ("CLOSED_TEMPORARILY", False), ("OPERATIONAL", False)])
def test_permanently_closed_from_google(monkeypatch, status, closed):
    mock_places(monkeypatch, [{"businessStatus": status, "formattedAddress": "31 E 31st St, New York, NY 10016, USA"}])
    assert client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS).json() == {
        "website": None,
        "permanently_closed": closed,
    }


def test_website_without_api_key_is_503(monkeypatch):
    monkeypatch.setattr(google_places, "get_settings", lambda: Settings(google_places_api_key=""))
    monkeypatch.setattr(google_places, "_website_cache", {})
    assert client.get("/api/v1/providers/listing", params=WEBSITE_PARAMS).status_code == 503
