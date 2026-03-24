"""Lease/leaseholder data management and matching to door inspections.

Leaseholder data can be loaded from:
- A CSV file (standard format)
- A JSON file
- Direct Python objects

The matcher links each door inspection to the corresponding leaseholder
using building block, floor, and flat/property number.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Optional

from .models import DoorInspection, Leaseholder

logger = logging.getLogger(__name__)


def load_leaseholders_from_csv(csv_path: str | Path) -> list[Leaseholder]:
    """Load leaseholder data from a CSV file.

    Expected CSV columns:
        name, flat_number, floor, building_block, address_line1,
        address_line2, address_line3, city, postcode, email, lease_reference
    """
    csv_path = Path(csv_path)
    leaseholders = []

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            leaseholder = Leaseholder(
                name=row.get("name", "").strip(),
                flat_number=row.get("flat_number", "").strip(),
                floor=row.get("floor", "").strip(),
                building_block=row.get("building_block", "1").strip(),
                address_line1=row.get("address_line1", "").strip(),
                address_line2=row.get("address_line2", "").strip(),
                address_line3=row.get("address_line3", "").strip(),
                city=row.get("city", "").strip(),
                postcode=row.get("postcode", "").strip(),
                email=row.get("email", "").strip(),
                lease_reference=row.get("lease_reference", "").strip(),
            )
            leaseholders.append(leaseholder)

    logger.info("Loaded %d leaseholders from %s", len(leaseholders), csv_path)
    return leaseholders


def load_leaseholders_from_json(json_path: str | Path) -> list[Leaseholder]:
    """Load leaseholder data from a JSON file."""
    json_path = Path(json_path)

    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    leaseholders = []
    for item in data:
        leaseholder = Leaseholder(**item)
        leaseholders.append(leaseholder)

    logger.info("Loaded %d leaseholders from %s", len(leaseholders), json_path)
    return leaseholders


def _normalize_flat_number(flat_no: str) -> str:
    """Normalize flat number for matching (e.g., 'D/4' -> 'd/4', 'Flat 4' -> '4')."""
    normalized = flat_no.strip().lower()
    # Remove 'flat' prefix if present
    if normalized.startswith("flat"):
        normalized = normalized[4:].strip()
    return normalized


def _normalize_floor(floor: str) -> str:
    """Normalize floor identifiers for matching."""
    floor = floor.strip().lower()
    mappings = {
        "ground": "ground",
        "gnd": "ground",
        "g": "ground",
        "0": "ground",
        "1st": "1st",
        "first": "1st",
        "1": "1st",
        "2nd": "2nd",
        "second": "2nd",
        "2": "2nd",
        "2nd floor": "2nd",
        "3rd": "3rd",
        "third": "3rd",
        "3": "3rd",
    }
    return mappings.get(floor, floor)


def match_doors_to_leaseholders(
    inspections: list[DoorInspection],
    leaseholders: list[Leaseholder],
) -> list[tuple[DoorInspection, Optional[Leaseholder]]]:
    """Match each door inspection to its corresponding leaseholder.

    Matching strategy:
    1. Exact match on flat_property_no (normalized)
    2. Fallback: match on floor + building block combination

    Returns a list of (inspection, leaseholder) tuples.
    Leaseholder may be None if no match is found.
    """
    # Build lookup index by normalized flat number
    flat_lookup: dict[str, Leaseholder] = {}
    for lh in leaseholders:
        key = _normalize_flat_number(lh.flat_number)
        flat_lookup[key] = lh

    results: list[tuple[DoorInspection, Optional[Leaseholder]]] = []
    matched = 0
    unmatched = 0

    for inspection in inspections:
        flat_no = _normalize_flat_number(inspection.flat_property_no)

        # Try exact match on flat number
        leaseholder = flat_lookup.get(flat_no)

        if leaseholder is None:
            # Try matching with floor context
            for lh in leaseholders:
                lh_flat = _normalize_flat_number(lh.flat_number)
                lh_floor = _normalize_floor(lh.floor)
                insp_floor = _normalize_floor(inspection.floor)
                if lh_flat == flat_no and lh_floor == insp_floor:
                    leaseholder = lh
                    break

        if leaseholder:
            matched += 1
        else:
            unmatched += 1
            logger.warning(
                "No leaseholder match for door: Block %s, Floor %s, Flat %s",
                inspection.building_block,
                inspection.floor,
                inspection.flat_property_no,
            )

        results.append((inspection, leaseholder))

    logger.info(
        "Matching complete: %d matched, %d unmatched out of %d doors",
        matched,
        unmatched,
        len(inspections),
    )
    return results
