"""Clinicians near a ZIP code from the NPPES NPI Registry (CMS). Free and needs no key.

API: https://npiregistry.cms.hhs.gov/api/?version=2.1 (docs: npiregistry.cms.hhs.gov/api-page).
It has no ratings, hours, insurance or appointment times, only who is registered where.

How the registry searches, and how this module works around it:
- `taxonomy_description` is a substring match on labels like "Psychiatry & Neurology,
  Psychiatry", so "Neurology" also finds psychiatrists. Results are kept only when the term
  is in the part after the comma (or in a label with no comma).
- `postal_code` matches the start of the 9-digit ZIP and allows a trailing `*`, so when a
  ZIP has few results the search widens to nearby ZIPs (same first 4, then first 3 digits).
- At most 200 results per request, sorted by last name. This module re-sorts them by distance
  from the searched ZIP (between ZIP centroids, see zip_distance.py), closest first; providers
  at the same distance (e.g. all in the searched ZIP) are ordered by the record's `last_updated`
  date, newest first. The app shows the top 6.
- Only active NPIs are kept (`basic.status` "A"). The registry has no "closed" flag; a
  deactivated NPI (retired, deceased, business dissolved) is the closest it has.
"""

import asyncio
import re
from dataclasses import dataclass

import httpx

from app.services.external.zip_distance import miles_between

URL = "https://npiregistry.cms.hhs.gov/api/"
PAGE = 200
ENOUGH = 10  # widen to nearby ZIPs when fewer providers than this are found

# Roles that don't take patient appointments themselves.
EXCLUDED_ROLES = (
    "Registered Nurse",
    "Licensed Practical Nurse",
    "Clinical Nurse Specialist",
    "Student",
    "Technician",
    "Technologist",
    "Physical Therapist",
    "Occupational Therapist",
    "Pharmacist",
    "Case Manager",
)


@dataclass(frozen=True)
class Specialty:
    label: str  # shown in the app, e.g. "Primary care"
    terms: tuple[str, ...]  # registry taxonomy terms, one request each
    enumeration_type: str | None = "NPI-1"  # NPI-1 people, NPI-2 organizations, None both


# Checked in order; a keyword matches the start of a word in the recommended specialty.
SPECIALTIES: list[tuple[tuple[str, ...], Specialty]] = [
    (("urgent",), Specialty("Urgent care", ("Urgent Care",), None)),
    (
        ("primary", "family", "general", "gp"),
        Specialty("Primary care", ("Family Medicine", "Internal Medicine", "Primary Care")),
    ),
    (("internal", "internist"), Specialty("Internal medicine", ("Internal Medicine",))),
    (("pediatric", "paediatric", "child"), Specialty("Pediatrics", ("Pediatrics",))),
    (("dermatolog", "skin"), Specialty("Dermatology", ("Dermatology",))),
    (("ent", "otolaryngolog", "otorhinolaryngolog"), Specialty("Ear, nose & throat", ("Otolaryngology",))),
    (("cardiolog", "cardiovascular", "heart"), Specialty("Cardiology", ("Cardiovascular Disease",))),
    (("gastroenterolog", "digestive", "hepatolog"), Specialty("Gastroenterology", ("Gastroenterology",))),
    (("neurolog",), Specialty("Neurology", ("Neurology",))),
    (("orthop", "sports", "bone"), Specialty("Orthopedics", ("Orthopaedic Surgery", "Sports Medicine"))),
    (("obstetric", "gynecolog", "gynaecolog", "obgyn", "ob"), Specialty("OB-GYN", ("Gynecology",))),
    (("urolog",), Specialty("Urology", ("Urology",))),
    (("pulmonolog", "pulmonary", "lung"), Specialty("Pulmonology", ("Pulmonary Disease",))),
    (("endocrinolog", "diabetes"), Specialty("Endocrinology", ("Endocrinology",))),
    (("rheumatolog",), Specialty("Rheumatology", ("Rheumatology",))),
    (("allerg", "immunolog"), Specialty("Allergy & immunology", ("Allergy",))),
    (("psychiatr", "mental"), Specialty("Psychiatry", ("Psychiatry",))),
    (("ophthalmolog", "eye"), Specialty("Ophthalmology", ("Ophthalmology",))),
    (("infectious",), Specialty("Infectious disease", ("Infectious Disease",))),
    (("nephrolog", "kidney"), Specialty("Nephrology", ("Nephrology",))),
]
PRIMARY_CARE = SPECIALTIES[1][1]


def match_specialty(text: str) -> tuple[Specialty, bool]:
    """Maps free text such as Claude's "ENT (Otolaryngology)" to registry terms.

    Returns (specialty, matched); unknown text falls back to primary care, matched=False.
    """
    words = re.findall(r"[a-z]+", text.lower())
    for keywords, specialty in SPECIALTIES:
        if any(w.startswith(k) if len(k) > 3 else w == k for k in keywords for w in words):
            return specialty, True
    return PRIMARY_CARE, False


class RegistryError(RuntimeError):
    """The registry rejected the request or couldn't be reached."""


# Shown in upper case where the registry has them, e.g. "ADRIENNE SPROUSE MD LLC".
UPPER = {"MD", "DO", "NP", "PA", "PC", "LLC", "PLLC", "LLP", "PA-C", "FNP", "NYU", "USA", "II", "III", "IV"}


