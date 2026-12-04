"""
Dashboard de avance de sondajes · Mapeo geológico
SQLite + Streamlit

Ejecutar en local:   streamlit run app.py
"""
from __future__ import annotations

import io
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
BASE = Path(__file__).parent
DB_PATH = BASE / "sondajes.db"
SCHEMA = BASE / "schema.sql"
EJEMPLO = BASE / "datos_ejemplo.sql"

DIAS = [f"dia{i}" for i in range(1, 8)]
ETIQ_DIAS = [f"Día {i}" for i in range(1, 8)]

# Paleta (azul = avance real, gris = meta, semáforo para cumplimiento)
AZUL = "#257de0"
GRIS = "#9aa5b1"
VERDE, AMARILLO, ROJO = "#0aac23", "#fbb315", "#dc3c3d"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]

# Umbrales del semáforo (%)
UMBRAL_OK = 100
UMBRAL_ALERTA = 80

st.set_page_config(page_title="Avance de sondajes", page_icon="⛏️", layout="wide")

st.markdown(
    """
    <style>
      .block-container {padding-top: 3.2rem;}
      .kpi {background:#fff;border:1px solid #e4e7eb;border-radius:12px;padding:14px 18px;
            box-shadow:0 1px 2px rgba(0,0,0,.04);height:100%;}
      .kpi .lbl {font-size:.80rem;color:#616e7c;text-transform:uppercase;letter-spacing:.04em;}
      .kpi .val {font-size:1.75rem;font-weight:700;color:#1f2933;line-height:1.2;margin-top:4px;}
      .kpi .sub {font-size:.85rem;color:#616e7c;margin-top:2px;}
      .titulo {font-size:1.9rem;font-weight:800;color:#1f2933;margin-bottom:0;}
      .subtitulo {color:#616e7c;margin-top:0;}
      h3 {margin-top: .6rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Base de datos
# ---------------------------------------------------------------------------
def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    return con


def leer(sql: str, params: tuple = ()) -> pd.DataFrame:
    with conectar() as con:
        return pd.read_sql_query(sql, con, params=params)


def ejecutar(sql: str, params: tuple = ()) -> None:
    with conectar() as con:
        con.execute(sql, params)
        con.commit()


def cargar_ejemplo() -> None:
    with conectar() as con:
        con.executescript(EJEMPLO.read_text(encoding="utf-8"))
        con.commit()


def semaforo(pct: float | None) -> str:
    if pct is None or pd.isna(pct):
        return ""
    if pct >= UMBRAL_OK:
        return "✅ Cumple"
    if pct >= UMBRAL_ALERTA:
        return "⚠️ Alerta"
    return "🔴 Bajo meta"


def color_pct(v) -> str:
    """Fondo suave + texto oscuro para celdas de % (el color nunca va solo: hay icono/valor)."""
    if v is None or pd.isna(v):
        return ""
    if v >= UMBRAL_OK:
        return "background-color:#d7f5dc;color:#0b5d1e;font-weight:600"
    if v >= UMBRAL_ALERTA:
        return "background-color:#fff1c7;color:#7a5200;font-weight:600"
    return "background-color:#fbd9d9;color:#8a1c1c;font-weight:600"


def kpi(col, etiqueta: str, valor: str, sub: str = "") -> None:
    col.markdown(
        f'<div class="kpi"><div class="lbl">{etiqueta}</div>'
        f'<div class="val">{valor}</div><div class="sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def fmt_m(x: float) -> str:
    return f"{x:,.1f} m".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x: float) -> str:
    return f"{x:,.1f} %".replace(",", "X").replace(".", ",").replace("X", ".")


def layout_grafico(fig: go.Figure, alto: int = 360) -> go.Figure:
    fig.update_layout(
        height=alto,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        font=dict(color="#1f2933"),
        bargap=0.35,
    )
    fig.update_yaxes(gridcolor="#eef0f2", zeroline=False)
    fig.update_xaxes(showgrid=False)
    return fig


# ---------------------------------------------------------------------------
# Encabezado y datos base
# ---------------------------------------------------------------------------
st.markdown('<div class="titulo">⛏️ Control de avance de sondajes</div>', unsafe_allow_html=True)
st.markdown('<p class="subtitulo">Mapeo geológico · control diario y mensual</p>', unsafe_allow_html=True)

meta = leer("SELECT dia, meta_m FROM meta_diaria ORDER BY dia")
meta_semana = float(meta["meta_m"].sum())
semanal = leer("SELECT * FROM v_avance_semanal ORDER BY inicio_pozo DESC, sondaje")

# ---------------------------------------------------------------------------
# Barra lateral: filtros
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Filtros")
    if semanal.empty:
        st.info("Aún no hay sondajes registrados.")
        if st.button("Cargar datos de ejemplo", width="stretch"):
            cargar_ejemplo()
            st.rerun()
        proyectos_sel, sondajes_sel = [], []
        rango = None
    else:
        proyectos = sorted(semanal["proyecto"].unique())
        proyectos_sel = st.multiselect("Proyecto", proyectos, default=proyectos)
        disp = semanal[semanal["proyecto"].isin(proyectos_sel)]
        sondajes = sorted(disp["sondaje"].unique())
        sondajes_sel = st.multiselect("Sondaje", sondajes, default=sondajes)
        fechas = pd.to_datetime(semanal["inicio_pozo"])
        rango = st.date_input(
            "Inicio de pozo entre",
            value=(fechas.min().date(), fechas.max().date()),
            format="DD/MM/YYYY",
        )
    st.divider()
    st.caption("**Semáforo**")
    st.caption(f"✅ Cumple: ≥ {UMBRAL_OK} %")
    st.caption(f"⚠️ Alerta: {UMBRAL_ALERTA}–{UMBRAL_OK - 1} %")
    st.caption(f"🔴 Bajo meta: < {UMBRAL_ALERTA} %")

# Aplicar filtros
filtro = semanal.copy()
if not filtro.empty:
    filtro = filtro[filtro["proyecto"].isin(proyectos_sel) & filtro["sondaje"].isin(sondajes_sel)]
    if isinstance(rango, (tuple, list)) and len(rango) == 2:
        ini = pd.to_datetime(filtro["inicio_pozo"]).dt.date
        filtro = filtro[(ini >= rango[0]) & (ini <= rango[1])]
ids = tuple(filtro["id"].tolist()) or (-1,)
HOY = date.today().isoformat()
# Un día "cuenta" para la meta si ya pasó o si tiene avance (los días futuros no penalizan)
CUENTA = "(fecha <= ? OR avance_m > 0)"
IN_IDS = f"id IN ({','.join('?' * len(ids))})"

tab_diario, tab_mensual, tab_ingreso, tab_meta, tab_export = st.tabs(
    ["📊 Control diario", "📅 Control mensual", "➕ Ingresar / editar", "🎯 Meta diaria", "💾 Exportar y respaldo"]
)

# ---------------------------------------------------------------------------
# 1. CONTROL DIARIO
# ---------------------------------------------------------------------------
with tab_diario:
    if filtro.empty:
        st.info("No hay datos para mostrar. Ingresa un sondaje en **➕ Ingresar / editar** "
                "o carga los datos de ejemplo desde la barra lateral.")
    else:
        total = float(filtro["total_m"].sum())
        meta_total = float(leer(f"SELECT COALESCE(SUM(meta_m),0) m FROM v_avance_diario "
                                f"WHERE {IN_IDS} AND {CUENTA}", (*ids, HOY))["m"][0])
        pct_total = 100 * total / meta_total if meta_total else 0
        activos = int(filtro["fin_pozo"].isna().sum() + (filtro["fin_pozo"] == "").sum())
        valores = filtro[DIAS].astype(float).to_numpy().ravel()
        prom_dia = valores[valores > 0]
        c1, c2, c3, c4 = st.columns(4)
        kpi(c1, "Metros perforados", fmt_m(total), f"de {fmt_m(meta_total)} de meta a la fecha")
        kpi(c2, "Cumplimiento acumulado", fmt_pct(pct_total), semaforo(pct_total))
        kpi(c3, "Sondajes", f"{len(filtro)}", f"{activos} en curso")
        kpi(c4, "Promedio por día", fmt_m(float(prom_dia.mean()) if len(prom_dia) else 0), "días con avance")

        st.write("")
        # --- Tabla de registro + tabla Meta diaria al lado ------------------
        izq, der = st.columns([5, 1.3])
        with izq:
            st.subheader("Registro diario (metros)")
            tabla_m = filtro[["sondaje", "proyecto", "inicio_pozo", "fin_pozo", *DIAS, "total_m"]].copy()
            tabla_m["fin_pozo"] = tabla_m["fin_pozo"].fillna("en curso").replace("", "en curso")
            tabla_m.columns = ["Sondaje", "Proyecto", "Inicio pozo", "Fin pozo", *ETIQ_DIAS, "Total (m)"]
            st.dataframe(
                tabla_m.style.format({c: "{:.1f}" for c in [*ETIQ_DIAS, "Total (m)"]}, na_rep="–"),
                hide_index=True, width="stretch",
            )
        with der:
            st.subheader("Meta diaria")
            tabla_meta = meta.rename(columns={"dia": "Día", "meta_m": "Meta (m)"})
            st.dataframe(tabla_meta.style.format({"Meta (m)": "{:.0f}"}), hide_index=True, width="stretch")
            st.caption(f"Meta semanal: **{meta_semana:.0f} m**")

        # --- Tabla de % de cumplimiento con semáforo -----------------------
        st.subheader("Cumplimiento diario (%)")
        metas = meta.set_index("dia")["meta_m"]
        pct = filtro[["sondaje", "proyecto"]].copy()
        ini_dt = pd.to_datetime(filtro["inicio_pozo"])
        for i, d in enumerate(DIAS, start=1):
            valor = (100 * filtro[d].fillna(0) / metas[i]).round(1)
            futuro = (ini_dt + pd.Timedelta(days=i - 1)).dt.date > date.today()
            pct[ETIQ_DIAS[i - 1]] = valor.where(~(futuro & (filtro[d].fillna(0) == 0)))
        pct["Semana"] = filtro["pct_semana"]
        pct["Estado"] = pct["Semana"].apply(semaforo)
        pct = pct.rename(columns={"sondaje": "Sondaje", "proyecto": "Proyecto"})
        cols_pct = [*ETIQ_DIAS, "Semana"]
        vista = pct.copy()
        for c in cols_pct:  # texto para mostrar; el color se calcula con el valor numérico
            vista[c] = pct[c].map(lambda v: "·" if pd.isna(v) else f"{v:.0f} %")
        st.dataframe(
            vista.style.apply(lambda _: pct[cols_pct].map(color_pct), axis=None, subset=cols_pct),
            hide_index=True, width="stretch",
        )
        st.caption("· = día que aún no llega. % del día = avance real ÷ meta del día. "
                   f"% semana = total de la semana ÷ {meta_semana:.0f} m.")

        # --- Gráficos -----------------------------------------------------
        g1, g2 = st.columns(2)
        with g1:
            st.subheader("Avance vs meta por día")
            diario = leer(
                f"SELECT dia, SUM(avance_m) AS avance, SUM(meta_m) AS meta "
                f"FROM v_avance_diario WHERE {IN_IDS} AND {CUENTA} GROUP BY dia ORDER BY dia",
                (*ids, HOY),
            )
            fig = go.Figure()
            diario = diario.set_index("dia").reindex(range(1, 8)).reset_index()
            fig.add_bar(x=ETIQ_DIAS, y=diario["avance"], name="Avance real", marker_color=AZUL,
                        hovertemplate="%{x}<br>Avance: %{y:.1f} m<extra></extra>")
            fig.add_scatter(x=ETIQ_DIAS, y=diario["meta"], name="Meta", mode="lines+markers",
                            line=dict(color=GRIS, width=2, dash="dash"), marker=dict(size=8),
                            hovertemplate="%{x}<br>Meta: %{y:.0f} m<extra></extra>")
            fig.update_yaxes(title="metros")
            st.plotly_chart(layout_grafico(fig), width="stretch")
        with g2:
            st.subheader("Cumplimiento semanal por sondaje")
            orden = filtro.sort_values("pct_semana")
            colores = [VERDE if v >= UMBRAL_OK else AMARILLO if v >= UMBRAL_ALERTA else ROJO
                       for v in orden["pct_semana"]]
            fig2 = go.Figure(go.Bar(
                y=orden["sondaje"], x=orden["pct_semana"], orientation="h", marker_color=colores,
                text=[f"{v:.0f} %" for v in orden["pct_semana"]], textposition="outside",
                customdata=orden[["proyecto", "total_m"]],
                hovertemplate="%{y} (%{customdata[0]})<br>%{x:.1f} % · %{customdata[1]:.1f} m<extra></extra>",
            ))
            fig2.add_vline(x=100, line_dash="dash", line_color=GRIS,
                           annotation_text="Meta 100 %", annotation_position="top")
            fig2.update_xaxes(title="% sobre meta semanal",
                              range=[0, max(120, float(orden["pct_semana"].max()) * 1.15)])
            st.plotly_chart(layout_grafico(fig2, alto=max(300, 42 * len(orden) + 80)),
                            width="stretch")

# ---------------------------------------------------------------------------
# 2. CONTROL MENSUAL (calculado con SQL desde v_avance_mensual)
# ---------------------------------------------------------------------------
with tab_mensual:
    mensual = leer(
        f"""
        SELECT strftime('%Y-%m', fecha) AS mes, proyecto, sondaje,
               SUM(avance_m) AS avance_m, SUM(meta_m) AS meta_m,
               ROUND(100.0 * SUM(avance_m) / SUM(meta_m), 1) AS pct
        FROM v_avance_diario
        WHERE {IN_IDS} AND {CUENTA}
        GROUP BY mes, proyecto, sondaje
        ORDER BY mes DESC, proyecto, sondaje
        """,
        (*ids, HOY),
    )
    if mensual.empty:
        st.info("No hay datos para mostrar.")
    else:
        meses = sorted(mensual["mes"].unique(), reverse=True)
        nombres = {"01": "Enero", "02": "Febrero", "03": "Marzo", "04": "Abril", "05": "Mayo", "06": "Junio",
                   "07": "Julio", "08": "Agosto", "09": "Septiembre", "10": "Octubre", "11": "Noviembre",
                   "12": "Diciembre"}
        etiqueta_mes = lambda m: f"{nombres[m[5:]]} {m[:4]}"  # noqa: E731
        mes_sel = st.selectbox("Mes", meses, format_func=etiqueta_mes)
        dm = mensual[mensual["mes"] == mes_sel]

        av, mt = float(dm["avance_m"].sum()), float(dm["meta_m"].sum())
        p = 100 * av / mt if mt else 0
        c1, c2, c3, c4 = st.columns(4)
        kpi(c1, "Metros del mes", fmt_m(av), etiqueta_mes(mes_sel))
        kpi(c2, "Meta del mes", fmt_m(mt), "según días perforados")
        kpi(c3, "Cumplimiento", fmt_pct(p), semaforo(p))
        kpi(c4, "Sondajes / proyectos", f"{dm['sondaje'].nunique()} / {dm['proyecto'].nunique()}")

        st.write("")
        a, b = st.columns([1.1, 1])
        with a:
            st.subheader("Resumen por proyecto")
            por_proy = dm.groupby("proyecto", as_index=False)[["avance_m", "meta_m"]].sum()
            por_proy["pct"] = (100 * por_proy["avance_m"] / por_proy["meta_m"]).round(1)
            por_proy["Estado"] = por_proy["pct"].apply(semaforo)
            por_proy.columns = ["Proyecto", "Avance (m)", "Meta (m)", "Cumplimiento", "Estado"]
            st.dataframe(
                por_proy.style.format({"Avance (m)": "{:.1f}", "Meta (m)": "{:.0f}", "Cumplimiento": "{:.1f} %"})
                .map(color_pct, subset=["Cumplimiento"]),
                hide_index=True, width="stretch",
            )
            st.subheader("Detalle por sondaje")
            det = dm[["proyecto", "sondaje", "avance_m", "meta_m", "pct"]].copy()
            det["Estado"] = det["pct"].apply(semaforo)
            det.columns = ["Proyecto", "Sondaje", "Avance (m)", "Meta (m)", "Cumplimiento", "Estado"]
            st.dataframe(
                det.style.format({"Avance (m)": "{:.1f}", "Meta (m)": "{:.0f}", "Cumplimiento": "{:.1f} %"})
                .map(color_pct, subset=["Cumplimiento"]),
                hide_index=True, width="stretch",
            )
        with b:
            st.subheader("Evolución mensual por proyecto")
            evol = mensual.groupby(["mes", "proyecto"], as_index=False)[["avance_m", "meta_m"]].sum()
            todos_proy = sorted(semanal["proyecto"].unique())  # color fijo por proyecto
            fig3 = go.Figure()
            for proy in sorted(evol["proyecto"].unique()):
                d = evol[evol["proyecto"] == proy].sort_values("mes")
                fig3.add_bar(x=[etiqueta_mes(m) for m in d["mes"]], y=d["avance_m"], name=proy,
                             marker_color=SERIES[todos_proy.index(proy) % len(SERIES)],
                             hovertemplate=f"{proy}<br>%{{x}}: %{{y:.1f}} m<extra></extra>")
            meta_mes = evol.groupby("mes", as_index=False)["meta_m"].sum().sort_values("mes")
            fig3.add_scatter(x=[etiqueta_mes(m) for m in meta_mes["mes"]], y=meta_mes["meta_m"],
                             name="Meta total", mode="markers",
                             marker=dict(symbol="line-ew-open", size=60, color="#3e4c59", line=dict(color="#3e4c59", width=3)),
                             hovertemplate="Meta: %{y:.0f} m<extra></extra>")
            fig3.update_layout(barmode="stack")
            fig3.update_yaxes(title="metros")
            st.plotly_chart(layout_grafico(fig3, alto=420), width="stretch")

# ---------------------------------------------------------------------------
# 3. INGRESAR / EDITAR
# ---------------------------------------------------------------------------
with tab_ingreso:
    st.subheader("Nuevo registro")
    st.caption("Un registro = un sondaje en su semana de 7 días. El **Día 1** es la fecha de *inicio de pozo*.")
    with st.form("nuevo", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        sond = c1.text_input("Sondaje *", placeholder="DDH-001")
        proy_existentes = sorted(semanal["proyecto"].unique()) if not semanal.empty else []
        proy = c2.selectbox("Proyecto *", proy_existentes) if proy_existentes else None
        proy_nuevo = c2.text_input("…o escribe un proyecto nuevo", placeholder="Proyecto Norte")
        ini = c3.date_input("Inicio pozo *", value=date.today(), format="DD/MM/YYYY")
        sin_fin = c4.checkbox("Pozo en curso (sin fecha de fin)", value=True)
        fin = c4.date_input("Fin pozo", value=date.today() + timedelta(days=6), format="DD/MM/YYYY")
        st.markdown("**Avance por día (metros)**")
        cols = st.columns(7)
        avances = [cols[i].number_input(f"Día {i + 1}", min_value=0.0, step=0.5, format="%.1f",
                                        help=f"Meta: {meta['meta_m'][i]:.0f} m")
                   for i in range(7)]
        if st.form_submit_button("Guardar registro", type="primary"):
            proyecto_final = (proy_nuevo or "").strip() or (proy or "")
            if not sond.strip() or not proyecto_final:
                st.error("Completa al menos **Sondaje** y **Proyecto**.")
            else:
                ejecutar(
                    "INSERT INTO sondajes (sondaje, proyecto, inicio_pozo, fin_pozo, "
                    "dia1, dia2, dia3, dia4, dia5, dia6, dia7) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (sond.strip(), proyecto_final, ini.isoformat(), None if sin_fin else fin.isoformat(), *avances),
                )
                st.success(f"Registro de {sond} guardado.")
                st.rerun()

    st.divider()
    st.subheader("Editar registros existentes")
    st.caption("Haz doble clic en una celda para cambiarla. Para borrar una fila, selecciónala y presiona "
               "el ícono de papelera. Luego pulsa **Guardar cambios**.")
    crudo = leer("SELECT id, sondaje, proyecto, inicio_pozo, fin_pozo, "
                 "dia1, dia2, dia3, dia4, dia5, dia6, dia7 FROM sondajes ORDER BY inicio_pozo DESC, sondaje")
    crudo["inicio_pozo"] = pd.to_datetime(crudo["inicio_pozo"]).dt.date
    crudo["fin_pozo"] = pd.to_datetime(crudo["fin_pozo"], errors="coerce").dt.date
    editado = st.data_editor(
        crudo,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key="editor",
        column_config={
            "id": None,
            "sondaje": st.column_config.TextColumn("Sondaje", required=True),
            "proyecto": st.column_config.TextColumn("Proyecto", required=True),
            "inicio_pozo": st.column_config.DateColumn("Inicio pozo", format="DD/MM/YYYY", required=True),
            "fin_pozo": st.column_config.DateColumn("Fin pozo", format="DD/MM/YYYY"),
            **{d: st.column_config.NumberColumn(ETIQ_DIAS[i], min_value=0, step=0.5, format="%.1f")
               for i, d in enumerate(DIAS)},
        },
    )
    if st.button("Guardar cambios", type="primary"):
        ed = editado.dropna(subset=["sondaje", "proyecto", "inicio_pozo"]).copy()
        with conectar() as con:
            ids_vivos = [int(i) for i in ed["id"].dropna()]
            if ids_vivos:
                con.execute(f"DELETE FROM sondajes WHERE id NOT IN ({','.join('?' * len(ids_vivos))})", ids_vivos)
            else:
                con.execute("DELETE FROM sondajes")
            for _, r in ed.iterrows():
                vals = (r["sondaje"], r["proyecto"], str(r["inicio_pozo"]),
                        None if pd.isna(r["fin_pozo"]) else str(r["fin_pozo"]),
                        *[0.0 if pd.isna(r[d]) else float(r[d]) for d in DIAS])
                if pd.isna(r["id"]):
                    con.execute("INSERT INTO sondajes (sondaje, proyecto, inicio_pozo, fin_pozo, "
                                "dia1, dia2, dia3, dia4, dia5, dia6, dia7) VALUES (?,?,?,?,?,?,?,?,?,?,?)", vals)
                else:
                    con.execute("UPDATE sondajes SET sondaje=?, proyecto=?, inicio_pozo=?, fin_pozo=?, "
                                "dia1=?, dia2=?, dia3=?, dia4=?, dia5=?, dia6=?, dia7=? WHERE id=?",
                                (*vals, int(r["id"])))
            con.commit()
        st.success("Cambios guardados.")
        st.rerun()

# ---------------------------------------------------------------------------
# 4. META DIARIA
# ---------------------------------------------------------------------------
with tab_meta:
    st.subheader("🎯 Meta diaria")
    st.caption("Metros esperados para cada día de la semana. Si cambia la meta, edítala aquí: "
               "todos los % se recalculan solos.")
    m_ed = st.data_editor(
        meta.rename(columns={"dia": "Día", "meta_m": "Meta (m)"}),
        hide_index=True, disabled=["Día"], key="meta_editor",
        column_config={"Meta (m)": st.column_config.NumberColumn(min_value=1, step=5, format="%.0f")},
    )
    st.metric("Meta semanal", f"{m_ed['Meta (m)'].sum():.0f} m")
    if st.button("Guardar meta"):
        with conectar() as con:
            for _, r in m_ed.iterrows():
                con.execute("UPDATE meta_diaria SET meta_m=? WHERE dia=?", (float(r["Meta (m)"]), int(r["Día"])))
            con.commit()
        st.success("Meta actualizada.")
        st.rerun()

# ---------------------------------------------------------------------------
# 5. EXPORTAR Y RESPALDO
# ---------------------------------------------------------------------------
with tab_export:
    st.subheader("Exportar a Excel")
    st.caption("Incluye: registro, control diario (largo), control semanal, control mensual y meta diaria.")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        leer("SELECT * FROM sondajes").to_excel(xw, sheet_name="Registro", index=False)
        leer("SELECT * FROM v_avance_diario ORDER BY fecha, sondaje").to_excel(xw, sheet_name="Control diario", index=False)
        leer("SELECT * FROM v_avance_semanal").to_excel(xw, sheet_name="Control semanal", index=False)
        leer("SELECT * FROM v_avance_mensual ORDER BY mes, proyecto, sondaje").to_excel(
            xw, sheet_name="Control mensual", index=False)
        meta.to_excel(xw, sheet_name="Meta diaria", index=False)
    st.download_button("⬇️ Descargar Excel", buf.getvalue(), file_name=f"avance_sondajes_{date.today()}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       type="primary")

    st.divider()
    st.subheader("Respaldo de la base de datos")
    st.caption("En Streamlit Cloud la base se borra cuando la app se reinicia. "
               "**Descarga el respaldo al terminar cada jornada** y súbelo si ves la app vacía.")
    c1, c2 = st.columns(2)
    with c1:
        if DB_PATH.exists():
            st.download_button("⬇️ Descargar respaldo (.db)", DB_PATH.read_bytes(),
                               file_name=f"sondajes_respaldo_{date.today()}.db",
                               mime="application/octet-stream")
    with c2:
        subido = st.file_uploader("Restaurar desde un respaldo (.db)", type=["db", "sqlite"])
        if subido is not None and st.button("Restaurar (reemplaza los datos actuales)"):
            datos = subido.getvalue()
            if not datos.startswith(b"SQLite format 3"):
                st.error("El archivo no es una base SQLite válida.")
            else:
                DB_PATH.write_bytes(datos)
                st.success("Respaldo restaurado.")
                st.rerun()
