"""Mitigation projects: reductions against a baseline, cost per tonne and abatement curve.

Method from the course: reductions follow HuellaChile (NCh-ISO 14064-2),
costs follow the class "Análisis económico" (C. Benavides).
"""

import altair as alt
import pandas as pd
import streamlit as st

from ghg_toolkit import (
    abatement_costs,
    breakdown_from_quantity,
    linear_path,
    load_emission_factors,
    load_fuel_properties,
    total_of,
    units_for,
    yearly_flows,
)

from .combustion import SECTORS, UNIT_NAMES
from .common import ef_note, grid_selector, header, num_input, number
from .i18n import T, lang

FUEL = "Combustible"
ELECTRICITY = "Electricidad"
OWN = "Escribir las emisiones (t CO2e/año)"
CONSTANT = "Igual todos los años"
LINEAR = "Baja de forma lineal"

DEFAULTS = {
    "base": {"source": FUEL, "capex": 12_173_606.0, "quantity": 1007.0, "price": 1617.0, "kwh": 1852.0, "own": 2.36},
    "project": {"source": ELECTRICITY, "capex": 26_990_000.0, "quantity": 1007.0, "price": 395.0, "kwh": 1852.0, "own": 0.5},
}


def _scenario(key: str, currency: str) -> dict:
    """Inputs of one scenario (baseline or measure): investment, energy, other costs."""
    d = DEFAULTS[key]
    capex = num_input(T("Inversión inicial"), value=d["capex"], key=f"pr_{key}_capex", help=T("Precio de compra o costo de construcción, pagado el primer año."))
    sources = [FUEL, ELECTRICITY, OWN]
    source = st.radio(T("Energía que usa"), sources, index=sources.index(d["source"]), format_func=T, horizontal=True, key=f"pr_{key}_source_{lang()}")
    out = {"capex": capex, "source": source}
    if source == FUEL:
        factors = load_emission_factors()
        fuels = load_fuel_properties()
        sectors = [s for s in SECTORS if s in set(factors["ipcc_category"])]
        sector = st.selectbox(T("Sector"), sectors, index=sectors.index("1A3b"), format_func=lambda c: f"{T(SECTORS[c])} ({c})", key=f"pr_{key}_sector_{lang()}")
        options = factors[factors["ipcc_category"] == sector]
        ids = list(options.index)
        factor_id = st.selectbox(
            T("Equipo o vehículo"),
            ids,
            index=ids.index("1A3b_gasolina_moderno") if "1A3b_gasolina_moderno" in ids else 0,
            format_func=lambda i: f"{T(options.loc[i, 'example'])} · {T(fuels.loc[options.loc[i, 'fuel'], 'name'])}",
            key=f"pr_{key}_equipment_{sector}_{lang()}",
        )
        st.caption(ef_note(factor_id))
        unit = st.selectbox(T("Unidad"), units_for(factor_id), format_func=lambda u: T(UNIT_NAMES[u]), key=f"pr_{key}_unit_{factor_id}_{lang()}")
        quantity = num_input(f"{T('Combustible al año')} ({unit})", value=d["quantity"], key=f"pr_{key}_quantity")
        price = num_input(f"{T('Precio del combustible')} ({currency}/{unit})", value=d["price"], key=f"pr_{key}_price")
        out["t_per_year"] = total_of(breakdown_from_quantity(quantity, unit, factor_id), "t CO2e")
        out["energy_cost"] = quantity * price
        out["label"] = f"{number(quantity)} {unit} · {number(out['t_per_year'])} t CO2e/{T('año')}"
    elif source == ELECTRICITY:
        kwh = num_input(T("Electricidad al año (kWh)"), value=d["kwh"], key=f"pr_{key}_kwh")
        price = num_input(f"{T('Precio de la electricidad')} ({currency}/kWh)", value=d["price"], key=f"pr_{key}_price_kwh")
        out["kwh"] = kwh
        out["energy_cost"] = kwh * price
        out["label"] = f"{number(kwh)} kWh"
    else:
        out["t_per_year"] = num_input(T("Emisiones al año (t CO2e)"), value=d["own"], key=f"pr_{key}_own")
        out["energy_cost"] = 0.0
        out["label"] = f"{number(out['t_per_year'])} t CO2e/{T('año')}"
    out["other"] = num_input(T("Otros costos de operación al año (mantención, etc.)"), value=0.0, key=f"pr_{key}_other")
    return out


