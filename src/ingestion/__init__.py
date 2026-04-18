"""Document ingestion layer — PDF, Excel, and Nutrient OCR fallback."""
from pathlib import Path
from typing import Any

from .pdf_parser import parse_pdf
from .excel_parser import parse_excel
from . import nutrient_fallback


def ingest(file_path: str | Path) -> dict[str, Any]:
    """
    Auto-detect file type and parse financials.
    Falls back to Nutrient OCR for scanned PDFs with no extractable tables.
    """
    p = Path(file_path)
    suffix = p.suffix.lower()

    if suffix == ".json":
        import json
        with open(p) as f:
            return json.load(f)

    if suffix in (".xlsx", ".xls", ".xlsm"):
        return parse_excel(p)

    if suffix == ".pdf":
        data = parse_pdf(p)
        # If PDF yielded no tables and Nutrient is available, try OCR first
        if data["tables_found"] == 0 and nutrient_fallback.is_available():
            ocr_output = str(p.with_stem(p.stem + "_ocr"))
            if nutrient_fallback.ocr_pdf(str(p), ocr_output):
                data = parse_pdf(ocr_output)
                data["ocr_applied"] = True
        return data

    raise ValueError(f"Unsupported file type: {suffix}. Supported: .pdf, .xlsx, .xls, .xlsm")
