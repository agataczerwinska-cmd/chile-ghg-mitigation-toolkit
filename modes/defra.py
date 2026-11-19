"""Look up and apply the UK Government (DESNZ/DEFRA) 2025 conversion factors."""

import pandas as pd
import streamlit as st

from ghg_toolkit import load_defra

from .common import header, num_input, number, precise, save_and_download, show_steps
from .i18n import T, lang

SOURCE = "UK Government GHG Conversion Factors for Company Reporting 2025 (DESNZ)"


def _pick(frame: pd.DataFrame, column: str, label: str, key: str) -> pd.DataFrame:
    """Selectbox for one level of the factor hierarchy; skipped when there is only one option."""
    options = [v for v in dict.fromkeys(frame[column].dropna()) if v != ""]
    if not options:
        return frame
    if len(options) == 1:
        return frame[frame[column] == options[0]]
    choice = st.selectbox(label, options, key=key)
    return frame[frame[column] == choice]


def render() -> None:
    header("Factores DEFRA 2025", "Factores del gobierno del Reino Unido para huellas de carbono (Alcances 1, 2 y 3): viajes, flete, materiales, residuos, refrigerantes, hoteles y más.")
    data = load_defra()
    left, right = st.columns([1, 2], gap="large")

    with left:
        st.subheader(T("1. ¿Qué actividad?"))
        uk = st.checkbox(T("Incluir factores propios del Reino Unido (electricidad, calor, agua)"), key="defra_uk", help=T("Dependen de la red eléctrica y los servicios del Reino Unido: no sirven para actividades en Chile."))
        if not uk:
            data = data[~data["uk_specific"]]
        sheets = list(dict.fromkeys(data["sheet"]))
        scope_of = dict(zip(data["sheet"], data["scope"]))

        def sheet_label(s):
            scope = scope_of[s]
            prefix = T("Fuera de alcances") if scope == "Fuera de alcances" else f"{T('Alcance')} {scope}"
            return f"{prefix} · {s}"

        sheet = st.selectbox(T("Hoja de la fuente"), sheets, format_func=sheet_label, index=sheets.index("Business travel- air") if "Business travel- air" in sheets else 0, key=f"defra_sheet_{lang()}")
        rows = data[data["sheet"] == sheet]
        for level in (1, 2, 3):
            names = rows[f"level{level}_name"].dropna()
            label = names.iloc[0] if len(names) else f"Level {level}"
            rows = _pick(rows, f"level{level}", label, f"defra_{sheet}_{level}_{'_'.join(str(v) for v in rows[f'level{level-1}'].head(1)) if level > 1 else ''}")
        rows = _pick(rows, "variant", T("Variante"), f"defra_{sheet}_variant_{rows.index[0]}")
        units = list(dict.fromkeys(rows["unit"]))
        unit = st.selectbox(T("Unidad"), units, key=f"defra_{sheet}_unit_{rows.index[0]}")
        row = rows[rows["unit"] == unit].iloc[0]

        st.subheader(T("2. ¿Cuánto?"))
        quantity = num_input(f"{T('Cantidad')} ({unit})", 0.0, None, 1000.0, key="defra_quantity")
        st.caption(T("Los nombres de las actividades están en inglés, como en la fuente original."))

    factor = float(row["kg_co2e"])
    total = quantity * factor
    path = " · ".join(str(row[c]) for c in ("level1", "level2", "level3", "variant") if isinstance(row[c], str) and row[c])
    steps = pd.DataFrame(
        [
            ("Cantidad", quantity, unit, "dato"),
            ("Factor de emisión", factor, f"kg CO2e/{unit}", f"DEFRA 2025 · {sheet}"),
            ("TOTAL", total, "kg CO2e", "cantidad × factor"),
            ("TOTAL", total / 1000, "t CO2e", "kg CO2e ÷ 1000"),
        ],
        columns=["Paso", "Valor", "Unidad", "Cálculo / fuente"],
    )
    steps.index = range(1, len(steps) + 1)

    with right:
        st.subheader(T("Resultado"))
        a, b = st.columns(2)
        a.metric(T("Total"), f"{number(total)} kg CO2e")
        b.metric(T("Total"), f"{number(total / 1000)} t CO2e")
        st.caption(f"{path} · {precise(factor)} kg CO2e/{unit}")

        scope = str(row["scope"])
        if scope == "Fuera de alcances":
            st.info(T("Emisiones de CO2 biogénico: se informan aparte y no suman al total de la huella."))
        else:
            note = f"{T('Alcance')} {scope}"
            if sheet.startswith("WTT"):
                note += " · " + T("emisiones aguas arriba (extracción, refinación y transporte del combustible)")
            st.caption(note)
        if bool(row["uk_specific"]):
            st.warning(T("Este factor refleja el sistema del Reino Unido. Para Chile usa los factores nacionales."))

        gases = {g: row[f"kg_co2e_{g.lower()}"] for g in ("CO2", "CH4", "N2O")}
        if all(pd.notna(v) for v in gases.values()):
            split = pd.DataFrame(
                {
                    "Gas": list(gases) + [T("Total")],
                    T("En CO2e (kg)"): [number(quantity * float(v)) for v in gases.values()] + [number(total)],
                    T("% del total"): [number(float(v) / factor * 100) if factor else "–" for v in gases.values()] + [number(100)],
                }
            )
            st.dataframe(split, width="stretch", hide_index=True, column_config={c: st.column_config.TextColumn(alignment="right") for c in split.columns[1:]})

        show_steps(steps)
        save_and_download(steps, f"{sheet}: {path}", total, "defra")
        st.caption(f"{SOURCE}. " + T("Contiene información del sector público con licencia Open Government Licence v3.0."))
