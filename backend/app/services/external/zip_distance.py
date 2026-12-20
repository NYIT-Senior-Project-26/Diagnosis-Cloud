"""Approximate distance between two US ZIP codes, from their centroids.

The NPI Registry gives a practice's ZIP code but no coordinates, so providers are ordered by
the distance between ZIP centroids. Providers in the searched ZIP are 0 miles away.

Data: app/data/zip_centroids.csv, from the US Census Bureau 2024 Gazetteer ZCTA file
(public domain; www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html),
keeping the ZCTA code and its internal point (INTPTLAT, INTPTLONG). ZCTAs are close to, but not
exactly, USPS ZIP codes; a ZIP that isn't in the file (PO boxes, some businesses) has no distance.
"""

import csv
import math
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "zip_centroids.csv"
EARTH_RADIUS_MILES = 3958.8


@cache
def _centroids() -> dict[str, tuple[float, float]]:
    with DATA.open(newline="") as f:
        return {row["zip"]: (float(row["lat"]), float(row["lon"])) for row in csv.DictReader(f)}


def miles_between(zip_a: str, zip_b: str) -> float | None:
    """Great-circle miles between two 5-digit ZIP centroids; None if either is unknown."""
    if zip_a == zip_b:
        return 0.0
    points = _centroids()
    a, b = points.get(zip_a), points.get(zip_b)
    if a is None or b is None:
        return None
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))
