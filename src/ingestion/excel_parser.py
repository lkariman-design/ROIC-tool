#!/usr/bin/env python3
"""
Layer 1 — Excel ingestion using openpyxl.
Reads P&L and Balance Sheet from .xlsx files — handles multi-sheet workbooks,
named ranges, and formula-evaluated cells.
"""
import json
import re
import sys
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl import load_workbook


_SHEET_PATTERNS = {
    "income": re.compile(r"(p&l|income|profit|loss|revenue|p_l|pnl)", re.I),
    "balance": re.compile(r"(balance|bs|b_s|financial position)", re.I),
    "cashflow": re.compile(r"(cash.?flow|cf|cfs)", re.I),
}

_INCOME_KEYWORDS = ["revenue", "sales", "cogs", "gross profit", "ebitda", "operating income", "net income", "interest expense"]
_BALANCE_KEYWORDS = ["total assets", "current assets", "cash", "receivable", "inventory", "equity", "liabilities", "debt"]


def _cell_value(cell) -> Any:
    """Get numeric or string value from a cell, skipping formulas."""
    v = cell.value
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        v = v.strip()
        # Remove formula results — openpyxl data_only=True handles this
        if v.startswith("="):
            return None
        # Try parsing as number
        clean = v.replace(",", "").replace("$", "").replace("%", "")
        neg = clean.startswith("(") or clean.startswith("-")
        clean = clean.strip("()-")
        try:
            val = float(clean)
            return -val if neg else val
        except ValueError:
            return v if v else None
    return None


def _sheet_to_dict(ws) -> dict[str, float]:
    """Convert a worksheet to {label: value} financial dict."""
    result = {}
    for row in ws.iter_rows():
        cells = [c for c in row if c.value is not None]
        if len(cells) < 2:
            continue
        label_cell = cells[0]
        label = str(label_cell.value).strip() if label_cell.value else None
        if not label or len(label) < 3:
            continue
        # Find the last numeric value in the row (most recent period)
        for cell in reversed(cells[1:]):
            val = _cell_value(cell)
            if isinstance(val, float):
                result[label] = val
                break
    return result


def _classify_sheet_name(name: str) -> str:
    for category, pattern in _SHEET_PATTERNS.items():
        if pattern.search(name):
            return category
    return "unknown"


def _classify_by_content(data: dict) -> str:
    text = " ".join(data.keys()).lower()
    income_score = sum(1 for kw in _INCOME_KEYWORDS if kw in text)
    balance_score = sum(1 for kw in _BALANCE_KEYWORDS if kw in text)
    if income_score > balance_score:
        return "income"
    if balance_score > income_score:
        return "balance"
    return "unknown"


def parse_excel(path: str | Path) -> dict[str, Any]:
    """
    Extract financial data from an Excel file.
    Returns structured dict with income_statement, balance_sheet, cash_flow keys.
    """
    path = Path(path)
    result: dict[str, Any] = {
        "source_file": str(path),
        "income_statement": {},
        "balance_sheet": {},
        "cash_flow": {},
        "sheets_found": [],
    }

    try:
        wb = load_workbook(path, data_only=True)
        result["sheets_found"] = wb.sheetnames

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            category = _classify_sheet_name(sheet_name)
            data = _sheet_to_dict(ws)

            if category == "unknown":
                category = _classify_by_content(data)

            if category == "income":
                result["income_statement"].update(data)
            elif category == "balance":
                result["balance_sheet"].update(data)
            elif category == "cashflow":
                result["cash_flow"].update(data)
            else:
                # Merge into most likely category based on content
                likely = _classify_by_content(data)
                if likely in ("income", "balance", "cashflow"):
                    result[{"income": "income_statement", "balance": "balance_sheet", "cashflow": "cash_flow"}[likely]].update(data)

    except Exception as e:
        result["error"] = str(e)
        print(f"[excel_parser] Warning: {e}", file=sys.stderr)

    # Apply same normalization as PDF parser
    sys.path.insert(0, str(Path(__file__).parent))
    from pdf_parser import _normalize_income, _normalize_balance
    _normalize_income(result["income_statement"])
    _normalize_balance(result["balance_sheet"])

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: excel_parser.py <file.xlsx>")
        sys.exit(1)
    out = parse_excel(sys.argv[1])
    print(json.dumps(out, indent=2, default=str))
