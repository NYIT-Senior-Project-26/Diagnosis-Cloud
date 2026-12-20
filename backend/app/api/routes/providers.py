from fastapi import APIRouter, HTTPException, Query

from app.schemas.provider import ProviderListing, ProviderSearch
from app.services.external import google_places, npi_registry, zocdoc

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("/search", response_model=ProviderSearch)
async def search(
    specialty: str = Query(min_length=1, max_length=100, examples=["Primary care"]),
    zip: str = Query(pattern=r"^\d{5}$", examples=["10016"]),
):
    """Clinicians for a specialty in a ZIP code, from the NPI Registry (3.3 Find care)."""
    try:
        return await npi_registry.search(specialty, zip)
    except npi_registry.RegistryError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@router.get("/listing", response_model=ProviderListing)
async def listing(
    npi: str = Query(pattern=r"^\d{10}$"),
    name: str = Query(min_length=1, max_length=200),
    address: str = Query(min_length=1, max_length=300),
    zip: str = Query(pattern=r"^\d{5}$"),
):
    """A Find care provider's Google Places listing: website, and whether it's permanently closed
    (the app then drops the provider). Only the provider's public details are sent to Google."""
    try:
        return await google_places.find_listing(npi, name, address, zip)
    except google_places.PlacesNotConfigured as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


@router.get("/nearby")
async def nearby(specialty: str, lat: float, lng: float):
    try:
        return await google_places.search_providers(specialty, lat, lng)
    except google_places.PlacesNotConfigured as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


@router.get("/availability")
async def availability(specialty: str, zip_code: str):
    try:
        return await zocdoc.find_availability(specialty, zip_code)
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e)) from e
