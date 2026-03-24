"""Data models for fire door inspection processing."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DoorInspection:
    """Represents a single door's inspection results from the fire door report."""

    building_block: str
    floor: str
    flat_property_no: str
    location_description: str = ""
    intumescent_strips: str = ""
    cold_smoke_seals: str = ""
    self_closing_device: str = ""
    three_hinges_present: str = ""
    hinges_safety_marked: str = ""
    self_close_overcomes_latch: str = ""
    closed_gaps_under_4mm: str = ""
    closed_door_threshold_under_9mm: str = ""
    is_upvc_fire_rated: str = ""
    minimum_thickness_44mm: str = ""
    door_stop_25mm: str = ""
    door_furniture_good: str = ""
    letterbox_spring_loaded: str = ""
    defects: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    risk_rating: str = ""
    page_numbers: list[int] = field(default_factory=list)
    inspected: bool = True
    no_access_reason: str = ""

    @property
    def door_id(self) -> str:
        return f"Block{self.building_block}-{self.floor}-{self.flat_property_no}"

    def get_failed_items(self) -> list[str]:
        """Return list of inspection items that failed (answered 'No')."""
        checks = {
            "Intumescent strips fitted, suitable and serviceable": self.intumescent_strips,
            "Cold smoke seals fitted, suitable and serviceable": self.cold_smoke_seals,
            "Self-closing device fitted": self.self_closing_device,
            "3 door hinges present": self.three_hinges_present,
            "Hinges safety marked": self.hinges_safety_marked,
            "Self-close action effective and overcomes the latch": self.self_close_overcomes_latch,
            "Closed door/frame gaps under 4mm": self.closed_gaps_under_4mm,
            "Closed door threshold gaps under 9mm": self.closed_door_threshold_under_9mm,
            "UPVC fire rated (if applicable)": self.is_upvc_fire_rated,
            "Minimum thickness of 44mm met": self.minimum_thickness_44mm,
            "Door stop meets minimum 25mm thickness": self.door_stop_25mm,
            "Door furniture in good condition and fire rated": self.door_furniture_good,
            "Letterbox spring loaded and has intumescent seals": self.letterbox_spring_loaded,
        }
        return [desc for desc, val in checks.items() if val.lower() == "no"]


@dataclass
class Leaseholder:
    """Represents a leaseholder/tenant linked to a flat."""

    name: str
    flat_number: str
    floor: str
    building_block: str = "1"
    address_line1: str = ""
    address_line2: str = ""
    address_line3: str = ""
    city: str = ""
    postcode: str = ""
    email: str = ""
    lease_reference: str = ""

    @property
    def full_address(self) -> str:
        parts = [
            self.address_line1,
            self.address_line2,
            self.address_line3,
            self.city,
            self.postcode,
        ]
        return "\n".join(p for p in parts if p)

    @property
    def door_match_key(self) -> str:
        return f"Block{self.building_block}-{self.floor}-{self.flat_number}"


@dataclass
class ReportMetadata:
    """Metadata extracted from the fire door inspection report cover page."""

    report_title: str = ""
    landlord_freeholder: str = ""
    managing_agent: str = ""
    site_address: str = ""
    site_postcode: str = ""
    inspector_name: str = ""
    report_reference: str = ""
    visit_date: str = ""
    total_doors_inspected: int = 0
    total_doors_no_access: int = 0


@dataclass
class LetterRecord:
    """Record of a generated letter for audit/archival purposes."""

    leaseholder: Leaseholder
    door_inspection: DoorInspection
    report_metadata: ReportMetadata
    letter_text: str = ""
    letter_pdf_path: str = ""
    door_report_pdf_path: str = ""
    combined_pdf_path: str = ""
    posted: bool = False
    postal_reference: str = ""
    archived: bool = False
    archive_path: str = ""