def _money(value: float) -> str:
    """Whole currency units: 6.404.990 rather than 6.404.990,15."""
    text = f"{value:,.0f}"
    return text if lang() == "en" else text.replace(",", ".")


def _grid_path(years: list) -> list:
    """Grid factor for each year: constant, a straight line, or typed year by year."""
    st.subheader(T("4. Factor de la red por año"))
    start, _ = grid_selector("projects")
    shape = st.radio(T("En el tiempo"), [CONSTANT, LINEAR], index=1, format_func=T, horizontal=True, key=f"pr_grid_shape_{lang()}")
    path = [start] * len(years)
    if shape == LINEAR:
        end = num_input(f"{T('Factor en el último año')} ({years[-1]}, kg CO2e/kWh)", value=0.05, key="pr_grid_end", help=T("La red chilena baja su factor a medida que cierran las centrales a carbón."))
        path = linear_path(start, end, len(years))
    with st.expander(T("Ver o cambiar el factor de cada año")):
        col = T("Factor (kg CO2e/kWh)")
        table = pd.DataFrame({T("Año"): [str(y) for y in years], col: path})
        edited = st.data_editor(
            table,
            hide_index=True,
            disabled=[T("Año")],
            width="stretch",
            column_config={col: st.column_config.NumberColumn(min_value=0.0, format="%.3f")},
            key=f"pr_grid_table_{years[0]}_{len(years)}_{start}_{shape}_{path[-1]}_{lang()}",
        )
        path = [float(v) for v in edited[col]]
    return path


def _emissions(scenario: dict, grid: list, n: int) -> list:
    if scenario["source"] == ELECTRICITY:
        return [scenario["kwh"] * f / 1000 for f in grid]
    return [scenario["t_per_year"]] * n


def _emissions_chart(flows: pd.DataFrame) -> alt.Chart:
    """Baseline as a strong neutral line, the measure in colour, the gap shaded as the reduction."""
    dark = getattr(st.context.theme, "type", None) == "dark"
    baseline_colour = "#ffffff" if dark else "#000000"
    measure_colour = "#2e9e5b"
    base_name, measure_name, gap_name = T("Línea base"), T("Medida de mitigación"), T("Reducción de emisiones")
    data = pd.DataFrame(
        {
            "year": [str(y) for y in flows.index],
            "baseline": flows["baseline_t"].values,
            "project": flows["project_t"].values,
        }
    )
    top = max(data["baseline"].max(), data["project"].max(), 0) / 0.75 or 1
    colours = alt.Scale(domain=[base_name, measure_name, gap_name], range=[baseline_colour, measure_colour, "#8fd9a8"])
    legend = alt.Legend(title=None, orient="bottom", symbolType="square", symbolSize=150, symbolOpacity=1, labelFontSize=13)
    x = alt.X("year:O", title=T("Año"), axis=alt.Axis(labelAngle=0))
    y_scale = alt.Scale(domain=[0, top], nice=False)
    gap = (
        alt.Chart(data)
        .transform_calculate(series=f"'{gap_name}'")
        .mark_area(opacity=0.35)
        .encode(x=x, y=alt.Y("project:Q", scale=y_scale, title="t CO2e"), y2="baseline:Q", color=alt.Color("series:N", scale=colours, legend=legend))
    )
    long = data.melt("year", ["baseline", "project"], var_name="key", value_name="t")
    long["series"] = long["key"].map({"baseline": base_name, "project": measure_name})
    lines = (
        alt.Chart(long)
        .mark_line(strokeWidth=3, point=alt.OverlayMarkDef(size=45, filled=True))
        .encode(
            x=x,
            y=alt.Y("t:Q", scale=y_scale, title="t CO2e"),
            color=alt.Color("series:N", scale=colours, legend=legend),
            tooltip=[alt.Tooltip("year:O", title=T("Año")), alt.Tooltip("series:N", title=" "), alt.Tooltip("t:Q", title="t CO2e", format=",.2f")],
        )
    )
    return (gap + lines).properties(height=360)


