---
description: Run ROIC tree decomposition on a financial document (PDF or Excel). Usage: /roic-analyze <file> [--company NAME] [--industry retail|saas|manufacturing|services] [--year YEAR]
---

Run ROIC analysis on the provided financial document.

Steps:
1. Activate the virtual environment: `source /Users/laaksandy/Documents/Claude-testing/roic-tool/venv/bin/activate`
2. Parse arguments from the user message: file path, --company, --industry, --year, --out
3. Run: `python /Users/laaksandy/Documents/Claude-testing/roic-tool/src/main.py <file> [options]`
4. Present the ROIC tree, CEO narrative bullets, and paths to generated outputs
5. Open the HTML file if requested: `open <output>/roic_tree.html`

If the file argument is missing, ask the user to provide a PDF or Excel financial document.
If the user provides raw financial figures instead of a file, build a JSON dict with keys income_statement and balance_sheet and save to a temp file first.
