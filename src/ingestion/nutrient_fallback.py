#!/usr/bin/env python3
"""
Layer 1 — Nutrient fallback for scanned / low-quality PDFs.
Uses PSPDFKit-labs/nutrient-agent-skill OCR + table extraction scripts.
Requires NUTRIENT_API_KEY env var and the nutrient-agent-skill cloned to skills/.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SKILLS_DIR = Path(__file__).parent.parent.parent / "skills" / "nutrient-agent-skill" / "nutrient-document-processing"
EXTRACT_TEXT = SKILLS_DIR / "scripts" / "extract-text.py"
EXTRACT_TABLE = SKILLS_DIR / "scripts" / "extract-table.py"
OCR_SCRIPT = SKILLS_DIR / "scripts" / "ocr.py"


def is_available() -> bool:
    return bool(os.getenv("NUTRIENT_API_KEY")) and SKILLS_DIR.exists()


def ocr_pdf(input_path: str, output_path: str) -> bool:
    """Run Nutrient OCR on a scanned PDF, outputting searchable PDF."""
    if not is_available():
        return False
    try:
        result = subprocess.run(
            ["uv", "run", str(OCR_SCRIPT), "--input", input_path, "--output", output_path],
            cwd=str(SKILLS_DIR),
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.returncode == 0
    except Exception as e:
        print(f"[nutrient_fallback] OCR failed: {e}", file=sys.stderr)
        return False


def extract_tables(input_path: str) -> list[dict]:
    """Extract tables from PDF using Nutrient, returns list of table dicts."""
    if not is_available():
        return []
    try:
        result = subprocess.run(
            ["uv", "run", str(EXTRACT_TABLE), "--input", input_path, "--output-format", "json"],
            cwd=str(SKILLS_DIR),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode == 0 and result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"[nutrient_fallback] Table extraction failed: {e}", file=sys.stderr)
    return []


def extract_text(input_path: str) -> str:
    """Extract all text from PDF using Nutrient."""
    if not is_available():
        return ""
    try:
        result = subprocess.run(
            ["uv", "run", str(EXTRACT_TEXT), "--input", input_path],
            cwd=str(SKILLS_DIR),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode == 0:
            return result.stdout
    except Exception as e:
        print(f"[nutrient_fallback] Text extraction failed: {e}", file=sys.stderr)
    return ""
