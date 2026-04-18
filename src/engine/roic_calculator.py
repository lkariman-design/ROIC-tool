#!/usr/bin/env python3
"""
Layer 2 — ROIC Engine.
Implements Extended DuPont ROIC tree decomposition.
Integrates ratio_calculator.py from alirezarezvani/claude-skills and
FinanceToolkit for 150+ metrics.

ROIC Tree:
  ROIC = NOPAT Margin × Invested Capital Turnover
       = (EBIT × (1-t)) / Revenue × Revenue / Invested Capital

Extended DuPont drivers:
  NOPAT Margin = Gross Margin × (1 - Operating Expense Ratio) × (1 - Tax Shield)
  IC Turnover  = Revenue / (Working Capital + Fixed Assets)
  Working Capital = Current Assets - Current Liabilities (ex-cash, ex-short-term debt)
"""
import sys
from pathlib import Path
from typing import Any

# Pull in ratio calculator from cloned alirezarezvani/claude-skills
_RATIO_CALC_PATH = Path(__file__).parent.parent.parent / "skills" / "claude-skills" / "finance" / "financial-analyst" / "scripts"
sys.path.insert(0, str(_RATIO_CALC_PATH))

from ratio_calculator import FinancialRatioCalculator, safe_divide


def _tax_rate(income: dict) -> float:
    """Estimate effective tax rate from income statement."""
    ebt = income.get("earnings_before_tax", income.get("income_before_tax", 0))
    tax = income.get("income_tax", income.get("tax_expense", income.get("provision_for_taxes", 0)))
    if ebt and tax:
        return abs(safe_divide(tax, ebt))
    return 0.25  # default corporate tax rate


def _invested_capital(balance: dict) -> float:
    """
    Invested Capital = Total Equity + Total Debt - Cash (excess)
    Or alternatively: Net Working Capital + Net Fixed Assets + Goodwill
    """
    equity = balance.get("total_equity", 0)
    debt = balance.get("total_debt", 0)
    cash = balance.get("cash_and_equivalents", 0)
    # Keep minimum operating cash (2% of assets as rule of thumb)
    total_assets = balance.get("total_assets", 0)
    operating_cash = min(cash, total_assets * 0.02)
    excess_cash = max(0, cash - operating_cash)
    return equity + debt - excess_cash


def _working_capital(balance: dict) -> float:
    """Net working capital = Current Assets - Cash - Current Liabilities + Short-term debt."""
    ca = balance.get("current_assets", 0)
    cl = balance.get("current_liabilities", 0)
    cash = balance.get("cash_and_equivalents", 0)
    short_debt = balance.get("short_term_debt", 0)
    return (ca - cash) - (cl - short_debt)


def _nopat(income: dict, tax_rate: float) -> float:
    """Net Operating Profit After Tax = EBIT × (1 - t)"""
    ebit = income.get("operating_income", 0)
    return ebit * (1 - tax_rate)


