#!/usr/bin/env python3
"""
ROIC Analysis Tool — main entry point.
Usage:
  python src/main.py <financial_file.pdf|.xlsx> [options]

Options:
  --company NAME       Company name (default: "Company")
  --year YEAR          Fiscal year label (default: "2024")
  --industry SECTOR    Industry: retail|saas|manufacturing|services (default: default)
  --out DIR            Output directory (default: ./output)
  --no-pptx            Skip PowerPoint generation
  --no-excel           Skip Excel generation
  --no-html            Skip interactive D3 HTML
"""
import argparse
import json
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent))

from ingestion import ingest
from engine import ROICCalculator
from visualization import generate_html, generate_driver_chart
from output import generate_excel, generate_pptx


def run(
    file_path: str,
    company: str = "Company",
    year: str = "2024",
    industry: str = "default",
    out_dir: str = "./output",
    pptx: bool = True,
    excel: bool = True,
    html: bool = True,
) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] Ingesting {file_path} ...")
    data = ingest(file_path)

    if "error" in data:
        print(f"  ⚠  Ingestion warning: {data['error']}")

    print(f"[2/5] Computing ROIC tree ({industry} industry) ...")
    calc = ROICCalculator(data, industry)
    tree = calc.compute()
    narrative = calc.narrative()

    # Save raw tree JSON
    tree_json_path = out / "roic_tree.json"
    tree_json_path.write_text(json.dumps(tree, indent=2, default=str))
    print(f"  ✓  Tree JSON → {tree_json_path}")

    results = {"tree": tree, "narrative": narrative, "outputs": {}}

    print(f"[3/5] Generating visualizations ...")
    driver_chart = None
    if html:
        html_path = out / f"{company.replace(' ', '_')}_roic_tree.html"
        generate_html(tree, html_path, company=company, year=year)
        results["outputs"]["html"] = str(html_path)
        print(f"  ✓  D3 HTML → {html_path}")

    chart_path = out / "driver_chart.png"
    generate_driver_chart(tree, chart_path, company=company)
    driver_chart = chart_path
    results["outputs"]["driver_chart"] = str(chart_path)
    print(f"  ✓  Driver chart → {chart_path}")

    print(f"[4/5] Generating Excel model ...")
    if excel:
        xl_path = out / f"{company.replace(' ', '_')}_ROIC_Model.xlsx"
        generate_excel(tree, xl_path, company=company)
        results["outputs"]["excel"] = str(xl_path)
        print(f"  ✓  Excel → {xl_path}")

    print(f"[5/5] Generating PowerPoint deck ...")
    if pptx:
        pptx_path = out / f"{company.replace(' ', '_')}_ROIC_Briefing.pptx"
        generate_pptx(tree, narrative, pptx_path, company=company, year=year, driver_chart_path=driver_chart)
        results["outputs"]["pptx"] = str(pptx_path)
        print(f"  ✓  PPTX → {pptx_path}")

    print(f"\n{'='*50}")
    print(f"ROIC: {tree['roic']['value']:.1%}  |  {tree['roic']['assessment']}")
    print(f"\nCEO Narrative:")
    for b in narrative:
        print(f"  • {b}")
    print(f"\nOutputs saved to: {out.resolve()}")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="ROIC Analysis Tool")
    parser.add_argument("file", help="Financial document (.pdf or .xlsx)")
    parser.add_argument("--company", default="Company")
    parser.add_argument("--year", default="2024")
    parser.add_argument("--industry", default="default",
                        choices=["default", "retail", "saas", "manufacturing", "services"])
    parser.add_argument("--out", default="./output")
    parser.add_argument("--no-pptx", action="store_true")
    parser.add_argument("--no-excel", action="store_true")
    parser.add_argument("--no-html", action="store_true")
    args = parser.parse_args()

    run(
        file_path=args.file,
        company=args.company,
        year=args.year,
        industry=args.industry,
        out_dir=args.out,
        pptx=not args.no_pptx,
        excel=not args.no_excel,
        html=not args.no_html,
    )


if __name__ == "__main__":
    main()
