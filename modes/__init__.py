"""Pages of the visual calculator, grouped by inventory sector.

To add a calculator: create a file here with a render() function, then add
one line to SECTIONS below (and its English names to i18n.py).
"""

from . import combustion, defra, electricity, electrification, forestry, grid, projects, tools, waste

# section -> [(page title, address, icon, function)]
SECTIONS = {
    "Energía": [
        ("Combustibles", "fuels", ":material/local_gas_station:", combustion.render),
        ("Electricidad", "electricity", ":material/bolt:", electricity.render),
        ("Electrificar un equipo", "electrify", ":material/ev_station:", electrification.render),
        ("Factor de la red", "grid-factor", ":material/electrical_services:", grid.render),
    ],
    "Residuos": [
        ("Rellenos sanitarios", "landfills", ":material/delete:", waste.render),
    ],
    "Uso de la tierra": [
        ("Bosques", "forests", ":material/forest:", forestry.render),
    ],
    "Mitigación": [
        ("Proyecto de mitigación", "mitigation-project", ":material/trending_down:", projects.render),
        ("Curva de abatimiento", "abatement-curve", ":material/bar_chart:", projects.render_macc),
    ],
    "Herramientas": [
        ("Comparar escenarios", "compare", ":material/compare_arrows:", tools.render_compare),
        ("Factores DEFRA 2025", "defra", ":material/travel_explore:", defra.render),
        ("Factores y tablas", "tables", ":material/table:", tools.render_tables),
    ],
}

PLANNED = [
    "Agropecuario",
    "Escenarios y proyección",
]