def pretty(text: str) -> str:
    """ "31 EAST 31ST STREET" → "31 East 31st Street"; keeps MD, LLC and similar upper case."""

    def word(w: str) -> str:
        bare = w.strip(".,()")
        if bare.upper() in UPPER:
            return w.upper()
        if re.search(r"\d", w):  # "31ST" → "31st", but unit numbers like "4D" stay
            return re.sub(r"(\d)(ST|ND|RD|TH)\b", lambda m: m.group(1) + m.group(2).lower(), w.upper())
        return w.capitalize()

    return " ".join(word(w) for w in text.split()).replace("'S ", "'s ")


def specialization(desc: str) -> str:
    """ "Psychiatry & Neurology, Psychiatry" → "Psychiatry"; "Family Medicine" stays."""
    return desc.split(", ", 1)[1] if ", " in desc else desc


def _matching_taxonomy(result: dict, term: str) -> str | None:
    taxonomies = sorted(result.get("taxonomies", []), key=lambda t: not t.get("primary"))
    for t in taxonomies:
        desc = t.get("desc") or ""
        if term.lower() in specialization(desc).lower() and not desc.startswith(EXCLUDED_ROLES):
            return desc
    return None


def _to_provider(result: dict, taxonomy: str, zip_prefix: str) -> dict | None:
    location = next((a for a in result.get("addresses", []) if a.get("address_purpose") == "LOCATION"), None)
    # The registry also matches other addresses, so check the practice address is in the area.
    if not location or not (location.get("postal_code") or "").startswith(zip_prefix):
        return None
    basic = result.get("basic", {})
    if not _is_active(basic):
        return None
    is_org = result.get("enumeration_type") == "NPI-2"
    if is_org:
        dba = next((n for n in result.get("other_names", []) if n.get("type") == "Doing Business As"), None)
        name = pretty((dba or basic).get("organization_name") or "")
        credential = None
    else:
        name = pretty(" ".join(p for p in (basic.get("first_name"), basic.get("last_name")) if p))
        credential = basic.get("credential") or None
    if not name:
        return None
    sex = {"F": "female", "M": "male"}.get(basic.get("sex") or basic.get("gender") or "")
    zip5 = (location.get("postal_code") or "")[:5]
    street = ", ".join(pretty(location[k]) for k in ("address_1", "address_2") if location.get(k))
    return {
        "npi": result.get("number"),
        "name": name,
        "credential": credential,
        "is_organization": is_org,
        "sex": sex,
        "specialty": specialization(taxonomy),
        "address": f"{street}, {pretty(location.get('city') or '')}, {location.get('state') or ''} {zip5}".strip(),
        "zip": zip5,
        "phone": location.get("telephone_number") or None,
        "last_updated": basic.get("last_updated") or None,
    }


def _is_active(basic: dict) -> bool:
    """False for deactivated NPIs. Records without a status are kept (the registry always sends one)."""
    status = basic.get("status")
    return (status is None or status == "A") and not basic.get("deactivation_date")


async def _search_term(client: httpx.AsyncClient, specialty: Specialty, term: str, postal_code: str) -> list[dict]:
    params = {
        "version": "2.1",
        "taxonomy_description": term,
        "postal_code": postal_code,
        "address_purpose": "LOCATION",
        "limit": PAGE,
    }
    if specialty.enumeration_type:
        params["enumeration_type"] = specialty.enumeration_type
    try:
        r = await client.get(URL, params=params)
        r.raise_for_status()
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise RegistryError(f"NPI Registry request failed: {e}") from e
    if "Errors" in data:
        raise RegistryError(f"NPI Registry rejected the search: {data['Errors']}")
    out = []
    for result in data.get("results", []):
        taxonomy = _matching_taxonomy(result, term)
        provider = taxonomy and _to_provider(result, taxonomy, postal_code.rstrip("*"))
        if provider:
            out.append(provider)
    return out


async def search(specialty_text: str, zip_code: str, max_results: int = 100) -> dict:
    """Providers for a specialty in a 5-digit ZIP, widening to nearby ZIPs when there are few."""
    specialty, matched = match_specialty(specialty_text)
    providers: dict[str, dict] = {}
    area = "zip"
    async with httpx.AsyncClient(timeout=15) as client:
        for area, postal_code in (("zip", zip_code), ("nearby", zip_code[:4] + "*"), ("nearby", zip_code[:3] + "*")):
            batches = await asyncio.gather(*(_search_term(client, specialty, t, postal_code) for t in specialty.terms))
            for p in (p for batch in batches for p in batch):
                providers.setdefault(p["npi"], p)
            if len(providers) >= ENOUGH:
                break
    for p in providers.values():
        miles = miles_between(zip_code, p["zip"])
        p["distance_miles"] = None if miles is None else round(miles, 1)
    # Closest first, unknown distances last; ties go most recently updated first
    # ("YYYY-MM-DD" sorts as text, records without a date last). Two stable sorts.
    ordered = sorted(providers.values(), key=lambda p: p["last_updated"] or "", reverse=True)
    ordered.sort(key=lambda p: (p["distance_miles"] is None, p["distance_miles"] or 0.0))
    return {
        "specialty": specialty.label,
        "specialty_matched": matched,
        "area": "zip" if all(p["zip"] == zip_code for p in ordered) else area,
        "providers": ordered[:max_results],
    }