def render() -> None:
    header(
        "Proyecto de mitigación",
        "Compara una medida con su línea base: reducción de emisiones año a año y costo por tonelada evitada (costo de abatimiento).",
    )
    st.subheader(T("1. Evaluación"))
    a, b, c = st.columns([2, 1, 1])
    name = a.text_input(T("Nombre de la medida"), value=T("Auto eléctrico en vez de auto a gasolina"), key=f"pr_name_{lang()}")
    first_year = int(b.number_input(T("Primer año"), 1990, 2100, 2026, step=1, format="%d", key="pr_first"))
    n_years = int(c.number_input(T("Años de evaluación"), 1, 60, 13, step=1, format="%d", key="pr_years", help=T("Vida útil u horizonte de evaluación.")))
    a, b, c, d = st.columns(4)
    with a:
        rate = num_input(T("Tasa de descuento (%)"), 0.0, 100.0, 6.0, key="pr_rate", help=T("Cuánto menos vale el dinero (y cada tonelada evitada) en el futuro que hoy. Los valores de cada año se dividen por (1 + tasa) elevado al número de años desde el primero. Una tasa más alta da menos peso a los ahorros futuros.")) / 100
    with b:
        currency = st.radio(T("Moneda de los costos"), ["CLP", "US$"], horizontal=True, key="pr_currency")
    with c:
        fx = num_input(T("Tipo de cambio (CLP por US$)"), 0.01, None, 993.0, key="pr_fx")
    with d:
        n_units = num_input(T("Número de equipos o vehículos iguales"), 1.0, None, 1.0, key="pr_units", help=T("Los datos de abajo son por unidad; costos y emisiones se multiplican por este número."))

    st.subheader(T("2. Línea base (sin el proyecto)"))
    st.caption(T("Lo que pasaría sin la medida, por ejemplo comprar un auto a gasolina."))
    base = _scenario("base", currency)

    st.subheader(T("3. Medida de mitigación (con el proyecto)"))
    st.caption(T("Lo que se hace en su lugar, por ejemplo comprar un auto eléctrico."))
    project = _scenario("project", currency)

    years = list(range(first_year, first_year + n_years))
    uses_grid = ELECTRICITY in (base["source"], project["source"])
    grid = _grid_path(years) if uses_grid else [0.0] * n_years

    st.subheader(T("5. Otros datos") if uses_grid else T("4. Otros datos"))
    carbon_price = num_input(T("Precio del carbono para comparar (US$/t CO2e)"), value=5.0, key="pr_carbon_price", help=T("Impuesto verde de Chile: 5 US$/t CO2."))
    with st.expander(T("Fugas y remociones (HuellaChile)")):
        leakage = num_input(T("Fugas al año (t CO2e)"), value=0.0, key="pr_leakage", help=T("Emisiones que el proyecto causa fuera de su límite."))
        removals = num_input(T("Remociones al año (t CO2e)"), value=0.0, key="pr_removals", help=T("CO2 que el proyecto captura, por ejemplo con árboles."))

    flows = yearly_flows(
        first_year,
        rate,
        base["capex"] * n_units,
        project["capex"] * n_units,
        [(base["energy_cost"] + base["other"]) * n_units] * n_years,
        [(project["energy_cost"] + project["other"]) * n_units] * n_years,
        [e * n_units for e in _emissions(base, grid, n_years)],
        [e * n_units for e in _emissions(project, grid, n_years)],
        [leakage] * n_years,
        [removals] * n_years,
    )
    costs = abatement_costs(flows, rate)
    to_usd = 1 / fx if currency == "CLP" else 1.0
    to_clp = 1.0 if currency == "CLP" else fx

    st.divider()
    with st.container():
        st.header(T("Resultado"))
        a, b, c = st.columns(3)
        a.metric(T("Reducción total"), f"{number(costs['total_reduction_t'])} t CO2e")
        b.metric(T("Costo de abatimiento"), "–" if costs["option_3"] != costs["option_3"] else f"{number(costs['option_3'] * to_usd)} US$/t")
        c.metric(T("Costo adicional (valor presente)"), f"{_money(costs['pv_cost'])} {currency}")
        if costs["total_reduction_t"] <= 0:
            st.warning(T("La medida no reduce emisiones frente a la línea base, así que no tiene costo de abatimiento."))

        st.altair_chart(_emissions_chart(flows), use_container_width=True)

        st.subheader(T("Costo de abatimiento"))
        options = [
            ("1", T("Inversión anualizada + costo de operación adicional, ÷ reducción anual"), costs["option_1"]),
            ("2", T("Valor presente de costos ÷ reducción total (sin descontar)"), costs["option_2"]),
            ("3", T("Valor presente de costos ÷ valor presente de reducciones"), costs["option_3"]),
        ]
        table = pd.DataFrame(
            [
                {
                    T("Opción"): o,
                    T("Cálculo"): text,
                    "CLP/t CO2e": "–" if v != v else _money(v * to_clp),
                    "US$/t CO2e": "–" if v != v else number(v * to_usd),
                }
                for o, text, v in options
            ]
        )
        st.dataframe(table, hide_index=True, width="stretch", column_config={c: st.column_config.TextColumn(alignment="right") for c in ("CLP/t CO2e", "US$/t CO2e")})
        st.caption(
            T("La opción 3 es la que tiene más fundamento: costos y toneladas se descuentan igual. Un costo negativo significa que la medida ahorra dinero además de reducir emisiones.")
            + f" {T('Valor presente de reducciones')}: {number(costs['pv_reduction_t'])} t CO2e."
        )
        usd_per_t = costs["option_3"] * to_usd
        if usd_per_t == usd_per_t:
            if usd_per_t <= carbon_price:
                st.success(T("Cuesta menos que el precio del carbono: con ese impuesto, conviene hacer la medida."))
            else:
                st.info(T("Cuesta más que el precio del carbono: el impuesto solo no basta para que convenga.") + f" ({number(usd_per_t)} > {number(carbon_price)} US$/t)")
        tax = flows["baseline_t"].iloc[0] * carbon_price
        st.caption(f"{T('Con ese precio, la línea base pagaría')} {number(tax)} US$ {T('el primer año')} ({number(flows['baseline_t'].iloc[0])} t × {number(carbon_price)} US$/t).")

        st.subheader(T("Año a año"))
        rows = {
            f"Δ {T('Inversión')} ({currency})": flows["delta_capex"],
            f"Δ {T('Costo de operación')} ({currency})": flows["delta_opex"],
            T("Factor de descuento"): flows["discount"],
            f"{T('Valor presente de costos')} ({currency})": flows["pv_cost"],
            f"{T('Emisiones línea base')} (t CO2e)": flows["baseline_t"],
            f"{T('Emisiones del proyecto')} (t CO2e)": flows["project_t"],
            f"{T('Reducción de emisiones')} (t CO2e)": flows["reduction_t"],
            f"{T('Valor presente de reducciones')} (t CO2e)": flows["pv_reduction_t"],
        }
        if uses_grid:
            rows = {f"{T('Factor de la red')} (kg CO2e/kWh)": pd.Series(grid, index=flows.index), **rows}
        if leakage or removals:
            rows[f"{T('Fugas')} (t CO2e)"] = flows["leakage_t"]
            rows[f"{T('Remociones')} (t CO2e)"] = flows["removals_t"]
        year_table = pd.DataFrame(rows).T
        year_table.columns = [str(y) for y in years]
        money_rows = {k for k in rows if f"({currency})" in k}
        shown = year_table.apply(lambda row: row.map(_money if row.name in money_rows else number), axis=1)
        st.dataframe(shown, width="stretch", column_config={c: st.column_config.TextColumn(alignment="right") for c in shown.columns})

        st.subheader(T("Tabla de reducción (formato HuellaChile)"))
        report_year = st.selectbox(T("Año del reporte"), years, key=f"pr_report_year_{first_year}_{n_years}")
        r = flows.loc[report_year]
        huella = pd.DataFrame(
            [
                {
                    T("Acción de reducción"): name,
                    f"{T('Línea base')} (t CO2e)": number(r["baseline_t"]),
                    f"{T('Proyecto')} (t CO2e)": number(r["project_t"]),
                    f"{T('Fuga')} (t CO2e)": number(r["leakage_t"]),
                    f"{T('Remociones')} (t CO2e)": number(r["removals_t"]),
                    f"{T('Reducción')} (t CO2e)": number(r["reduction_t"]),
                }
            ]
        )
        st.dataframe(huella, hide_index=True, width="stretch")
        st.caption(T("Reducción = línea base − proyecto − fugas + remociones (NCh-ISO 14064-2)."))

        save, download = st.columns(2)
        if save.button(T("Añadir a la curva de abatimiento"), type="primary", disabled=usd_per_t != usd_per_t):
            st.session_state.setdefault("macc", {})[name] = {"reduction": costs["total_reduction_t"], "cost": usd_per_t}
            st.toast(f"{T('Guardado')}: {name}")
        export = year_table.copy()
        export.index.name = T("Concepto")
        download.download_button(
            T("Descargar tabla (CSV para Excel)"),
            export.to_csv().encode("utf-8-sig"),
            file_name="proyecto_mitigacion.csv" if lang() == "es" else "mitigation_project.csv",
            mime="text/csv",
        )


