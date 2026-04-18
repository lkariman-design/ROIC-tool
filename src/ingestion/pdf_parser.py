#!/usr/bin/env python3
"""
Layer 1 — PDF ingestion using pdfplumber (primary) with Nutrient fallback for scanned docs.
Extracts P&L and Balance Sheet tables from financial PDFs.
"""
import json
import re
import sys
from pathlib import Path
from typing import Any

import pdfplumber


FINANCIAL_KEYWORDS = {
    "income": ["revenue", "sales", "income", "expense", "ebitda", "profit", "loss", "cogs", "gross"],
    "balance": ["assets", "liabilities", "equity", "cash", "receivable", "payable", "inventory", "debt"],
    "cashflow": ["operating", "investing", "financing", "capex", "depreciation", "amortization"],
}


def _clean_number(raw: str) -> float | None:
    """Parse a financial number string to float, handling parens as negatives."""
    if not raw:
        return None
    s = raw.strip().replace(",", "").replace("$", "").replace("%", "")
    negative = s.startswith("(") or s.startswith("-")
    s = s.strip("()-")
    try:
        val = float(s)
        return -val if negative else val
    except ValueError:
        return None


def _classify_table(rows: list[list[str]]) -> str:
    """Heuristic: classify a table as income/balance/cashflow/unknown."""
    text = " ".join(str(c) for row in rows[:5] for c in row if c).lower()
    scores = {k: sum(1 for kw in kws if kw in text) for k, kws in FINANCIAL_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 2 else "unknown"


def _table_to_dict(rows: list[list[str]]) -> dict[str, Any]:
    """Convert raw table rows into {label: value} mapping."""
    result = {}
    for row in rows:
        if not row or len(row) < 2:
            continue
        label = str(row[0]).strip() if row[0] else None
        if not label or label.lower() in ("", "item", "description"):
            continue
        # Take the last non-empty numeric cell as the value
        for cell in reversed(row[1:]):
            val = _clean_number(str(cell)) if cell else None
            if val is not None:
                result[label] = val
                break
    return result


def parse_pdf(path: str | Path) -> dict[str, Any]:
    """
    Extract financial tables from a PDF.
    Returns structured dict with keys: income_statement, balance_sheet, cash_flow, raw_text.
    """
    path = Path(path)
    result: dict[str, Any] = {
        "source_file": str(path),
        "income_statement": {},
        "balance_sheet": {},
        "cash_flow": {},
        "raw_text": "",
        "tables_found": 0,
    }

    try:
        with pdfplumber.open(path) as pdf:
            all_text = []
            for page in pdf.pages:
                all_text.append(page.extract_text() or "")
                tables = page.extract_tables()
                for table in tables:
                    if not table:
                        continue
                    result["tables_found"] += 1
                    category = _classify_table(table)
                    data = _table_to_dict(table)
                    if category == "income":
                        result["income_statement"].update(data)
                    elif category == "balance":
                        result["balance_sheet"].update(data)
                    elif category == "cashflow":
                        result["cash_flow"].update(data)
            result["raw_text"] = "\n".join(all_text)
    except Exception as e:
        result["error"] = str(e)
        print(f"[pdf_parser] Warning: {e}", file=sys.stderr)

    # Normalize common label variants in income statement
    _normalize_income(result["income_statement"])
    _normalize_balance(result["balance_sheet"])

    return result


_INCOME_ALIASES = {
    "revenue": ["total revenue", "net revenue", "net sales", "total sales", "revenues"],
    "cost_of_goods_sold": ["cost of goods sold", "cogs", "cost of sales", "cost of revenue"],
    "gross_profit": ["gross profit", "gross income"],
    "operating_income": ["operating income", "ebit", "income from operations", "operating profit"],
    "ebitda": ["ebitda", "adjusted ebitda"],
    "net_income": ["net income", "net profit", "net earnings", "profit after tax", "pat"],
    "interest_expense": ["interest expense", "finance costs", "interest charges"],
}

_BALANCE_ALIASES = {
    "total_assets": ["total assets"],
    "current_assets": ["total current assets", "current assets"],
    "cash_and_equivalents": ["cash and cash equivalents", "cash & equivalents", "cash and equivalents", "cash"],
    "accounts_receivable": ["accounts receivable", "trade receivables", "receivables"],
    "inventory": ["inventory", "inventories"],
    "current_liabilities": ["total current liabilities", "current liabilities"],
    "total_debt": ["total debt", "long-term debt", "long term debt", "total borrowings", "total liabilities"],
    "total_equity": ["total equity", "shareholders equity", "stockholders equity", "total shareholders equity"],
    "accounts_payable": ["accounts payable", "trade payables"],
}


def _normalize(data: dict, alias_map: dict) -> None:
    lower_keys = {k.lower(): k for k in data}
    for canonical, aliases in alias_map.items():
        if canonical in data:
            continue
        for alias in aliases:
            if alias.lower() in lower_keys:
                data[canonical] = data[lower_keys[alias.lower()]]
                break


def _normalize_income(d: dict) -> None:
    _normalize(d, _INCOME_ALIASES)


def _normalize_balance(d: dict) -> None:
    _normalize(d, _BALANCE_ALIASES)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: pdf_parser.py <file.pdf>")
        sys.exit(1)
    out = parse_pdf(sys.argv[1])
    print(json.dumps(out, indent=2, default=str))
