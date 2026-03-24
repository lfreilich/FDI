#!/usr/bin/env python3
"""Fire Door Inspection Report Automation - CLI Entry Point.

Usage:
    python main.py <report_pdf> <leaseholders_csv_or_json> [options]

Examples:
    # Dry run (generate PDFs locally, no posting)
    python main.py report.pdf leaseholders.csv

    # Send via postal API in test mode
    python main.py report.pdf leaseholders.csv --send-post --test

    # Send for real via postal API
    python main.py report.pdf leaseholders.csv --send-post

    # Custom output directory
    python main.py report.pdf leaseholders.csv --output-dir ./my_output
"""

import argparse
import logging
import sys
from pathlib import Path

from fdi.process import process_report


def setup_logging(verbose: bool = False) -> None:
    """Configure logging for the application."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("fdi_processing.log"),
        ],
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fire Door Inspection Report Automation",
        epilog=(
            "This tool parses a 4site fire door inspection report PDF, matches "
            "each door to a leaseholder, drafts personalised letters using AI, "
            "and sends them by post."
        ),
    )

    parser.add_argument(
        "report_pdf",
        type=Path,
        help="Path to the fire door inspection report PDF",
    )
    parser.add_argument(
        "leaseholders",
        type=Path,
        help="Path to leaseholder data file (CSV or JSON)",
    )
    parser.add_argument(
        "--send-post",
        action="store_true",
        default=False,
        help="Send letters via postal API (default: save locally for manual posting)",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        default=True,
        help="Use postal API test mode (no real posting). Default: True",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Use postal API live mode (real posting). Overrides --test",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Override output directory (default: ./output)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        default=False,
        help="Enable verbose/debug logging",
    )

    args = parser.parse_args()

    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)

    # Validate inputs
    if not args.report_pdf.exists():
        logger.error("Report PDF not found: %s", args.report_pdf)
        return 1

    if not args.leaseholders.exists():
        logger.error("Leaseholders file not found: %s", args.leaseholders)
        return 1

    postal_test_mode = not args.live

    logger.info("Fire Door Inspection Report Automation")
    logger.info("Report: %s", args.report_pdf)
    logger.info("Leaseholders: %s", args.leaseholders)
    logger.info("Send post: %s", args.send_post)
    logger.info("Postal mode: %s", "LIVE" if not postal_test_mode else "TEST")

    if args.send_post and not postal_test_mode:
        logger.warning("*** LIVE POSTAL MODE - Letters will be physically posted ***")
        response = input("Are you sure you want to send real letters? (yes/no): ")
        if response.lower() != "yes":
            logger.info("Aborted by user")
            return 0

    try:
        records = process_report(
            report_pdf_path=args.report_pdf,
            leaseholders_path=args.leaseholders,
            send_post=args.send_post,
            postal_test_mode=postal_test_mode,
            output_dir=args.output_dir,
        )

        logger.info("Successfully processed %d letters", len(records))
        return 0

    except Exception:
        logger.exception("Processing failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
