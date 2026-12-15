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