class ROICCalculator:
    """Full ROIC tree decomposition with industry benchmarks."""

    INDUSTRY_ROIC_BENCHMARKS = {
        "retail": {"low": 0.08, "median": 0.14, "high": 0.22},
        "manufacturing": {"low": 0.07, "median": 0.12, "high": 0.20},
        "saas": {"low": 0.10, "median": 0.18, "high": 0.35},
        "services": {"low": 0.12, "median": 0.20, "high": 0.35},
        "default": {"low": 0.08, "median": 0.14, "high": 0.25},
    }

    def __init__(self, data: dict[str, Any], industry: str = "default") -> None:
        self.income = data.get("income_statement", {})
        self.balance = data.get("balance_sheet", {})
        self.cash_flow = data.get("cash_flow", {})
        self.market = data.get("market_data", {})
        self.industry = industry.lower() if industry.lower() in self.INDUSTRY_ROIC_BENCHMARKS else "default"
        self.tree: dict[str, Any] = {}

    def compute(self) -> dict[str, Any]:
        """Compute full ROIC tree. Returns nested tree dict."""
        income, balance = self.income, self.balance
        revenue = income.get("revenue", 0)
        tax_rate = _tax_rate(income)

        # ── Core ROIC ─────────────────────────────────────────────────────
        invested_capital = _invested_capital(balance)
        nopat = _nopat(income, tax_rate)
        roic = safe_divide(nopat, invested_capital)

        # ── NOPAT decomposition ───────────────────────────────────────────
        ebit = income.get("operating_income", 0)
        gross_profit = revenue - income.get("cost_of_goods_sold", 0)
        opex = ebit - gross_profit  # negative number (expense)

        nopat_margin = safe_divide(nopat, revenue)
        gross_margin = safe_divide(gross_profit, revenue)
        opex_ratio = safe_divide(abs(opex), revenue)
        ebit_margin = safe_divide(ebit, revenue)

        # ── IC Turnover decomposition ──────────────────────────────────────
        ic_turnover = safe_divide(revenue, invested_capital)
        wc = _working_capital(balance)
        fixed_assets = balance.get("total_assets", 0) - balance.get("current_assets", 0)
        wc_turnover = safe_divide(revenue, wc) if wc > 0 else 0
        fa_turnover = safe_divide(revenue, fixed_assets) if fixed_assets > 0 else 0

        # ── Working Capital drivers ────────────────────────────────────────
        ar = balance.get("accounts_receivable", 0)
        inv = balance.get("inventory", 0)
        ap = balance.get("accounts_payable", 0)
        dso = safe_divide(ar, revenue) * 365 if revenue else 0
        dio = safe_divide(inv, income.get("cost_of_goods_sold", revenue)) * 365 if revenue else 0
        dpo = safe_divide(ap, income.get("cost_of_goods_sold", revenue)) * 365 if revenue else 0
        ccc = dso + dio - dpo  # Cash Conversion Cycle

        # ── Capital efficiency ─────────────────────────────────────────────
        capex = abs(self.cash_flow.get("capital_expenditures", self.cash_flow.get("capex", 0)))
        dep = abs(self.cash_flow.get("depreciation", self.cash_flow.get("depreciation_amortization", 0)))
        capex_intensity = safe_divide(capex, revenue)
        reinvestment_rate = safe_divide(nopat - self.cash_flow.get("free_cash_flow", nopat * 0.6), nopat) if nopat else 0

        # ── Implied growth (what ROIC + reinvestment implies) ──────────────
        # g = ROIC × Reinvestment Rate (McKinsey value driver formula)
        implied_growth = roic * reinvestment_rate if reinvestment_rate > 0 else 0

        # ── Run full ratio suite from alirezarezvani ───────────────────────
        ratio_calc = FinancialRatioCalculator({
            "income_statement": income,
            "balance_sheet": balance,
            "cash_flow": self.cash_flow,
            "market_data": self.market,
        })
        ratio_calc.calculate_all()
        ratios = ratio_calc.results

        # ── Benchmarks ────────────────────────────────────────────────────
        bench = self.INDUSTRY_ROIC_BENCHMARKS[self.industry]
        roic_assessment = (
            "Excellent — top-quartile capital efficiency"
            if roic >= bench["high"]
            else "Good — above median"
            if roic >= bench["median"]
            else "Below median — capital deployment needs review"
            if roic >= bench["low"]
            else "Poor — likely destroying shareholder value"
        )

        # ── Build tree ────────────────────────────────────────────────────
        self.tree = {
            "roic": {
                "value": roic,
                "label": "Return on Invested Capital",
                "assessment": roic_assessment,
                "benchmark": bench,
                "children": {
                    "nopat_margin": {
                        "value": nopat_margin,
                        "label": "NOPAT Margin",
                        "formula": "NOPAT / Revenue",
                        "children": {
                            "gross_margin": {
                                "value": gross_margin,
                                "label": "Gross Margin",
                                "formula": "(Revenue - COGS) / Revenue",
                            },
                            "opex_ratio": {
                                "value": opex_ratio,
                                "label": "Operating Expense Ratio",
                                "formula": "OpEx / Revenue",
                            },
                            "ebit_margin": {
                                "value": ebit_margin,
                                "label": "EBIT Margin",
                                "formula": "EBIT / Revenue",
                            },
                            "tax_rate": {
                                "value": tax_rate,
                                "label": "Effective Tax Rate",
                            },
                        },
                    },
                    "ic_turnover": {
                        "value": ic_turnover,
                        "label": "Invested Capital Turnover",
                        "formula": "Revenue / Invested Capital",
                        "children": {
                            "wc_turnover": {
                                "value": wc_turnover,
                                "label": "Working Capital Turnover",
                                "children": {
                                    "dso": {"value": dso, "label": "Days Sales Outstanding", "unit": "days"},
                                    "dio": {"value": dio, "label": "Days Inventory Outstanding", "unit": "days"},
                                    "dpo": {"value": dpo, "label": "Days Payable Outstanding", "unit": "days"},
                                    "ccc": {"value": ccc, "label": "Cash Conversion Cycle", "unit": "days"},
                                },
                            },
                            "fa_turnover": {
                                "value": fa_turnover,
                                "label": "Fixed Asset Turnover",
                                "children": {
                                    "capex_intensity": {
                                        "value": capex_intensity,
                                        "label": "CapEx Intensity",
                                        "formula": "CapEx / Revenue",
                                    },
                                },
                            },
                        },
                    },
                },
            },
            "value_drivers": {
                "invested_capital": invested_capital,
                "nopat": nopat,
                "implied_growth": implied_growth,
                "reinvestment_rate": reinvestment_rate,
                "wacc_spread": None,  # populated externally if WACC provided
            },
            "ratio_suite": ratios,
            "metadata": {
                "industry": self.industry,
                "revenue": revenue,
                "tax_rate_used": tax_rate,
            },
        }

        return self.tree

    def narrative(self) -> list[str]:
        """Generate 3-5 CEO-ready diagnostic bullets from the ROIC tree."""
        if not self.tree:
            self.compute()

        lines = []
        t = self.tree
        roic_val = t["roic"]["value"]
        bench = t["roic"]["benchmark"]
        margin = t["roic"]["children"]["nopat_margin"]["value"]
        ic_turn = t["roic"]["children"]["ic_turnover"]["value"]
        ccc = t["roic"]["children"]["ic_turnover"]["children"]["wc_turnover"]["children"]["ccc"]["value"]
        gross = t["roic"]["children"]["nopat_margin"]["children"]["gross_margin"]["value"]

        lines.append(
            f"ROIC of {roic_val:.1%} is {'above' if roic_val >= bench['median'] else 'below'} "
            f"the industry median of {bench['median']:.1%} — "
            + t["roic"]["assessment"].split("—")[1].strip() + "."
        )

        if margin < 0.08:
            lines.append(
                f"NOPAT margin of {margin:.1%} is the primary drag. "
                f"Gross margin of {gross:.1%} suggests {"pricing pressure or high input costs" if gross < 0.35 else "operating cost inefficiency below the gross line"}."
            )
        else:
            lines.append(f"NOPAT margin of {margin:.1%} is healthy — margin is not the bottleneck.")

        if ic_turn < 1.0:
            lines.append(
                f"Invested capital turnover of {ic_turn:.2f}x indicates capital is not being sweated hard enough. "
                "Releasing trapped capital in working capital or fixed assets would directly improve ROIC."
            )

        if ccc > 60:
            lines.append(
                f"Cash Conversion Cycle of {ccc:.0f} days is elevated. "
                "Reducing DSO or DIO by 10 days each would free meaningful working capital."
            )
        elif ccc < 0:
            lines.append(
                f"Negative CCC of {ccc:.0f} days — the business collects before it pays. "
                "This is a structural competitive advantage (Walmart/Amazon model)."
            )

        implied_g = t["value_drivers"]["implied_growth"]
        if implied_g > 0:
            lines.append(
                f"At current ROIC and reinvestment rate, the business is implying "
                f"{implied_g:.1%} organic growth — "
                + ("consistent with a growth-stage profile." if implied_g > 0.10 else "modest; the business is in harvest mode.")
            )

        return lines


