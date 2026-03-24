"""Configuration management for the FDI system."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", BASE_DIR / "output"))
ARCHIVE_DIR = Path(os.getenv("ARCHIVE_DIR", BASE_DIR / "archive"))

# Ensure directories exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

# API Keys
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
POSTAL_API_KEY = os.getenv("POSTAL_API_KEY", "")
POSTAL_API_URL = os.getenv("POSTAL_API_URL", "https://dash.stannp.com/api/v1")

# Company details for letter header
COMPANY_NAME = os.getenv("COMPANY_NAME", "Your Management Company")
COMPANY_ADDRESS = {
    "line1": os.getenv("COMPANY_ADDRESS_LINE1", ""),
    "line2": os.getenv("COMPANY_ADDRESS_LINE2", ""),
    "postcode": os.getenv("COMPANY_POSTCODE", ""),
}
COMPANY_PHONE = os.getenv("COMPANY_PHONE", "")
COMPANY_EMAIL = os.getenv("COMPANY_EMAIL", "")
