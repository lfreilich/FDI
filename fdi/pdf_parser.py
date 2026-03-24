"""PDF parser for extracting fire door inspection data from 4site reports.

Handles the standard 4site Consulting Ltd fire door inspection report format:
- Cover page with report metadata
- Section 2.0: Fire Door Inspection Matrix (summary table)
- Section 3.0: Individual door inspection pages (one per door)
- Section 4.0: Action Summary
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

import pdfplumber
from PyPDF2 import PdfReader, PdfWriter

from .models import DoorInspection, ReportMetadata

logger = logging.getLogger(__name__)


def extract_report_metadata(pdf_path: str | Path) -> ReportMetadata:
    """Extract report metadata from the cover page and headers."""
    pdf_path = Path(pdf_path)
    metadata = ReportMetadata()

    with pdfplumber.open(pdf_path) as pdf:
        if not pdf.pages:
            raise ValueError(f"PDF has no pages: {pdf_path}")

        # Extract from first few pages (cover + contents + intro)
        text = ""
        for i in range(min(4, len(pdf.pages))):
            text += pdf.pages[i].extract_text() or ""

        # Report reference
        ref_match = re.search(
            r"Report\s+Ref(?:erence)?\.?\s*:?\s*(FDI\s*[\d/]+)", text
        )
        if ref_match:
            metadata.report_reference = ref_match.group(1).strip()

        # Visit date
        date_match = re.search(
            r"(?:Site\s+)?Visit\s+Date\s*:?\s*(\d{2}/\d{2}/\d{4})", text
        )
        if date_match:
            metadata.visit_date = date_match.group(1)

        # Landlord/Freeholder
        landlord_match = re.search(
            r"Landlord/Freeholder\s*:?\s*(.+?)(?:\n|Visit)", text
        )
        if landlord_match:
            metadata.landlord_freeholder = landlord_match.group(1).strip()

        # Site address
        site_match = re.search(
            r"(?:Undertaken\s+at|Site\s*:?)\s*\n?\s*(.+?)(?:\n\s*[A-Z]\d)", text,
            re.DOTALL,
        )
        if site_match:
            metadata.site_address = site_match.group(1).strip()

        # Postcode
        postcode_match = re.search(r"([A-Z]{1,2}\d{1,2}\s?\d[A-Z]{2})", text)
        if postcode_match:
            metadata.site_postcode = postcode_match.group(1)

        # Inspector name
        inspector_match = re.search(
            r"(?:Report\s+Compiled\s+By|undertaken.*by)\s*\n?\s*([A-Z][a-z]+\s+[A-Z][\w']+)",
            text,
        )
        if inspector_match:
            metadata.inspector_name = inspector_match.group(1).strip()

        # Managing agent
        agent_match = re.search(r"Care\s+of\s*\n?\s*(.+?)(?:\n|Undertaken)", text)
        if agent_match:
            metadata.managing_agent = agent_match.group(1).strip()

        # Report title
        title_match = re.search(
            r"((?:Resident|Communal)\s+(?:Entry\s+)?Fire\s+Door\s+Inspection)", text
        )
        if title_match:
            metadata.report_title = title_match.group(1).strip()

    return metadata


def extract_matrix_data(pdf_path: str | Path) -> list[DoorInspection]:
    """Extract door inspection data from the Section 2.0 matrix table.

    The matrix is a summary table with columns for each inspection criterion.
    Each row represents one door.
    """
    pdf_path = Path(pdf_path)
    inspections = []
    no_access_doors = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            text = page.extract_text() or ""

            # Look for matrix pages
            if "Fire Door Inspection Matrix" not in text and "2.0" not in text:
                continue

            tables = page.extract_tables()
            if not tables:
                continue

            for table in tables:
                if not table or len(table) < 2:
                    continue

                # Identify if this is the main inspection matrix or no-access table
                header_row = table[0]
                header_text = " ".join(str(cell or "") for cell in header_row).lower()

                if "no access" in header_text:
                    # This is the no-access table
                    for row in table[1:]:
                        if not row or not any(row):
                            continue
                        cells = [str(cell or "").strip() for cell in row]
                        if len(cells) >= 5:
                            door = DoorInspection(
                                building_block=cells[0],
                                floor=cells[1],
                                flat_property_no=cells[2],
                                location_description=cells[3] if len(cells) > 3 else "",
                                inspected=False,
                                no_access_reason=cells[4] if len(cells) > 4 else "",
                            )
                            no_access_doors.append(door)

                elif "building" in header_text or "block" in header_text:
                    # This is the main inspection matrix
                    for row in table[1:]:
                        if not row or not any(row):
                            continue
                        cells = [str(cell or "").strip() for cell in row]
                        if len(cells) < 10:
                            continue

                        # Map columns to DoorInspection fields
                        # Standard 4site matrix column order:
                        # 0: Building/Block, 1: Floor, 2: Flat/Property No,
                        # 3: Location Description, 4: Intumescent strips,
                        # 5: Cold smoke seals, 6: Self-closing device,
                        # 7: 3 door hinges, 8: Hinges safety marked,
                        # 9: Self-close overcomes latch, 10: Closed gaps <4mm,
                        # 11: Closed door threshold <9mm, 12: UPVC fire rated,
                        # 13: Min thickness 44mm, 14: Door stop 25mm,
                        # 15: Door furniture good, 16: Letterbox spring loaded
                        door = DoorInspection(
                            building_block=cells[0] if len(cells) > 0 else "",
                            floor=cells[1] if len(cells) > 1 else "",
                            flat_property_no=cells[2] if len(cells) > 2 else "",
                            location_description=cells[3] if len(cells) > 3 else "",
                            intumescent_strips=cells[4] if len(cells) > 4 else "",
                            cold_smoke_seals=cells[5] if len(cells) > 5 else "",
                            self_closing_device=cells[6] if len(cells) > 6 else "",
                            three_hinges_present=cells[7] if len(cells) > 7 else "",
                            hinges_safety_marked=cells[8] if len(cells) > 8 else "",
                            self_close_overcomes_latch=cells[9] if len(cells) > 9 else "",
                            closed_gaps_under_4mm=cells[10] if len(cells) > 10 else "",
                            closed_door_threshold_under_9mm=cells[11] if len(cells) > 11 else "",
                            is_upvc_fire_rated=cells[12] if len(cells) > 12 else "",
                            minimum_thickness_44mm=cells[13] if len(cells) > 13 else "",
                            door_stop_25mm=cells[14] if len(cells) > 14 else "",
                            door_furniture_good=cells[15] if len(cells) > 15 else "",
                            letterbox_spring_loaded=cells[16] if len(cells) > 16 else "",
                        )
                        inspections.append(door)

    # Add no-access doors
    inspections.extend(no_access_doors)

    logger.info(
        "Extracted %d inspected doors and %d no-access doors from matrix",
        len(inspections) - len(no_access_doors),
        len(no_access_doors),
    )
    return inspections


def extract_individual_door_pages(pdf_path: str | Path) -> dict[str, list[int]]:
    """Map each door (by flat/property number) to its individual report page numbers.

    Section 3.0 contains one page per door with detailed findings and photos.
    Returns a dict mapping flat_property_no -> list of page numbers (0-indexed).
    """
    pdf_path = Path(pdf_path)
    door_pages: dict[str, list[int]] = {}

    with pdfplumber.open(pdf_path) as pdf:
        in_section_3 = False
        for page_num, page in enumerate(pdf.pages):
            text = page.extract_text() or ""

            # Detect start of section 3
            if "3.0" in text and "Page per door" in text:
                in_section_3 = True
                continue

            # Detect end of section 3 (section 4 starts)
            if "4.0" in text and "Action Summary" in text:
                in_section_3 = False
                continue

            if not in_section_3:
                continue

            # Try to identify which flat this page belongs to
            # Look for flat/door identifiers in the page text
            flat_match = re.search(
                r"(?:Flat|Door|Property|Unit)\s*(?:No\.?\s*)?:?\s*([A-Z]?/?[\d]+(?:/\d+)?)",
                text,
                re.IGNORECASE,
            )
            if flat_match:
                flat_id = flat_match.group(1).strip()
                if flat_id not in door_pages:
                    door_pages[flat_id] = []
                door_pages[flat_id].append(page_num)
            else:
                # Try alternative patterns (e.g., "D/4", "C/3", "E/5", "A/1")
                alt_match = re.search(r"\b([A-Z]/\d+)\b", text)
                if alt_match:
                    flat_id = alt_match.group(1).strip()
                    if flat_id not in door_pages:
                        door_pages[flat_id] = []
                    door_pages[flat_id].append(page_num)

    logger.info("Mapped %d doors to individual report pages", len(door_pages))
    return door_pages


def extract_door_report_pdf(
    source_pdf: str | Path,
    page_numbers: list[int],
    output_path: str | Path,
) -> Path:
    """Extract specific pages from the source PDF into a new PDF file.

    Used to create individual door report PDFs for each leaseholder.
    """
    source_pdf = Path(source_pdf)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    reader = PdfReader(str(source_pdf))
    writer = PdfWriter()

    for page_num in page_numbers:
        if 0 <= page_num < len(reader.pages):
            writer.add_page(reader.pages[page_num])

    with open(output_path, "wb") as f:
        writer.write(f)

    logger.info("Extracted %d pages to %s", len(page_numbers), output_path)
    return output_path


def parse_fire_door_report(pdf_path: str | Path) -> tuple[
    ReportMetadata, list[DoorInspection], dict[str, list[int]]
]:
    """Main entry point: fully parse a fire door inspection report PDF.

    Returns:
        - ReportMetadata: cover page and header information
        - list[DoorInspection]: inspection data for each door
        - dict[str, list[int]]: mapping of flat IDs to page numbers for individual reports
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"Report PDF not found: {pdf_path}")

    logger.info("Parsing fire door report: %s", pdf_path)

    metadata = extract_report_metadata(pdf_path)
    inspections = extract_matrix_data(pdf_path)
    door_pages = extract_individual_door_pages(pdf_path)

    # Link page numbers to inspections where possible
    for inspection in inspections:
        flat_no = inspection.flat_property_no
        if flat_no in door_pages:
            inspection.page_numbers = door_pages[flat_no]

    metadata.total_doors_inspected = sum(1 for d in inspections if d.inspected)
    metadata.total_doors_no_access = sum(1 for d in inspections if not d.inspected)

    logger.info(
        "Parsed report: %s | %d doors inspected, %d no access",
        metadata.report_reference,
        metadata.total_doors_inspected,
        metadata.total_doors_no_access,
    )

    return metadata, inspections, door_pages