if __name__ == "__main__":
    import json
    if len(sys.argv) < 2:
        print("Usage: roic_calculator.py <financial_data.json> [--industry retail|saas|manufacturing|services]")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        data = json.load(f)

    industry = "default"
    if "--industry" in sys.argv:
        idx = sys.argv.index("--industry")
        if idx + 1 < len(sys.argv):
            industry = sys.argv[idx + 1]

    calc = ROICCalculator(data, industry)
    tree = calc.compute()

    print("\n=== ROIC TREE ===")
    roic = tree["roic"]
    print(f"  ROIC: {roic['value']:.1%}  ({roic['assessment']})")
    print(f"    ├─ NOPAT Margin: {roic['children']['nopat_margin']['value']:.1%}")
    print(f"    │    ├─ Gross Margin: {roic['children']['nopat_margin']['children']['gross_margin']['value']:.1%}")
    print(f"    │    └─ EBIT Margin:  {roic['children']['nopat_margin']['children']['ebit_margin']['value']:.1%}")
    print(f"    └─ IC Turnover:   {roic['children']['ic_turnover']['value']:.2f}x")
    wc_ch = roic['children']['ic_turnover']['children']['wc_turnover']['children']
    print(f"         ├─ DSO: {wc_ch['dso']['value']:.0f}d  DIO: {wc_ch['dio']['value']:.0f}d  DPO: {wc_ch['dpo']['value']:.0f}d")
    print(f"         └─ CCC: {wc_ch['ccc']['value']:.0f} days")

    print("\n=== CEO NARRATIVE ===")
    for bullet in calc.narrative():
        print(f"  • {bullet}")
