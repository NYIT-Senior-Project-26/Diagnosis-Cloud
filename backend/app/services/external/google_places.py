import re

import httpx

from app.core.config import get_settings

URL = "https://places.googleapis.com/v1/places:searchText"

# What the Find care (3.3) and Pharmacy (3.5) screens show. Google bills by the fields asked for.
FIELDS = (
    "id",
    "displayName",
    "formattedAddress",
    "location",
    "rating",
    "userRatingCount",
    "nationalPhoneNumber",
    "websiteUri",
    "primaryTypeDisplayName",
    "currentOpeningHours.openNow",
)


class PlacesNotConfigured(RuntimeError):
    """GOOGLE_PLACES_API_KEY isn't set."""


async def search_providers(query: str, lat: float, lng: float, radius_m: int = 10000) -> list[dict]:
    """Find nearby clinics/doctors, e.g. query='dermatologist'."""
    key = get_settings().google_places_api_key
    if not key:
        raise PlacesNotConfigured("GOOGLE_PLACES_API_KEY is not set")
    headers = {
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": ",".join(f"places.{f}" for f in FIELDS),
    }
    body = {
        "textQuery": query,
        "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lng}, "radius": radius_m}},
    }
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(URL, json=body, headers=headers)
        r.raise_for_status()
        return r.json().get("places", [])


# Provider listings for Find care (3.3): the website (the NPI Registry has none) and whether
# Google marks the practice permanently closed. Each listed provider is looked up by name and
# address; websiteUri makes it a Text Search Enterprise request.
WEBSITE_FIELDS = ("displayName", "formattedAddress", "websiteUri", "businessStatus")
_website_cache: dict[str, dict] = {}
WEBSITE_CACHE_SIZE = 1000


def _same_address(google_address: str, zip_code: str, street: str) -> bool:
    """True when Google's address has the provider's ZIP and street number, so a different
    practice with a similar name isn't shown as theirs."""
    number = re.match(r"\s*(\d+)", street)
    return zip_code in google_address and (number is None or re.search(rf"\b{number.group(1)}\b", google_address) is not None)


NO_LISTING = {"website": None, "permanently_closed": False}


async def find_listing(npi: str, name: str, address: str, zip_code: str) -> dict:
    """`{"website", "permanently_closed"}` from the provider's Google Places listing. Both are
    empty when Google has no listing at the same address, or the lookup fails (the listing is
    optional, so the provider is still shown)."""
    if npi in _website_cache:
        return _website_cache[npi]
    key = get_settings().google_places_api_key
    if not key:
        raise PlacesNotConfigured("GOOGLE_PLACES_API_KEY is not set")
    headers = {"X-Goog-Api-Key": key, "X-Goog-FieldMask": ",".join(f"places.{f}" for f in WEBSITE_FIELDS)}
    body = {"textQuery": f"{name}, {address}", "pageSize": 1}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(URL, json=body, headers=headers)
            r.raise_for_status()
            places = r.json().get("places", [])
    except (httpx.HTTPError, ValueError):
        return NO_LISTING  # not cached, so a later search can try again

    listing = NO_LISTING
    street = address.split(",", 1)[0]
    if places and _same_address(places[0].get("formattedAddress") or "", zip_code, street):
        place = places[0]
        uri = place.get("websiteUri") or ""
        listing = {
            "website": uri if uri.startswith(("https://", "http://")) else None,
            "permanently_closed": place.get("businessStatus") == "CLOSED_PERMANENTLY",
        }
    if len(_website_cache) >= WEBSITE_CACHE_SIZE:
        _website_cache.pop(next(iter(_website_cache)))
    _website_cache[npi] = listing
    return listing
