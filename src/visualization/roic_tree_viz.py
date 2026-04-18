#!/usr/bin/env python3
"""
Layer 3 — ROIC tree visualization.
Generates an interactive D3.js HTML file and a static matplotlib chart.
Uses the d3-visualization skill pattern from lyndonkl/claude.
"""
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


# ─── D3 HTML Template ─────────────────────────────────────────────────────────

_D3_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>ROIC Tree — {company}</title>
<script src="https://d3js.org/d3.v7.min.js"></script>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f1117; color: #e2e8f0; margin: 0; padding: 20px; }}
  h1 {{ text-align: center; font-size: 1.4rem; color: #a78bfa; margin-bottom: 4px; }}
  .subtitle {{ text-align: center; font-size: 0.85rem; color: #64748b; margin-bottom: 20px; }}
  svg {{ display: block; margin: 0 auto; }}
  .node rect {{ stroke-width: 1.5; rx: 6; }}
  .node text {{ font-size: 11px; }}
  .node .metric {{ font-size: 13px; font-weight: 700; }}
  .link {{ fill: none; stroke: #334155; stroke-width: 1.5; }}
  .tooltip {{ position: absolute; background: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 8px 12px; font-size: 12px; pointer-events: none; opacity: 0; transition: opacity 0.2s; max-width: 220px; }}
  .legend {{ display: flex; justify-content: center; gap: 20px; margin-top: 12px; font-size: 12px; }}
  .legend-item {{ display: flex; align-items: center; gap: 6px; }}
  .legend-box {{ width: 14px; height: 14px; border-radius: 3px; }}
</style>
</head>
<body>
<h1>ROIC Decomposition Tree</h1>
<div class="subtitle">{company} &nbsp;|&nbsp; FY{year} &nbsp;|&nbsp; Industry: {industry}</div>
<div class="tooltip" id="tooltip"></div>
<div class="legend">
  <div class="legend-item"><div class="legend-box" style="background:#10b981"></div> Above benchmark</div>
  <div class="legend-item"><div class="legend-box" style="background:#f59e0b"></div> Near median</div>
  <div class="legend-item"><div class="legend-box" style="background:#ef4444"></div> Below benchmark</div>
</div>
<script>
const treeData = {tree_json};
const benchmarks = {bench_json};

const width = 1100, height = 620;
const svg = d3.select("body").append("svg").attr("width", width).attr("height", height);
const g = svg.append("g").attr("transform", "translate(60,40)");

const root = d3.hierarchy(treeData);
const treeLayout = d3.tree().size([width - 120, height - 100]).nodeSize([160, 90]);
treeLayout(root);

// Links
g.selectAll(".link")
  .data(root.links())
  .join("path")
  .attr("class", "link")
  .attr("d", d3.linkVertical().x(d => d.x).y(d => d.y));

// Nodes
const node = g.selectAll(".node")
  .data(root.descendants())
  .join("g")
  .attr("class", "node")
  .attr("transform", d => `translate(${{d.x - 65}},${{d.y}})`);

function nodeColor(d) {{
  const v = d.data.value;
  if (d.data.name === "roic") {{
    if (v >= benchmarks.high) return "#10b981";
    if (v >= benchmarks.median) return "#f59e0b";
    return "#ef4444";
  }}
  return "#334155";
}}

node.append("rect")
  .attr("width", 130).attr("height", 52).attr("y", -26)
  .attr("fill", d => nodeColor(d))
  .attr("stroke", d => d.depth === 0 ? "#a78bfa" : "#475569");

node.append("text")
  .attr("class", "label")
  .attr("x", 65).attr("y", -6)
  .attr("text-anchor", "middle")
  .attr("fill", "#94a3b8")
  .text(d => d.data.label || d.data.name);

node.append("text")
  .attr("class", "metric")
  .attr("x", 65).attr("y", 14)
  .attr("text-anchor", "middle")
  .attr("fill", "#f1f5f9")
  .text(d => {{
    const v = d.data.value;
    if (v === null || v === undefined) return "—";
    const unit = d.data.unit;
    if (unit === "days") return v.toFixed(0) + "d";
    if (unit === "times") return v.toFixed(2) + "x";
    return (v * 100).toFixed(1) + "%";
  }});

// Tooltip
const tooltip = d3.select("#tooltip");
node.on("mouseover", (event, d) => {{
  tooltip.style("opacity", 1)
    .style("left", (event.pageX + 12) + "px")
    .style("top", (event.pageY - 10) + "px")
    .html(`<strong>${{d.data.label}}</strong><br/>${{d.data.formula || ""}}<br/>${{d.data.assessment || ""}}`);
}}).on("mouseout", () => tooltip.style("opacity", 0));
</script>
</body>
</html>"""


def _flatten_tree_for_d3(tree: dict[str, Any]) -> dict:
    """Convert nested ROIC tree dict into D3 hierarchy format."""
    roic = tree["roic"]

    def node(name: str, data: dict) -> dict:
        n = {
            "name": name,
            "label": data.get("label", name),
            "value": data.get("value"),
            "formula": data.get("formula", ""),
            "assessment": data.get("assessment", ""),
            "unit": data.get("unit", "percent"),
        }
        if "children" in data:
            n["children"] = [node(k, v) for k, v in data["children"].items()]
        return n

    return node("roic", roic)


def generate_html(tree: dict[str, Any], output_path: str | Path, company: str = "Company", year: str = "2024") -> Path:
    """Generate interactive D3 HTML ROIC tree."""
    d3_data = _flatten_tree_for_d3(tree)
    bench = tree["roic"].get("benchmark", {"low": 0.08, "median": 0.14, "high": 0.25})
    industry = tree.get("metadata", {}).get("industry", "default")

    html = _D3_TEMPLATE.format(
        company=company,
        year=year,
        industry=industry,
        tree_json=json.dumps(d3_data, indent=2),
        bench_json=json.dumps(bench),
    )

    out = Path(output_path)
    out.write_text(html, encoding="utf-8")
    return out


# ─── Static matplotlib waterfall ──────────────────────────────────────────────

def generate_driver_chart(tree: dict[str, Any], output_path: str | Path, company: str = "Company") -> Path:
    """
    Generate a static matplotlib waterfall chart showing ROIC driver contributions.
    Useful for PDF/PPTX embedding.
    """
    roic = tree["roic"]
    roic_val = roic["value"]
    children = roic["children"]

    margin_val = children["nopat_margin"]["value"]
    ic_val = children["ic_turnover"]["value"]

    gross = children["nopat_margin"]["children"]["gross_margin"]["value"]
    ebit = children["nopat_margin"]["children"]["ebit_margin"]["value"]
    ccc_ch = children["ic_turnover"]["children"]["wc_turnover"]["children"]
    ccc = ccc_ch["ccc"]["value"]
    fa_turn = children["ic_turnover"]["children"]["fa_turnover"]["value"]

    bench = roic.get("benchmark", {"median": 0.14})
    spread = roic_val - bench["median"]

    # Simple horizontal bar — ROIC drivers vs benchmark spread
    labels = ["Gross Margin", "EBIT Margin", "WC Efficiency", "FA Turnover", "ROIC vs Median"]
    # Normalize contributions proportionally to spread
    total = abs(gross) + abs(ebit) + max(0, 1 / max(ccc, 1) * 10) + abs(fa_turn * 0.05) + 1e-6
    contributions = [
        gross * spread / total * 4,
        ebit * spread / total * 4,
        (1 / max(abs(ccc) + 1, 1)) * spread * 20,
        fa_turn * 0.02 * spread,
        spread,
    ]

    colors = ["#10b981" if c >= 0 else "#ef4444" for c in contributions]
    colors[-1] = "#a78bfa"

    fig, ax = plt.subplots(figsize=(10, 4))
    fig.patch.set_facecolor("#0f1117")
    ax.set_facecolor("#1e293b")

    bars = ax.barh(labels, [abs(c) for c in contributions], color=colors, height=0.55, left=[min(c, 0) for c in contributions])
    ax.axvline(0, color="#475569", linewidth=1)

    ax.set_xlabel("Contribution to ROIC vs Industry Median", color="#94a3b8", fontsize=10)
    ax.set_title(f"{company} — ROIC Driver Analysis (FY)", color="#e2e8f0", fontsize=12, pad=12)
    ax.tick_params(colors="#94a3b8", labelsize=9)
    for spine in ax.spines.values():
        spine.set_edgecolor("#334155")

    # Value labels on bars
    for bar, val in zip(bars, contributions):
        ax.text(bar.get_x() + bar.get_width() + 0.001, bar.get_y() + bar.get_height() / 2,
                f"{val:+.1%}", va="center", ha="left", color="#e2e8f0", fontsize=9)

    plt.tight_layout()
    out = Path(output_path)
    fig.savefig(str(out), dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out
