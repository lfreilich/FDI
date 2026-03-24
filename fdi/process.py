"""Main orchestrator for the Fire Door Inspection report processing pipeline.

Pipeline steps:
1. Parse the fire door inspection PDF report
2. Load leaseholder data
3. Match each door inspection to a leaseholder
4. For each matched pair:
   a. Extract the individual door report pages as a separate PDF
   b. Draft a personalised letter using AI
   c. Generate a PDF letter
   d. Combine letter + door report into one document
   e. Send by post (or save for manual posting)
   f. Archive a copy
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from .config import OUTPUT_DIR, POSTAL_API_KEY
from .models import DoorInspection, Leaseholder, LetterRecord, ReportMetadata
from .pdf_parser import parse_fire_door_report, extract_door_report_pdf
from .lease_matcher import (
    load_leaseholders_from_csv,
    load_leaseholders_from_json,
    match_doors_to_leaseholders,
)
from .letter_drafter import draft_letter
from .letter_pdf import generate_letter_pdf, combine_letter_and_report
from .postal_service import send_via_stannp, save_for_manual_posting, archive_letter

logger = logging.getLogger(__name__)


def process_report(
    report_pdf_path: str | Path,
    leaseholders_path: str | Path,
    send_post: bool = False,
    postal_test_mode: bool = True,
    output_dir: str | Path | None = None,
) -> list[LetterRecord]:
    """Process a fire door inspection report end-to-end.

    Args:
        report_pdf_path: Path to the fire door inspection PDF
        leaseholders_path: Path to CSV or JSON file with leaseholder data
        send_post: If True, send letters via postal API
        postal_test_mode: If True, use postal API test mode
        output_dir: Override output directory

    Returns:
        List of LetterRecord objects documenting each processed letter
    """
    report_pdf_path = Path(report_pdf_path)
    leaseholders_path = Path(leaseholders_path)
    out_dir = Path(output_dir) if output_dir else OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Parse the report
    logger.info("=" * 60)
    logger.info("STEP 1: Parsing fire door report: %s", report_pdf_path)
    logger.info("=" * 60)
    metadata, inspections, door_pages = parse_fire_door_report(report_pdf_path)

    logger.info("Report: %s", metadata.report_reference)
    logger.info("Site: %s %s", metadata.site_address, metadata.site_postcode)
    logger.info("Doors inspected: %d", metadata.total_doors_inspected)
    logger.info("Doors no access: %d", metadata.total_doors_no_access)

    # Step 2: Load leaseholder data
    logger.info("=" * 60)
    logger.info("STEP 2: Loading leaseholder data: %s", leaseholders_path)
    logger.info("=" * 60)
    if leaseholders_path.suffix == ".json":
        leaseholders = load_leaseholders_from_json(leaseholders_path)
    else:
        leaseholders = load_leaseholders_from_csv(leaseholders_path)
    logger.info("Loaded %d leaseholders", len(leaseholders))

    # Step 3: Match doors to leaseholders
    logger.info("=" * 60)
    logger.info("STEP 3: Matching doors to leaseholders")
    logger.info("=" * 60)
    matches = match_doors_to_leaseholders(inspections, leaseholders)

    # Step 4: Process each matched pair
    logger.info("=" * 60)
    logger.info("STEP 4: Processing letters for each door")
    logger.info("=" * 60)
    records: list[LetterRecord] = []

    for inspection, leaseholder in matches:
        if leaseholder is None:
            logger.warning(
                "Skipping door %s (no leaseholder match)",
                inspection.door_id,
            )
            continue

        logger.info(
            "Processing: %s -> %s (Flat %s)",
            inspection.door_id,
            leaseholder.name,
            leaseholder.flat_number,
        )

        record = LetterRecord(
            leaseholder=leaseholder,
            door_inspection=inspection,
            report_metadata=metadata,
        )

        safe_flat = leaseholder.flat_number.replace("/", "-")
        safe_ref = metadata.report_reference.replace("/", "-").replace(" ", "")

        # 4a: Extract individual door report pages
        door_report_path = None
        if inspection.page_numbers:
            door_report_path = out_dir / f"door_report_{safe_flat}_{safe_ref}.pdf"
            extract_door_report_pdf(report_pdf_path, inspection.page_numbers, door_report_path)
            record.door_report_pdf_path = str(door_report_path)
            logger.info("  Extracted door report: %s", door_report_path)
        else:
            logger.info("  No individual pages found for this door in section 3.0")

        # 4b: Draft personalised letter
        logger.info("  Drafting letter...")
        letter_text = draft_letter(leaseholder, inspection, metadata)
        record.letter_text = letter_text

        # 4c: Generate letter PDF
        letter_pdf_path = out_dir / f"letter_{safe_flat}_{safe_ref}.pdf"
        generate_letter_pdf(letter_text, leaseholder, metadata, letter_pdf_path)
        record.letter_pdf_path = str(letter_pdf_path)
        logger.info("  Generated letter PDF: %s", letter_pdf_path)

        # 4d: Combine letter + door report
        if door_report_path and door_report_path.exists():
            combined_path = out_dir / f"combined_{safe_flat}_{safe_ref}.pdf"
            combine_letter_and_report(letter_pdf_path, door_report_path, combined_path)
            record.combined_pdf_path = str(combined_path)
            logger.info("  Combined document: %s", combined_path)
        else:
            # If no individual door report pages, just use the letter
            record.combined_pdf_path = str(letter_pdf_path)
            logger.info("  No door report to combine, using letter only")

        # 4e: Send by post or save for manual posting
        combined_path = Path(record.combined_pdf_path)
        if send_post and POSTAL_API_KEY:
            logger.info("  Sending via postal API (test=%s)...", postal_test_mode)
            result = send_via_stannp(combined_path, leaseholder, postal_test_mode)
            if result["success"]:
                record.posted = True
                record.postal_reference = str(result.get("reference", ""))
                logger.info("  Posted: ref=%s", record.postal_reference)
            else:
                logger.error("  Posting failed: %s", result.get("error"))
                save_for_manual_posting(combined_path, leaseholder, metadata)
        else:
            save_for_manual_posting(combined_path, leaseholder, metadata)
            logger.info("  Saved for manual posting")

        # 4f: Archive a copy
        archive_letter(record, combined_path)
        record.archived = True
        logger.info("  Archived")

        records.append(record)

    # Write summary
    summary_path = out_dir / f"processing_summary_{safe_ref}.json"
    _write_summary(records, metadata, summary_path)

    logger.info("=" * 60)
    logger.info("COMPLETE: Processed %d letters", len(records))
    logger.info("Output directory: %s", out_dir)
    logger.info("Summary: %s", summary_path)
    logger.info("=" * 60)

    return records


def _write_summary(
    records: list[LetterRecord],
    metadata: ReportMetadata,
    output_path: Path,
) -> None:
    """Write a JSON summary of all processed letters."""
    summary = {
        "report_reference": metadata.report_reference,
        "site_address": f"{metadata.site_address} {metadata.site_postcode}",
        "visit_date": metadata.visit_date,
        "total_doors": metadata.total_doors_inspected + metadata.total_doors_no_access,
        "letters_generated": len(records),
        "letters_posted": sum(1 for r in records if r.posted),
        "letters": [
            {
                "leaseholder": r.leaseholder.name,
                "flat": r.leaseholder.flat_number,
                "door_inspected": r.door_inspection.inspected,
                "failed_items": r.door_inspection.get_failed_items() if r.door_inspection.inspected else [],
                "posted": r.posted,
                "postal_reference": r.postal_reference,
                "combined_pdf": r.combined_pdf_path,
            }
            for r in records
        ],
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
