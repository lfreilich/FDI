# Fire Door Inspection Report Automation (FDI)

Automated processing of building fire door inspection reports. Parses PDF reports, matches each door to a leaseholder, drafts personalised notification letters using AI, and sends them by post.

## What It Does

1. **Parses** a 4site Consulting fire door inspection PDF report
2. **Extracts** per-door inspection data from the matrix table (Section 2.0)
3. **Identifies** individual door report pages (Section 3.0)
4. **Matches** each inspected door to a leaseholder via CSV/JSON lookup
5. **Drafts** a personalised letter using Claude AI, covering:
   - The Regulatory Reform (Fire Safety) Order 2005
   - The Fire Safety Act 2021
   - The Fire Safety (England) Regulations 2022
   - The Building Safety Act 2022
   - Leaseholder responsibilities
   - Specific inspection findings and required actions
6. **Generates** a PDF letter with the individual door report enclosed
7. **Sends** by post via Stannp API (or saves for manual posting)
8. **Archives** a copy of every letter with metadata

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env
# Edit .env with your API keys and company details

# Run (dry run - generates PDFs locally)
python main.py report.pdf data/leaseholders_sample.csv

# Run with postal sending (test mode)
python main.py report.pdf data/leaseholders_sample.csv --send-post --test

# Run with real postal sending
python main.py report.pdf data/leaseholders_sample.csv --send-post --live
```

## Leaseholder Data Format

### CSV Format
```csv
name,flat_number,floor,building_block,address_line1,address_line2,address_line3,city,postcode,email,lease_reference
Mr J Smith,D/4,1st,1,Flat D/4,49 Parkfield Rd,,Liverpool,L17 8UG,jsmith@example.com,GRT-LIV-001
```

### JSON Format
```json
[
  {
    "name": "Mr J Smith",
    "flat_number": "D/4",
    "floor": "1st",
    "building_block": "1",
    "address_line1": "Flat D/4",
    "address_line2": "49 Parkfield Rd",
    "city": "Liverpool",
    "postcode": "L17 8UG",
    "email": "jsmith@example.com",
    "lease_reference": "GRT-LIV-001"
  }
]
```

## Configuration

Set these in `.env`:

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Claude API key for AI letter drafting |
| `POSTAL_API_KEY` | Stannp API key for postal delivery |
| `COMPANY_NAME` | Your company name for letter header |
| `COMPANY_ADDRESS_LINE1` | Company address |
| `COMPANY_EMAIL` | Contact email shown in letters |
| `COMPANY_PHONE` | Contact phone shown in letters |

If no `ANTHROPIC_API_KEY` is set, a built-in template letter is used instead.

## Output Structure

```
output/
  to_post/                    # PDFs ready for manual posting
    FDI-39109-039-090823-1/
      D-4_Mr_J_Smith.pdf
      C-3_Mrs_A_Johnson.pdf
  letter_D-4_*.pdf            # Individual letter PDFs
  door_report_D-4_*.pdf       # Extracted door report pages
  combined_D-4_*.pdf          # Letter + report combined
  processing_summary_*.json   # Processing summary

archive/
  FDI-39109-039-090823-1/
    D-4/
      letter_20240101_120000.pdf
      metadata_20240101_120000.json
```

## Project Structure

```
fdi/
  __init__.py
  config.py          # Environment and path configuration
  models.py          # Data models (DoorInspection, Leaseholder, etc.)
  pdf_parser.py      # PDF report parsing and page extraction
  lease_matcher.py   # Leaseholder data loading and matching
  letter_drafter.py  # AI letter generation via Claude API
  letter_pdf.py      # PDF letter generation via ReportLab
  postal_service.py  # Stannp postal API and archival
  process.py         # Main processing pipeline orchestrator
main.py              # CLI entry point
```
