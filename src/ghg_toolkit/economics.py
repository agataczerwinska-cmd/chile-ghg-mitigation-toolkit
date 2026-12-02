"""Economic evaluation of a mitigation measure against its baseline.

Follows the method of the course (class "Análisis económico", C. Benavides,
Centro de Energía U. de Chile) and the HuellaChile reduction rules
(NCh-ISO 14064-2): reduction = baseline - project - leakage + removals.

Year 1 is not discounted: discount factor = 1 / (1 + r) ** (t - 1).
"""

from typing import Sequence

import pandas as pd


def discount_factors(n_years: int, rate: float) -> list:
    return [1 / (1 + rate) ** t for t in range(n_years)]


def capital_recovery_factor(rate: float, n_years: int) -> float:
    """Share of an investment paid back each year (annuity) over n years."""
    if rate == 0:
        return 1 / n_years
    return rate / (1 - (1 + rate) ** -n_years)


def yearly_flows(
    first_year: int,
    rate: float,
    baseline_capex: float,
    project_capex: float,
    baseline_opex: Sequence[float],
    project_opex: Sequence[float],
    baseline_t: Sequence[float],
    project_t: Sequence[float],
    leakage_t: Sequence[float] = None,
    removals_t: Sequence[float] = None,
) -> pd.DataFrame:
    """One row per year: extra costs, reductions and their present values.

    Costs are in any currency (the same for every input); emissions in t CO2e.
    Investments are paid in the first year.
    """
    n = len(baseline_t)
    leakage_t = list(leakage_t) if leakage_t is not None else [0.0] * n
    removals_t = list(removals_t) if removals_t is not None else [0.0] * n
    df = pd.DataFrame(
        {
            "baseline_t": list(baseline_t),
            "project_t": list(project_t),
            "leakage_t": leakage_t,
            "removals_t": removals_t,
            "delta_capex": [project_capex - baseline_capex] + [0.0] * (n - 1),
            "delta_opex": [p - b for p, b in zip(project_opex, baseline_opex)],
            "discount": discount_factors(n, rate),
        },
        index=pd.Index(range(first_year, first_year + n), name="year"),
    )
    df["reduction_t"] = df["baseline_t"] - df["project_t"] - df["leakage_t"] + df["removals_t"]
    df["delta_cost"] = df["delta_capex"] + df["delta_opex"]
    df["pv_cost"] = df["delta_cost"] * df["discount"]
    df["pv_reduction_t"] = df["reduction_t"] * df["discount"]
    return df


def abatement_costs(flows: pd.DataFrame, rate: float) -> dict:
    """Cost per tonne avoided, with the three expressions seen in class.

    option_1: annualised investment + average yearly extra operating cost,
              divided by the average yearly reduction
    option_2: present value of extra costs / total (undiscounted) reduction
    option_3: present value of extra costs / present value of reductions
              (recommended: costs and tonnes are discounted alike)
    """
    n = len(flows)
    pv_cost = flows["pv_cost"].sum()
    total = flows["reduction_t"].sum()
    pv_total = flows["pv_reduction_t"].sum()
    annual_capex = flows["delta_capex"].sum() * capital_recovery_factor(rate, n)
    annual_reduction = total / n

    def ratio(a, b):
        return a / b if b > 0 else float("nan")

    return {
        "pv_cost": pv_cost,
        "total_reduction_t": total,
        "pv_reduction_t": pv_total,
        "annualised_capex": annual_capex,
        "option_1": ratio(annual_capex + flows["delta_opex"].mean(), annual_reduction),
        "option_2": ratio(pv_cost, total),
        "option_3": ratio(pv_cost, pv_total),
    }


def linear_path(start: float, end: float, n_years: int) -> list:
    """Values going in a straight line from start (first year) to end (last year)."""
    if n_years == 1:
        return [start]
    return [start + (end - start) * t / (n_years - 1) for t in range(n_years)]