def render_macc() -> None:
    header(
        "Curva de abatimiento",
        "Ordena las medidas de la más barata a la más cara por tonelada. El ancho de cada barra es cuánto reduce.",
    )
    saved = st.session_state.get("macc", {})
    measure, reduction, cost = T("Medida"), T("Reducción total (t CO2e)"), T("Costo (US$/t CO2e)")
    seed = pd.DataFrame(
        {measure: list(saved), reduction: [v["reduction"] for v in saved.values()], cost: [v["cost"] for v in saved.values()]}
    ).astype({measure: str, reduction: float, cost: float})
    st.caption(T("Las medidas llegan desde «Proyecto de mitigación» con «Añadir a la curva de abatimiento». También puedes escribir medidas aquí, por ejemplo las de un plan sectorial."))
    table = st.data_editor(
        seed,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={reduction: st.column_config.NumberColumn(format="localized"), cost: st.column_config.NumberColumn(format="localized")},
        key=f"macc_editor_{len(saved)}_{lang()}",
    )
    table = table.dropna()
    table = table[table[reduction] > 0]
    if table.empty:
        st.info(T("Todavía no hay medidas. Calcula una en «Proyecto de mitigación» y pulsa «Añadir a la curva de abatimiento»."))
        return
    carbon_price = num_input(T("Precio del carbono (US$/t CO2e)"), value=5.0, key="macc_price")

    table = table.sort_values(cost).reset_index(drop=True)
    table["end"] = table[reduction].cumsum()
    table["start"] = table["end"] - table[reduction]
    table["below"] = table[cost] <= carbon_price
    table["mid"] = (table["start"] + table["end"]) / 2
    bars = (
        alt.Chart(table)
        .mark_rect(stroke="white", strokeWidth=1)
        .encode(
            x=alt.X("start:Q", title=T("Reducción acumulada (t CO2e)")),
            x2="end:Q",
            y=alt.Y(f"{cost}:Q", title="US$/t CO2e"),
            y2=alt.datum(0),
            color=alt.Color(
                "below:N",
                scale=alt.Scale(domain=[True, False], range=["#2e7d32", "#9e9e9e"]),
                legend=alt.Legend(title=None, orient="bottom", labelLimit=400, labelExpr=f"datum.value ? '{T('Conviene con ese precio')}' : '{T('Más cara que el precio')}'"),
            ),
            tooltip=[measure, alt.Tooltip(f"{reduction}:Q", format=",.1f"), alt.Tooltip(f"{cost}:Q", format=",.1f")],
        )
    )
    labels = (
        alt.Chart(table)
        .mark_text(dy=-8, fontSize=12)
        .encode(x="mid:Q", y=alt.Y(f"{cost}:Q"), text=f"{measure}:N")
    )
    price_line = alt.Chart(pd.DataFrame({"p": [carbon_price]})).mark_rule(strokeDash=[6, 4], color="#c62828").encode(y="p:Q")
    st.altair_chart((bars + labels + price_line).properties(height=380), use_container_width=True)
    cheap = table[table["below"]]
    st.caption(
        f"{T('Con un precio de')} {number(carbon_price)} US$/t, {len(cheap)} {T('de')} {len(table)} {T('medidas convienen y reducen')} "
        f"{number(cheap[reduction].sum())} t CO2e {T('de')} {number(table[reduction].sum())}. "
        + T("Las barras bajo cero ahorran dinero además de reducir emisiones.")
    )
