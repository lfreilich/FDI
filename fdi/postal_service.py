"""Postal service integration for sending letters by post.

Supports:
- Stannp API (https://www.stannp.com) for UK postal delivery
- Local file-based "dry run" mode for testing

The system generates combined PDFs (letter + door report) and either
sends them via a postal API or saves them locally for manual posting.
"""

from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests

from .config import POSTAL_API_KEY, POSTAL_API_URL, ARCHIVE_DIR, OUTPUT_DIR
from .models import Leaseholder, LetterRecord, ReportMetadata

logger = logging.getLogger(__name__)


def send_via_stannp(
    combined_pdf_path: str | Path,
    leaseholder: Leaseholder,
    test_mode: bool = True,
) -> dict:
    """Send a letter via the Stannp postal API.

    Args:
        combined_pdf_path: Path to the combined letter + report PDF
        leaseholder: Recipient details
        test_mode: If True, uses Stannp test mode (no actual posting)

    Returns:
        API response dict with postal reference
    """
    if not POSTAL_API_KEY:
        logger.warning("No POSTAL_API_KEY configured. Cannot send via Stannp.")
        return {"success": False, "error": "No API key configured"}

    combined_pdf_path = Path(combined_pdf_path)

    url = f"{POSTAL_API_URL}/stannp/letters/post"

    data = {
        "test": str(test_mode).lower(),
        "recipient[title]": "",
        "recipient[firstname]": leaseholder.name.split()[0] if leaseholder.name else "",
        "recipient[lastname]": " ".join(leaseholder.name.split()[1:]) if leaseholder.name else "",
        "recipient[address1]": leaseholder.address_line1,
        "recipient[address2]": leaseholder.address_line2,
        "recipient[address3]": leaseholder.address_line3,
        "recipient[city]": leaseholder.city,
        "recipient[postcode]": leaseholder.postcode,
        "recipient[country]": "GB",
    }

    try:
        with open(combined_pdf_path, "rb") as f:
            files = {"file": (combined_pdf_path.name, f, "application/pdf")}
            response = requests.post(
                url,
                data=data,
                files=files,
                auth=(POSTAL_API_KEY, ""),
                timeout=60,
            )

        response.raise_for_status()
        result = response.json()

        logger.info(
            "Stannp letter sent for %s: ref=%s, test=%s",
            leaseholder.name,
            result.get("data", {}).get("id", "unknown"),
            test_mode,
        )
        return {"success": True, "reference": result.get("data", {}).get("id"), "response": result}

    except requests.RequestException as e:
        logger.error("Stannp API error for %s: %s", leaseholder.name, e)
        return {"success": False, "error": str(e)}


def save_for_manual_posting(
    combined_pdf_path: str | Path,
    leaseholder: Leaseholder,
    metadata: ReportMetadata,
) -> Path:
    """Save the combined PDF to the output directory for manual posting.

    Used when no postal API is configured or as a dry-run option.
    Files are organised by report reference and flat number.
    """
    combined_pdf_path = Path(combined_pdf_path)

    safe_ref = metadata.report_reference.replace("/", "-").replace(" ", "")
    safe_flat = leaseholder.flat_number.replace("/", "-")

    dest_dir = OUTPUT_DIR / "to_post" / safe_ref
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest_path = dest_dir / f"{safe_flat}_{leaseholder.name.replace(' ', '_')}.pdf"
    shutil.copy2(combined_pdf_path, dest_path)

    logger.info("Saved for manual posting: %s", dest_path)
    return dest_path


def archive_letter(
    letter_record: LetterRecord,
    combined_pdf_path: str | Path,
) -> Path:
    """Archive a copy of the letter and metadata for record-keeping.

    Creates an archive entry with:
    - The combined PDF (letter + door report)
    - A JSON metadata file with all letter details
    """
    combined_pdf_path = Path(combined_pdf_path)
    metadata = letter_record.report_metadata
    leaseholder = letter_record.leaseholder

    safe_ref = metadata.report_reference.replace("/", "-").replace(" ", "")
    safe_flat = leaseholder.flat_number.replace("/", "-")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    archive_dir = ARCHIVE_DIR / safe_ref / safe_flat
    archive_dir.mkdir(parents=True, exist_ok=True)

    # Copy the PDF
    pdf_dest = archive_dir / f"letter_{timestamp}.pdf"
    shutil.copy2(combined_pdf_path, pdf_dest)

    # Save metadata JSON
    meta_dest = archive_dir / f"metadata_{timestamp}.json"
    record_data = {
        "leaseholder": {
            "name": leaseholder.name,
            "flat_number": leaseholder.flat_number,
            "floor": leaseholder.floor,
            "building_block": leaseholder.building_block,
            "address": leaseholder.full_address,
            "email": leaseholder.email,
            "lease_reference": leaseholder.lease_reference,
        },
        "report": {
            "reference": metadata.report_reference,
            "site_address": metadata.site_address,
            "visit_date": metadata.visit_date,
            "inspector": metadata.inspector_name,
        },
        "door_inspection": {
            "flat": letter_record.door_inspection.flat_property_no,
            "floor": letter_record.door_inspection.floor,
            "inspected": letter_record.door_inspection.inspected,
            "failed_items": letter_record.door_inspection.get_failed_items(),
        },
        "letter": {
            "generated_at": timestamp,
            "posted": letter_record.posted,
            "postal_reference": letter_record.postal_reference,
            "pdf_path": str(pdf_dest),
        },
    }

    with open(meta_dest, "w", encoding="utf-8") as f:
        json.dump(record_data, f, indent=2, ensure_ascii=False)

    logger.info("Archived letter for %s (Flat %s) at %s", leaseholder.name, leaseholder.flat_number, archive_dir)
    return archive_dir
