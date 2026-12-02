"""Abatement cost of the class example: an electric car instead of a petrol car."""

import pytest

from ghg_toolkit import abatement_costs, capital_recovery_factor, linear_path, yearly_flows

# Class "Análisis económico" (C. Benavides): 13 years, 6 % discount rate
GRID = [0.25, 0.24, 0.23, 0.22, 0.19, 0.18, 0.13, 0.07, 0.05, 0.04, 0.03, 0.03, 0.02]


def class_example():
    n = len(GRID)
    return yearly_flows(
        2026,
        0.06,
        baseline_capex=12_173_606,
        project_capex=26_990_000,
        baseline_opex=[1_627_852] * n,
        project_opex=[731_481] * n,
        baseline_t=[2.36] * n,
        project_t=[1852 * f / 1000 for f in GRID],
    )


def test_present_value_of_costs_matches_class():
    assert class_example()["pv_cost"].sum() == pytest.approx(6_404_990, abs=5)


def test_first_years_match_class_table():
    flows = class_example()
    assert flows.loc[2026, "delta_cost"] == pytest.approx(13_920_023)
    assert flows.loc[2027, "pv_cost"] == pytest.approx(-845_633, abs=1)
    assert flows.loc[2026, "reduction_t"] == pytest.approx(1.90, abs=0.01)


def test_three_abatement_costs():
    result = abatement_costs(class_example(), 0.06)
    assert result["total_reduction_t"] == pytest.approx(27.6, abs=0.1)
    assert result["pv_reduction_t"] == pytest.approx(19.6, abs=0.1)
    # class: 232.188 CLP/t (option 2) and about 326.000 CLP/t (option 3)
    assert result["option_2"] == pytest.approx(232_000, rel=0.01)
    assert result["option_3"] == pytest.approx(326_000, rel=0.01)
    assert result["option_1"] > 0


def test_leakage_and_removals_change_the_reduction():
    flows = yearly_flows(2024, 0.1, 0, 0, [0], [0], [100], [40], leakage_t=[5], removals_t=[2])
    assert flows["reduction_t"].iloc[0] == pytest.approx(57)


def test_no_reduction_gives_no_cost():
    flows = yearly_flows(2024, 0.1, 0, 10, [0, 0], [0, 0], [1, 1], [1, 1])
    assert abatement_costs(flows, 0.1)["option_3"] != abatement_costs(flows, 0.1)["option_3"]  # NaN


def test_helpers():
    assert capital_recovery_factor(0, 10) == pytest.approx(0.1)
    assert capital_recovery_factor(0.06, 13) == pytest.approx(0.06 / (1 - 1.06**-13))
    assert linear_path(0.3, 0.1, 3) == pytest.approx([0.3, 0.2, 0.1])
