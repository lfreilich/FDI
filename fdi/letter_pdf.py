"""PDF letter generation and document assembly.

Generates professional PDF letters from text content and combines them
with extracted door inspection report pages into a single document
for posting to leaseholders.
"""

from __future__ import annotations

import logging
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    PageBreak,
)
from PyPDF2 import PdfReader, PdfWriter, PdfMerger

from .config import OUTPUT_DIR
from .models import Leaseholder, ReportMetadata

logger = logging.getLogger(__name__)

# Page dimensions
PAGE_WIDTH, PAGE_HEIGHT = A4
LEFT_MARGIN = 25 * mm
RIGHT_MARGIN = 25 * mm
TOP_MARGIN = 25 * mm
BOTTOM_MARGIN = 25 * mm


def _get_styles() -> dict:
    """Create paragraph styles for the letter."""
    base = getSampleStyleSheet()
    return {
        "body": ParagraphStyle(
            "LetterBody",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=11,
            leading=15,
            spaceAfter=6,
        ),
        "heading": ParagraphStyle(
            "LetterHeading",
            parent=base["Normal"],
            fontName="Times-Bold",
            fontSize=11,
            leading=15,
            spaceAfter=6,
            spaceBefore=12,
        ),
        "subject": ParagraphStyle(
            "LetterSubject",
            parent=base["Normal"],
            fontName="Times-Bold",
            fontSize=11,
            leading=15,
            spaceAfter=12,
            spaceBefore=6,
        ),
    }


def _text_to_flowables(letter_text: str, styles: dict) -> list:
    """Convert plain text letter content into ReportLab flowables."""
    flowables = []
    paragraphs = letter_text.split("\n\n")

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        # Detect headings (ALL CAPS lines)
        if para.isupper() and len(para) < 100:
            flowables.append(Paragraph(para, styles["heading"]))
        elif para.startswith("Re:") or para.startswith("RE:"):
            flowables.append(Paragraph(para.replace("\n", "<br/>"), styles["subject"]))
        else:
            # Handle bullet points
            lines = para.split("\n")
            processed_lines = []
            for line in lines:
                line = line.strip()
                if line.startswith("* ") or line.startswith("- "):
                    processed_lines.append(f"&bull; {line[2:]}")
                elif line.startswith("    * ") or line.startswith("    - "):
                    processed_lines.append(f"&nbsp;&nbsp;&nbsp;&nbsp;&bull; {line.strip()[2:]}")
                else:
                    processed_lines.append(line)

            text = "<br/>".join(processed_lines)
            # Escape any XML-unsafe characters
            text = text.replace("&", "&amp;").replace("&amp;bull;", "&bull;").replace("&amp;nbsp;", "&nbsp;").replace("&amp;amp;", "&amp;")
            text = text.replace("<br/&gt;", "<br/>")
            flowables.append(Paragraph(text, styles["body"]))

        flowables.append(Spacer(1, 3 * mm))

    return flowables


def generate_letter_pdf(
    letter_text: str,
    leaseholder: Leaseholder,
    metadata: ReportMetadata,
    output_path: str | Path | None = None,
) -> Path:
    """Generate a PDF letter from the letter text content.

    Args:
        letter_text: The full text of the letter
        leaseholder: The recipient leaseholder
        metadata: Report metadata for reference
        output_path: Where to save the PDF (auto-generated if None)

    Returns:
        Path to the generated PDF file
    """
    if output_path is None:
        safe_flat = leaseholder.flat_number.replace("/", "-")
        filename = f"letter_{safe_flat}_{metadata.report_reference.replace('/', '-')}.pdf"
        output_path = OUTPUT_DIR / filename

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    styles = _get_styles()

    # Build the document
    frame = Frame(
        LEFT_MARGIN,
        BOTTOM_MARGIN,
        PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN,
        PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN,
        id="main_frame",
    )

    doc = BaseDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
    )

    page_template = PageTemplate(id="letter", frames=[frame])
    doc.addPageTemplates([page_template])

    flowables = _text_to_flowables(letter_text, styles)
    doc.build(flowables)

    logger.info("Generated letter PDF: %s", output_path)
    return output_path


def combine_letter_and_report(
    letter_pdf: str | Path,
    door_report_pdf: str | Path,
    output_path: str | Path | None = None,
) -> Path:
    """Combine the letter PDF and the door inspection report into one document.

    The combined PDF has:
    1. The cover letter (pages from letter_pdf)
    2. The individual door inspection report (pages from door_report_pdf)

    This is what gets sent to the leaseholder by post.
    """
    letter_pdf = Path(letter_pdf)
    door_report_pdf = Path(door_report_pdf)

    if output_path is None:
        output_path = letter_pdf.parent / f"combined_{letter_pdf.stem}.pdf"

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    merger = PdfMerger()
    merger.append(str(letter_pdf))
    merger.append(str(door_report_pdf))
    merger.write(str(output_path))
    merger.close()

    logger.info("Combined letter + report: %s", output_path)
    return output_path
