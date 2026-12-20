from typing import Literal

from pydantic import BaseModel


class Provider(BaseModel):
    """A clinician or clinic from the NPI Registry."""

    npi: str
    name: str  # "Marcella Allen" or a clinic name
    credential: str | None  # as registered, e.g. "MD", "M.D.", "FNP-BC"
    is_organization: bool
    sex: Literal["female", "male"] | None
    specialty: str  # e.g. "Family Medicine", "Neurology", "Urgent Care" (the registry label after its group)
    address: str
    zip: str
    phone: str | None
    last_updated: str | None = None  # when the registry record was last updated, "YYYY-MM-DD"
    # Miles from the searched ZIP, between ZIP centroids (0 in the same ZIP); None if unknown
    distance_miles: float | None = None


class ProviderListing(BaseModel):
    """From the provider's Google Places listing at the same address; empty when there's none."""

    website: str | None
    permanently_closed: bool


class ProviderSearch(BaseModel):
    specialty: str  # what was searched, e.g. "Primary care"
    # False when the recommended specialty wasn't recognized and primary care was searched instead
    specialty_matched: bool
    # "nearby" when the ZIP had few results and nearby ZIP codes were included
    area: Literal["zip", "nearby"]
    providers: list[Provider]
