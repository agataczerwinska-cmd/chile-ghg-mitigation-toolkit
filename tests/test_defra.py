"""DEFRA 2025 table: structure and spot checks against the original workbook."""

import pytest

from ghg_toolkit import load_defra


def factor(**where):
    data = load_defra()
    for column, value in where.items():
        data = data[data[column] == value]
    assert len(data) == 1, where
    return data.iloc[0]


def test_spot_checks():
    assert factor(sheet="Fuels", level2="Natural gas", unit="cubic metres")["kg_co2e"] == pytest.approx(2.06672)
    flight = factor(sheet="Business travel- air", level2="Long-haul, to/from UK", level3="Economy class", variant="With RF")
    assert flight["kg_co2e"] == pytest.approx(0.11704)
    assert factor(sheet="Hotel stay", level2="Chile")["kg_co2e"] == pytest.approx(27.6)
    assert factor(sheet="Refrigerant & other", level2="HFC-134a", variant="Emissions including only Kyoto products")["kg_co2e"] == 1300


def test_no_duplicate_factors_and_every_row_has_a_scope():
    data = load_defra()
    key = ["sheet", "level1", "level2", "level3", "variant", "unit"]
    assert not data.duplicated(subset=key).any()
    assert data["scope"].notna().all()
    assert data["level1"].notna().all()


def test_gas_split_adds_up():
    data = load_defra().dropna(subset=["kg_co2e_co2", "kg_co2e_ch4", "kg_co2e_n2o"])
    gases = data["kg_co2e_co2"] + data["kg_co2e_ch4"] + data["kg_co2e_n2o"]
    # DEFRA rounds each factor, so allow a small relative difference
    assert ((gases - data["kg_co2e"]).abs() <= data["kg_co2e"].abs() * 0.02 + 1e-4).mean() > 0.98
