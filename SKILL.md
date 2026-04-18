---
name: roic-analysis-tool
description: >-
  Full-stack ROIC decomposition tool for financial diagnostics. Upload a P&L + Balance Sheet
  as PDF or Excel; get back an Extended DuPont ROIC tree, 20+ ratio suite, CEO narrative bullets,
  interactive D3 visualization, Excel model with sensitivity tables, and a PowerPoint briefing deck.
  Integrates PDF/Excel ingestion, Nutrient OCR fallback, FinanceToolkit, ratio_calculator,
  valuation-reconciler, and d3-visualization skills.
---

# ROIC Analysis Tool

Turns raw financial statements into CEO-ready ROIC diagnostics.

## Architecture (5 Layers)

```
Layer 1 — Ingestion:     src/ingestion/   (pdf_parser, excel_parser, nutrient_fallback)
Layer 2 — Engine:        src/engine/      (roic_calculator → Extended DuPont tree + ratio suite)
Layer 3 — Visualization: src/visualization/ (D3 HTML tree + matplotlib driver waterfall)
Layer 4 — Output:        src/output/      (Excel model + PowerPoint deck)
Layer 5 — Orchestration: src/main.py      (single entry point)
```

## Skills Integrated

| Skill | Source | Role |
|-------|--------|------|
| PDF parsing | pdfplumber (pip) | Layer 1 — primary PDF extraction |
| Excel parsing | openpyxl (pip) | Layer 1 — .xlsx ingestion |
| Nutrient OCR | PSPDFKit-labs/nutrient-agent-skill | Layer 1 — scanned PDF fallback |
| ratio_calculator.py | alirezarezvani/claude-skills | Layer 2 — 20-ratio suite |
| valuation-reconciler | lyndonkl/claude | Layer 2 — implied ROIC/growth |
| metrics-tree | lyndonkl/claude | Layer 2 — driver decomposition |
| FinanceToolkit | JerBouma/FinanceToolkit (pip) | Layer 2 — 150+ metrics (optional) |
| d3-visualization | lyndonkl/claude | Layer 3 — interactive ROIC tree HTML |
| python-pptx | pip | Layer 4 — CEO PowerPoint |
| openpyxl | pip | Layer 4 — Excel model + sensitivity |

## Quick Start

```bash
# Activate environment
source venv/bin/activate

# Run on a PDF
python src/main.py financials.pdf --company "Acme Corp" --industry retail --year 2024

# Run on Excel
python src/main.py financials.xlsx --company "Acme Corp" --industry saas

# Outputs written to ./output/:
#   roic_tree.json
#   Acme_Corp_roic_tree.html     (interactive D3)
#   driver_chart.png
#   Acme_Corp_ROIC_Model.xlsx    (live model + sensitivity)
#   Acme_Corp_ROIC_Briefing.pptx (CEO deck)
```

## Slash Command

Use `/roic-analyze` in Claude Code to run analysis interactively.

## Nutrient OCR Setup (optional — for scanned PDFs)

```bash
export NUTRIENT_API_KEY="nutr_sk_..."
# Get key at: https://dashboard.nutrient.io/sign_up/?product=processor
```

## ROIC Tree Structure

```
ROIC
├─ NOPAT Margin
│   ├─ Gross Margin
│   ├─ Operating Expense Ratio
│   ├─ EBIT Margin
│   └─ Effective Tax Rate
└─ Invested Capital Turnover
    ├─ Working Capital Turnover
    │   ├─ DSO (Days Sales Outstanding)
    │   ├─ DIO (Days Inventory Outstanding)
    │   ├─ DPO (Days Payable Outstanding)
    │   └─ CCC (Cash Conversion Cycle)
    └─ Fixed Asset Turnover
        └─ CapEx Intensity
```

## Industry Benchmarks

| Industry | Low ROIC | Median | High |
|----------|----------|--------|------|
| Retail | 8% | 14% | 22% |
| SaaS | 10% | 18% | 35% |
| Manufacturing | 7% | 12% | 20% |
| Services | 12% | 20% | 35% |

## Dependencies

```
pip install financetoolkit openpyxl pdfplumber pandas matplotlib plotly python-pptx python-docx
```
All installed in `venv/`.
