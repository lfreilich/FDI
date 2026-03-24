"""AI-powered letter drafting using the Claude API.

Generates personalised letters to leaseholders informing them of:
- Fire door inspection findings for their specific flat
- Relevant legislation and their responsibilities
- Required remedial actions
- Timescales for compliance
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from .config import ANTHROPIC_API_KEY, COMPANY_NAME, COMPANY_EMAIL, COMPANY_PHONE
from .models import DoorInspection, Leaseholder, ReportMetadata

logger = logging.getLogger(__name__)


def _build_letter_prompt(
    leaseholder: Leaseholder,
    inspection: DoorInspection,
    metadata: ReportMetadata,
) -> str:
    """Build the prompt for Claude to generate a personalised letter."""

    failed_items = inspection.get_failed_items()
    failed_items_text = "\n".join(f"  - {item}" for item in failed_items) if failed_items else "  None"

    no_access_section = ""
    if not inspection.inspected:
        no_access_section = f"""
NOTE: This door could NOT be inspected. The reason was: {inspection.no_access_reason}
The letter should focus on the requirement to provide access for inspection and the
legal obligations around this.
"""

    return f"""You are a professional property management letter writer. Draft a formal letter
to a leaseholder regarding their fire door inspection results.

IMPORTANT CONTEXT:
- This is a formal notification letter about fire safety compliance
- The tone should be professional, clear, and firm but not threatening
- Include relevant UK fire safety legislation
- The letter must be factual and specific to this door's findings

REPORT DETAILS:
- Report Reference: {metadata.report_reference}
- Site Address: {metadata.site_address} {metadata.site_postcode}
- Inspection Date: {metadata.visit_date}
- Inspector: {metadata.inspector_name}
- Managing Agent: {metadata.managing_agent}
- Landlord/Freeholder: {metadata.landlord_freeholder}

LEASEHOLDER DETAILS:
- Name: {leaseholder.name}
- Flat: {leaseholder.flat_number}
- Floor: {leaseholder.floor}
- Lease Reference: {leaseholder.lease_reference}

DOOR INSPECTION RESULTS:
- Door Location: Block {inspection.building_block}, Floor {inspection.floor}, Flat {inspection.flat_property_no}
- Door Was Inspected: {"Yes" if inspection.inspected else "No"}
{no_access_section}

ITEMS THAT FAILED INSPECTION:
{failed_items_text}

FULL INSPECTION DETAILS:
- Intumescent strips fitted and serviceable: {inspection.intumescent_strips}
- Cold smoke seals fitted and serviceable: {inspection.cold_smoke_seals}
- Self-closing device fitted: {inspection.self_closing_device}
- 3 door hinges present: {inspection.three_hinges_present}
- Hinges safety marked: {inspection.hinges_safety_marked}
- Self-close overcomes latch: {inspection.self_close_overcomes_latch}
- Closed gaps under 4mm: {inspection.closed_gaps_under_4mm}
- Door threshold gap under 9mm: {inspection.closed_door_threshold_under_9mm}
- UPVC fire rated: {inspection.is_upvc_fire_rated}
- Minimum 44mm thickness: {inspection.minimum_thickness_44mm}
- Door stop 25mm minimum: {inspection.door_stop_25mm}
- Door furniture in good condition: {inspection.door_furniture_good}
- Letterbox spring-loaded with intumescent seals: {inspection.letterbox_spring_loaded}

SENDING ORGANISATION:
- Company: {COMPANY_NAME}
- Phone: {COMPANY_PHONE}
- Email: {COMPANY_EMAIL}

Please draft the letter with the following structure:
1. Date and reference header
2. Leaseholder address block
3. Subject line referencing the fire door inspection
4. Opening paragraph explaining the purpose
5. A paragraph on the relevant legislation:
   - The Regulatory Reform (Fire Safety) Order 2005 (Article 17)
   - The Fire Safety Act 2021
   - The Fire Safety (England) Regulations 2022 (Regulation 10)
   - The Building Safety Act 2022
   - Section 22 of the RRO regarding co-operation
   - MHCLG Advice Note 16 on fire doors
6. A paragraph on the leaseholder's responsibilities regarding their flat entrance door
7. Specific findings from their door inspection (use the failed items above)
8. Required actions and recommended timescale (28 days for remedial works)
9. Note that a copy of their individual door inspection report is enclosed
10. Closing paragraph with contact details for queries
11. Sign-off

Today's date: {date.today().strftime("%d %B %Y")}

Output ONLY the letter text, no additional commentary."""


def draft_letter(
    leaseholder: Leaseholder,
    inspection: DoorInspection,
    metadata: ReportMetadata,
) -> str:
    """Use Claude API to draft a personalised letter to the leaseholder."""

    if not ANTHROPIC_API_KEY:
        logger.warning("No ANTHROPIC_API_KEY set, using template-based letter instead")
        return _template_letter(leaseholder, inspection, metadata)

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        prompt = _build_letter_prompt(leaseholder, inspection, metadata)

        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )

        letter_text = message.content[0].text
        logger.info("AI letter drafted for %s (Flat %s)", leaseholder.name, leaseholder.flat_number)
        return letter_text

    except Exception as e:
        logger.error("AI letter generation failed: %s. Falling back to template.", e)
        return _template_letter(leaseholder, inspection, metadata)


def _template_letter(
    leaseholder: Leaseholder,
    inspection: DoorInspection,
    metadata: ReportMetadata,
) -> str:
    """Fallback template-based letter when AI is unavailable."""

    today = date.today().strftime("%d %B %Y")
    failed_items = inspection.get_failed_items()

    if not inspection.inspected:
        findings_section = f"""During our recent fire door inspection programme at {metadata.site_address}, our
inspector attended your flat ({leaseholder.flat_number}) on {metadata.visit_date} but was
unable to gain access. The reason recorded was: {inspection.no_access_reason}.

It is essential that access is provided for fire door inspections. Under the legislation
outlined above, the responsible person has a duty to ensure all fire doors are inspected
and maintained. We kindly request that you contact us within 14 days to arrange a
convenient time for the inspection to be carried out."""
    elif failed_items:
        items_text = "\n".join(f"    * {item}" for item in failed_items)
        findings_section = f"""Following the inspection of your flat entrance fire door at {leaseholder.flat_number}
on {metadata.visit_date}, the following items were identified as requiring attention:

{items_text}

These items must be rectified within 28 days of the date of this letter to ensure
your fire door provides adequate protection in the event of a fire. Failure to
address these items may compromise the fire safety of the building and its residents."""
    else:
        findings_section = f"""We are pleased to inform you that the inspection of your flat entrance fire door
at {leaseholder.flat_number} on {metadata.visit_date} did not identify any significant
deficiencies. However, please continue to ensure your fire door is maintained in good
working order and that the self-closing mechanism is not impeded."""

    return f"""{today}

Our Ref: {metadata.report_reference}

{leaseholder.name}
{leaseholder.full_address}

Dear {leaseholder.name},

Re: Fire Door Inspection - {leaseholder.flat_number}, {metadata.site_address} {metadata.site_postcode}
    Report Reference: {metadata.report_reference}

We write to inform you of the results of a recent fire door inspection carried out
at the above property on {metadata.visit_date} by {metadata.inspector_name} of
4site Consulting Limited, instructed by {metadata.managing_agent} on behalf of
{metadata.landlord_freeholder}.

RELEVANT LEGISLATION AND YOUR RESPONSIBILITIES

As a leaseholder, you should be aware of the following legislation relating to
fire doors in residential buildings:

    * The Regulatory Reform (Fire Safety) Order 2005 (RRO) - Article 17 requires
      that the responsible person must ensure fire safety measures, including fire
      doors, are maintained in good working order.

    * The Fire Safety Act 2021 - clarifies that the RRO applies to the structure,
      external walls, and flat entrance doors in multi-occupied residential buildings.

    * The Fire Safety (England) Regulations 2022 - Regulation 10 specifically
      requires the responsible person to carry out checks of flat entrance doors
      on a regular basis (at least annually for all flat entrance doors, quarterly
      for communal fire doors).

    * The Building Safety Act 2022 - introduces additional duties for building
      safety in higher-risk buildings and reinforces the importance of fire door
      maintenance.

    * Section 22 of the RRO requires all persons who share premises (including
      leaseholders and tenants) to co-operate with the responsible person to
      enable compliance with fire safety duties.

    * MHCLG Advice Note 16 provides guidance on fire doors and emphasises that
      flat entrance doors should provide at least 30 minutes of fire resistance
      (FD30S) with appropriate cold smoke seals and intumescent strips.

Your flat entrance door is a critical element of the building's fire safety
strategy. It is designed to protect your means of escape and to prevent the spread
of fire and smoke between your flat and the communal areas. It is your responsibility
as leaseholder to ensure your flat entrance door is maintained to the required
standard and to co-operate with inspections.

INSPECTION FINDINGS

{findings_section}

A copy of the individual inspection report for your fire door is enclosed with
this letter for your records.

If you have any questions regarding this letter or the inspection findings, please
do not hesitate to contact us at {COMPANY_EMAIL} or on {COMPANY_PHONE}.

Yours sincerely,


{COMPANY_NAME}
On behalf of {metadata.managing_agent}

Enc: Fire Door Inspection Report - {leaseholder.flat_number}
"""
