"""
visualization.py — Capa de presentación gráfica del proyecto.

Este módulo agrupa todo lo relacionado con la visualización del
resultado: el mapa interactivo Folium y los gráficos Plotly (polar,
serie temporal, componentes del campo).

Decisión arquitectónica: NO se usa matplotlib en ningún punto del
proyecto. Todo lo gráfico va por Plotly (mejor integración con
Streamlit, interactividad nativa, soporte de doble eje Y) y Folium
(mapas geográficos con tiles XYZ).

Cada función pública recibe el dict plano producido por
`analizar_linea_nazca()` o el DataFrame producido por
`calcular_serie_temporal()`. No tiene dependencia con utils.py ni
con el resto del proyecto — eso facilita testearla aislada.
"""

# -------------------- Imports estándar --------------------
import math

# -------------------- Imports de terceros --------------------
import folium
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# -------------------- Imports locales --------------------
from constants import (
    ANIO_MAX_HISTORICO,
    ANIO_MIN_HISTORICO,
    ANIO_MIN_IGRF_OFICIAL,
    BANDAS_SCORE,
    COLOR_CAMPO,
    COLOR_GRID,
    COLOR_LINEA,
    COLOR_PRIMARIO,
    COLOR_TEXTO,
    SCORE_CHART_X_MAX,
)


# =====================================================================
# CONSTANTE — Longitud visual de los vectores dibujados en el mapa
# =====================================================================
# Los vectores (línea + norte magnético) se extienden este número de
# metros en ambos sentidos desde el punto medio. 500 m es suficiente
# para ser visible al zoom 16 sin invadir media pantalla.
LONGITUD_VECTOR_MAPA_M: float = 500.0

# Radio terrestre medio usado para proyectar vectores en lat/lon.
# Misma constante que NASA / WGS-84 mean Earth radius.
_RADIO_TERRESTRE_M: float = 6_371_008.8


# =====================================================================
# Sub-bloque 1 — Helpers de proyección
# =====================================================================

def _proyectar_punto(
    lat: float, lon: float, azimut_deg: float, distancia_m: float
) -> tuple[float, float]:
    """Calcula el punto destino dado origen, rumbo y distancia.

    Fórmula esférica clásica ("destination point given distance and
    bearing", a veces llamada Haversine inverso). Suficientemente
    precisa para los 500 m que usamos en el mapa: el error vs un
    cálculo elipsoidal verdadero es de centímetros.

    Args:
        lat, lon: origen en grados decimales.
        azimut_deg: rumbo en grados (0° = norte, sentido horario).
        distancia_m: distancia a proyectar, en metros.

    Returns:
        Tupla (lat_destino, lon_destino) en grados decimales.
    """
    # Convertimos a radianes y a distancia angular.
    phi1 = math.radians(lat)
    lam1 = math.radians(lon)
    theta = math.radians(azimut_deg)
    delta = distancia_m / _RADIO_TERRESTRE_M

    sin_phi1, cos_phi1 = math.sin(phi1), math.cos(phi1)
    sin_delta, cos_delta = math.sin(delta), math.cos(delta)

    # Latitud destino.
    sin_phi2 = sin_phi1 * cos_delta + cos_phi1 * sin_delta * math.cos(theta)
    phi2 = math.asin(sin_phi2)

    # Longitud destino.
    y = math.sin(theta) * sin_delta * cos_phi1
    x = cos_delta - sin_phi1 * sin_phi2
    lam2 = lam1 + math.atan2(y, x)

    # Normalizamos lon a (-180, 180].
    lat_destino = math.degrees(phi2)
    lon_destino = ((math.degrees(lam2) + 540.0) % 360.0) - 180.0
    return lat_destino, lon_destino


# =====================================================================
# Sub-bloque 2 — Mapa Folium
# =====================================================================

def crear_mapa_nazca(resultado: dict, nombre_linea: str = "") -> folium.Map:
    """Construye un mapa Folium con la línea y los vectores derivados.

    Capas dibujadas:
        a) Tile satelital Esri WorldImagery (alta resolución).
        b) Polyline rojo sólido: la línea geométrica entre P1 y P2.
        c) CircleMarker verde: punto 1 (inicio).
        d) CircleMarker naranja: punto 2 (fin).
        e) CircleMarker azul: punto medio (con tooltip de D, I, F).
        f) Polyline rojo discontinuo: línea extendida (mismo azimut).
        g) Polyline azul discontinuo: dirección del NORTE MAGNÉTICO
           (azimut = D, declinación).
        h) Leyenda HTML flotante en esquina inferior derecha.

    Args:
        resultado:    dict plano producido por analizar_linea_nazca().
        nombre_linea: nombre opcional para mostrar en tooltips/leyenda.

    Returns:
        folium.Map listo para `st_folium()`.
    """
    lat_m = resultado["lat_medio"]
    lon_m = resultado["lon_medio"]
    azimut = resultado["azimut_linea"]
    D = resultado["D"]

    # ---- Mapa base con tile Esri WorldImagery ----
    # Importante: con tile personalizado HAY QUE pasar el `attr=` para
    # cumplir con el ToS de Esri y evitar el error de folium.
    mapa = folium.Map(
        location=[lat_m, lon_m],
        zoom_start=16,
        control_scale=True,
        tiles=None,
    )
    folium.TileLayer(
        tiles=(
            "https://server.arcgisonline.com/ArcGIS/rest/services/"
            "World_Imagery/MapServer/tile/{z}/{y}/{x}"
        ),
        attr="Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS",
        name="Esri WorldImagery",
        overlay=False,
        control=True,
    ).add_to(mapa)

    titulo_linea = nombre_linea or "Línea analizada"

    # ---- (b) Polyline rojo sólido entre los dos extremos ----
    folium.PolyLine(
        locations=[
            (resultado["lat1"], resultado["lon1"]),
            (resultado["lat2"], resultado["lon2"]),
        ],
        color="#E63946",
        weight=4,
        opacity=0.95,
        tooltip=(
            f"{titulo_linea} — azimut {azimut:.2f}°, "
            f"distancia {resultado['distancia_m']:.1f} m"
        ),
    ).add_to(mapa)

    # ---- (c) Punto 1 (verde) ----
    folium.CircleMarker(
        location=(resultado["lat1"], resultado["lon1"]),
        radius=6, color="#2A9D8F", fill=True, fill_opacity=0.95,
        tooltip="Punto 1 (inicio)",
    ).add_to(mapa)

    # ---- (d) Punto 2 (naranja) ----
    folium.CircleMarker(
        location=(resultado["lat2"], resultado["lon2"]),
        radius=6, color="#E76F51", fill=True, fill_opacity=0.95,
        tooltip="Punto 2 (fin)",
    ).add_to(mapa)

    # ---- (e) Punto medio (azul, con tooltip de los valores del campo) ----
    folium.CircleMarker(
        location=(lat_m, lon_m),
        radius=7, color="#264653", fill=True, fill_opacity=0.95,
        tooltip=(
            f"Punto medio<br>"
            f"D = {D:+.3f}°<br>"
            f"I = {resultado['I']:+.3f}°<br>"
            f"F = {resultado['F']:.0f} nT"
        ),
    ).add_to(mapa)

    # ---- (f) Línea geométrica extendida (rojo discontinuo, ±500 m) ----
    p_linea_ini = _proyectar_punto(lat_m, lon_m, azimut + 180.0, LONGITUD_VECTOR_MAPA_M)
    p_linea_fin = _proyectar_punto(lat_m, lon_m, azimut, LONGITUD_VECTOR_MAPA_M)
    folium.PolyLine(
        locations=[p_linea_ini, p_linea_fin],
        color="#E63946", weight=2, opacity=0.85,
        dash_array="6, 6",
        tooltip=f"Dirección de la línea — azimut {azimut:.2f}°",
    ).add_to(mapa)

    # ---- (g) Norte magnético (azul discontinuo, azimut = D) ----
    # D es la declinación magnética. Un vector que apunte al norte
    # magnético tiene azimut geográfico = D (positivo este).
    p_mag_ini = _proyectar_punto(lat_m, lon_m, D + 180.0, LONGITUD_VECTOR_MAPA_M)
    p_mag_fin = _proyectar_punto(lat_m, lon_m, D, LONGITUD_VECTOR_MAPA_M)
    folium.PolyLine(
        locations=[p_mag_ini, p_mag_fin],
        color="#457B9D", weight=2, opacity=0.85,
        dash_array="2, 6",
        tooltip=f"Norte magnético — declinación D = {D:+.3f}°",
    ).add_to(mapa)

    # ---- (h) Leyenda HTML flotante ----
    # CSS inline porque folium no expone otra forma de añadir
    # contenido HTML libre sin un plugin extra.
    leyenda_html = f"""
    <div style="
        position: fixed;
        bottom: 20px; right: 20px;
        z-index: 9999;
        background: rgba(14, 17, 23, 0.88);
        color: #F5E6D3;
        padding: 10px 14px;
        border-radius: 8px;
        border: 1px solid #E25822;
        font-family: sans-serif;
        font-size: 12px;
        line-height: 1.5;
        box-shadow: 0 2px 8px rgba(0,0,0,0.5);
    ">
        <div style="font-weight:700; color:#E25822; margin-bottom:4px;">
            Leyenda
        </div>
        <div><span style="color:#E63946;">━━━</span> Línea analizada</div>
        <div><span style="color:#E63946;">- - -</span> Eje de la línea (±{int(LONGITUD_VECTOR_MAPA_M)} m)</div>
        <div><span style="color:#457B9D;">· · ·</span> Norte magnético (D = {D:+.2f}°)</div>
        <div style="margin-top:4px; opacity:0.75;">
            Azimut línea: {azimut:.2f}°<br>
            Ángulo línea↔campo: {resultado['angulo_linea_campo']:.2f}°
        </div>
    </div>
    """
    mapa.get_root().html.add_child(folium.Element(leyenda_html))

    return mapa


# =====================================================================
# Sub-bloque 3 — Gráfico polar comparativo
# =====================================================================

def grafico_polar_comparacion(resultado: dict) -> go.Figure:
    """Gráfico polar que compara línea y norte magnético.

    Convención: 0° apunta al norte y el sentido horario representa el
    azimut geográfico estándar (E=90°, S=180°, W=270°). Esto se logra
    con `direction='clockwise', rotation=90`.

    Trazas:
        - Línea analizada (rojo, ancho 4) en AMBAS direcciones — la
          línea es bidireccional.
        - Norte magnético (azul, discontinuo) en ambas direcciones.

    Args:
        resultado: dict plano producido por analizar_linea_nazca().

    Returns:
        plotly.graph_objects.Figure listo para `st.plotly_chart()`.
    """
    azimut = resultado["azimut_linea"]
    D = resultado["D"]
    angulo = resultado["angulo_linea_campo"]

    # Para dibujar una línea bidireccional usamos dos pares
    # (azimut, azimut+180) con un valor radial fijo y r=0 al centro.
    # Trazamos como Scatterpolar usando r y theta.
    fig = go.Figure()

    # Trace 1: línea geométrica (rojo).
    fig.add_trace(go.Scatterpolar(
        r=[0, 1, None, 0, 1],
        theta=[0, azimut, None, 0, (azimut + 180.0) % 360.0],
        mode="lines",
        line=dict(color="#E63946", width=4),
        name=f"Línea (azimut {azimut:.2f}°)",
    ))

    # Trace 2: norte magnético (azul discontinuo).
    fig.add_trace(go.Scatterpolar(
        r=[0, 1, None, 0, 1],
        theta=[0, D % 360.0, None, 0, (D + 180.0) % 360.0],
        mode="lines",
        line=dict(color="#457B9D", width=3, dash="dash"),
        name=f"Norte magnético (D = {D:+.2f}°)",
    ))

    fig.update_layout(
        title=(
            f"<b>Ángulo línea ↔ campo: {angulo:.2f}°</b> "
            "<span style='opacity:0.7'>(0° = paralela, 90° = perpendicular)</span>"
        ),
        polar=dict(
            angularaxis=dict(
                direction="clockwise",
                rotation=90,
                tickmode="array",
                tickvals=[0, 45, 90, 135, 180, 225, 270, 315],
                ticktext=["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
                gridcolor="rgba(245, 230, 211, 0.25)",
            ),
            radialaxis=dict(
                visible=False,
                range=[0, 1.05],
            ),
            bgcolor="rgba(0,0,0,0)",
        ),
        showlegend=True,
        legend=dict(orientation="h", y=-0.05),
        height=480,
        margin=dict(l=40, r=40, t=80, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#F5E6D3"),
    )
    return fig


# =====================================================================
# Sub-bloque 4 — Serie temporal con doble eje
# =====================================================================

def grafico_variacion_temporal(
    df_serie: pd.DataFrame,
    azimut_linea: float,
    anio_seleccionado: int,
) -> go.Figure:
    """Evolución temporal de la declinación y del ángulo línea-campo.

    Para CADA año del DataFrame recalcula el ángulo línea-campo
    aplicando la misma reducción bidireccional que el motor:
    delta = (azimut - D) mod 180; min(delta, 180-delta).
    Eso permite mostrar cómo el ángulo varía con la lenta deriva
    del polo magnético a lo largo de los siglos.

    Visualización:
        - Eje Y izquierdo (azul): declinación D (grados).
        - Eje Y derecho (carmesí): ángulo línea-campo (grados).
        - Línea vertical gris: año actualmente seleccionado por el usuario.
        - Rectángulo naranja semi-transparente: zona pre-1900
          (extrapolación, no oficial de IGRF-14).

    Args:
        df_serie: DataFrame de calcular_serie_temporal().
        azimut_linea: azimut de la línea analizada (grados).
        anio_seleccionado: año actual del slider (línea vertical).

    Returns:
        plotly.graph_objects.Figure.
    """
    # Recalculamos el ángulo línea-campo año por año.
    angulos = [
        min(((azimut_linea - d) % 180.0), 180.0 - ((azimut_linea - d) % 180.0))
        for d in df_serie["D"]
    ]

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # Eje izquierdo: declinación D.
    fig.add_trace(
        go.Scatter(
            x=df_serie["anio"], y=df_serie["D"],
            mode="lines+markers",
            name="Declinación D (°)",
            line=dict(color="#4169E1", width=2),
            marker=dict(size=4),
            hovertemplate="Año %{x}<br>D = %{y:+.3f}°<extra></extra>",
        ),
        secondary_y=False,
    )

    # Eje derecho: ángulo línea-campo.
    fig.add_trace(
        go.Scatter(
            x=df_serie["anio"], y=angulos,
            mode="lines+markers",
            name="Ángulo línea↔campo (°)",
            line=dict(color="#DC143C", width=2, dash="dash"),
            marker=dict(size=4),
            hovertemplate="Año %{x}<br>θ = %{y:.3f}°<extra></extra>",
        ),
        secondary_y=True,
    )

    # Línea vertical: año seleccionado.
    fig.add_vline(
        x=anio_seleccionado,
        line=dict(color="#9E9E9E", width=1, dash="dot"),
        annotation_text=f"Año seleccionado: {anio_seleccionado}",
        annotation_position="top",
    )

    # Rectángulo zona pre-1900 (extrapolación).
    anio_min = int(df_serie["anio"].min())
    if anio_min < 1900:
        fig.add_vrect(
            x0=anio_min, x1=1900,
            fillcolor="#E25822",
            opacity=0.18,
            layer="below",
            line_width=0,
            annotation_text="Extrapolación pre-1900 (IGRF clamped a 1900)",
            annotation_position="top left",
        )

    fig.update_layout(
        title="Variación temporal del campo geomagnético (IGRF-14)",
        hovermode="x unified",
        height=440,
        margin=dict(l=60, r=60, t=70, b=50),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#F5E6D3"),
        legend=dict(orientation="h", y=-0.18),
    )
    fig.update_xaxes(
        title_text="Año (d.C.)",
        gridcolor="rgba(245, 230, 211, 0.15)",
    )
    fig.update_yaxes(
        title_text="Declinación D (°)", secondary_y=False,
        gridcolor="rgba(245, 230, 211, 0.15)",
    )
    fig.update_yaxes(
        title_text="Ángulo línea↔campo (°)", secondary_y=True,
        gridcolor="rgba(245, 230, 211, 0.05)",
    )
    return fig


# =====================================================================
# Sub-bloque 5 — Componentes del campo
# =====================================================================

def grafico_componentes_campo(df_serie: pd.DataFrame) -> go.Figure:
    """Gráfico con las 3 componentes (Be, Bn, Bu) y el módulo F.

    Útil para ver la magnitud absoluta del campo y cómo se reparte
    entre direcciones. La traza F (negro punteado) sirve de "techo"
    natural para las componentes.

    Args:
        df_serie: DataFrame de calcular_serie_temporal().

    Returns:
        plotly.graph_objects.Figure.
    """
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df_serie["anio"], y=df_serie["Be"],
        mode="lines", name="Be (este, nT)",
        line=dict(color="#FF8C00", width=2),
        hovertemplate="Año %{x}<br>Be = %{y:.0f} nT<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_serie["anio"], y=df_serie["Bn"],
        mode="lines", name="Bn (norte, nT)",
        line=dict(color="#4169E1", width=2),
        hovertemplate="Año %{x}<br>Bn = %{y:.0f} nT<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_serie["anio"], y=df_serie["Bu"],
        mode="lines", name="Bu (vertical, + arriba, nT)",
        line=dict(color="#2E8B57", width=2),
        hovertemplate="Año %{x}<br>Bu = %{y:.0f} nT<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_serie["anio"], y=df_serie["F"],
        mode="lines", name="F (intensidad total, nT)",
        line=dict(color="#F5E6D3", width=2, dash="dot"),
        hovertemplate="Año %{x}<br>F = %{y:.0f} nT<extra></extra>",
    ))

    fig.update_layout(
        title="Componentes del vector geomagnético",
        hovermode="x unified",
        height=380,
        margin=dict(l=60, r=40, t=60, b=50),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#F5E6D3"),
        legend=dict(orientation="h", y=-0.22),
    )
    fig.update_xaxes(
        title_text="Año (d.C.)",
        gridcolor="rgba(245, 230, 211, 0.15)",
    )
    fig.update_yaxes(
        title_text="Intensidad (nT)",
        gridcolor="rgba(245, 230, 211, 0.15)",
    )
    return fig


# =====================================================================
# Sub-bloque 6 — Visualizaciones para no-técnicos
# =====================================================================
# Estas tres figuras están pensadas para que un usuario sin formación
# geofísica entienda el resultado *sin leer la documentación*:
#   - gauge_alineacion: velocímetro 0°–90° con zonas de color.
#   - score_chart_bandas: barra horizontal con etiquetas Fuerte/...
#   - timeline_historica: muestra dónde cae el año elegido en 500–2025.


def gauge_alineacion(angulo: float, etiqueta: str) -> go.Figure:
    """Velocímetro del ángulo línea↔campo magnético.

    Convención visual:
        - 0° (línea paralela al norte magnético)  → verde — "alineación fuerte".
        - 90° (línea perpendicular)               → rojo — "sin alineación".

    Usa plotly.graph_objects.Indicator con mode='gauge+number'.

    Args:
        angulo: ángulo en grados, en el rango [0, 90].
        etiqueta: clasificación cualitativa precomputada
            (Fuerte / Moderada / Débil / Nula).

    Returns:
        plotly.graph_objects.Figure.
    """
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=angulo,
        number={"suffix": "°", "font": {"size": 36, "color": COLOR_TEXTO}},
        title={
            "text": (
                f"Ángulo línea ↔ campo<br>"
                f"<span style='font-size:0.7em;color:{COLOR_PRIMARIO}'>"
                f"Alineación: <b>{etiqueta}</b></span>"
            ),
            "font": {"color": COLOR_TEXTO, "size": 16},
        },
        gauge={
            "axis": {"range": [0, 90], "tickwidth": 1,
                     "tickcolor": COLOR_TEXTO,
                     "tickfont": {"color": COLOR_TEXTO}},
            "bar": {"color": "rgba(0,0,0,0)", "thickness": 0},
            "bgcolor": "rgba(0,0,0,0)",
            "borderwidth": 1,
            "bordercolor": "rgba(245,230,211,0.25)",
            "steps": [
                {"range": [0,  5],  "color": "#166534"},
                {"range": [5,  15], "color": "#65A30D"},
                {"range": [15, 30], "color": "#CA8A04"},
                {"range": [30, 90], "color": "#991B1B"},
            ],
            "threshold": {
                "line": {"color": COLOR_TEXTO, "width": 4},
                "thickness": 0.85,
                "value": angulo,
            },
        },
    ))
    fig.update_layout(
        height=320,
        margin=dict(l=20, r=20, t=70, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXTO),
    )
    return fig


def score_chart_bandas(angulo: float) -> go.Figure:
    """Barra horizontal con las bandas de clasificación y un marcador.

    Muestra de un vistazo en qué zona cae el ángulo: verde (Fuerte),
    verde-lima (Moderada), ámbar (Débil), rojo (Nula). Una línea
    vertical negra marca el valor actual.

    Args:
        angulo: ángulo en grados (0–90; se recorta visualmente a 45).

    Returns:
        plotly.graph_objects.Figure (chart de 1 fila, sin eje Y).
    """
    fig = go.Figure()

    # Pintamos cada banda como un rectángulo horizontal independiente.
    limite_anterior = 0.0
    for limite, etiqueta, color in BANDAS_SCORE:
        x_fin = min(limite, SCORE_CHART_X_MAX)
        fig.add_shape(
            type="rect",
            x0=limite_anterior, x1=x_fin,
            y0=0, y1=1,
            fillcolor=color,
            opacity=0.55,
            line=dict(width=0),
            layer="below",
        )
        # Etiqueta centrada en cada banda visible.
        if x_fin > limite_anterior:
            fig.add_annotation(
                x=(limite_anterior + x_fin) / 2.0, y=0.5,
                text=etiqueta,
                showarrow=False,
                font=dict(color="white", size=13, family="sans-serif"),
            )
        limite_anterior = limite
        if x_fin >= SCORE_CHART_X_MAX:
            break

    # Marcador del ángulo actual (línea vertical + etiqueta arriba).
    angulo_recortado = min(max(angulo, 0.0), SCORE_CHART_X_MAX)
    fig.add_shape(
        type="line",
        x0=angulo_recortado, x1=angulo_recortado,
        y0=-0.1, y1=1.1,
        line=dict(color=COLOR_TEXTO, width=3),
    )
    fig.add_annotation(
        x=angulo_recortado, y=1.18,
        text=f"<b>{angulo:.2f}°</b>",
        showarrow=False,
        font=dict(color=COLOR_TEXTO, size=14),
    )

    fig.update_xaxes(
        range=[0, SCORE_CHART_X_MAX],
        title_text="Ángulo línea ↔ campo (°)",
        tickvals=[0, 5, 15, 30, SCORE_CHART_X_MAX],
        gridcolor=COLOR_GRID,
    )
    fig.update_yaxes(visible=False, range=[-0.1, 1.3])
    fig.update_layout(
        height=160,
        margin=dict(l=40, r=20, t=10, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXTO),
        showlegend=False,
    )
    return fig


def timeline_historica(anio_seleccionado: int) -> go.Figure:
    """Mini-timeline 500–2025 con la zona pre-1900 sombreada.

    Comunica visualmente: ¿dónde estoy en la historia?, ¿estoy en
    zona oficial de IGRF (≥1900) o en zona de extrapolación?

    Args:
        anio_seleccionado: año actual del slider.

    Returns:
        plotly.graph_objects.Figure (timeline horizontal de baja altura).
    """
    fig = go.Figure()

    # Banda completa 500–2025 (fondo claro).
    fig.add_shape(
        type="rect",
        x0=ANIO_MIN_HISTORICO, x1=ANIO_MAX_HISTORICO,
        y0=0, y1=1,
        fillcolor="#1B1F2A",
        line=dict(width=0),
        layer="below",
    )
    # Zona pre-1900 (extrapolación) — sombreada en naranja.
    fig.add_shape(
        type="rect",
        x0=ANIO_MIN_HISTORICO, x1=ANIO_MIN_IGRF_OFICIAL,
        y0=0, y1=1,
        fillcolor=COLOR_PRIMARIO,
        opacity=0.30,
        line=dict(width=0),
        layer="below",
    )
    # Zona oficial IGRF (1900-2025) — verde sutil.
    fig.add_shape(
        type="rect",
        x0=ANIO_MIN_IGRF_OFICIAL, x1=ANIO_MAX_HISTORICO,
        y0=0, y1=1,
        fillcolor="#166534",
        opacity=0.25,
        line=dict(width=0),
        layer="below",
    )

    # Etiquetas de cada zona.
    fig.add_annotation(
        x=(ANIO_MIN_HISTORICO + ANIO_MIN_IGRF_OFICIAL) / 2.0, y=0.5,
        text="Extrapolación (clamped a 1900)",
        showarrow=False,
        font=dict(color=COLOR_TEXTO, size=12),
    )
    fig.add_annotation(
        x=(ANIO_MIN_IGRF_OFICIAL + ANIO_MAX_HISTORICO) / 2.0, y=0.5,
        text="IGRF-14 oficial (1900–2030)",
        showarrow=False,
        font=dict(color=COLOR_TEXTO, size=12),
    )

    # Marcador del año seleccionado.
    fig.add_shape(
        type="line",
        x0=anio_seleccionado, x1=anio_seleccionado,
        y0=-0.15, y1=1.15,
        line=dict(color=COLOR_LINEA, width=3),
    )
    fig.add_annotation(
        x=anio_seleccionado, y=1.30,
        text=f"<b>Año {anio_seleccionado}</b>",
        showarrow=False,
        font=dict(color=COLOR_LINEA, size=14),
    )

    fig.update_xaxes(
        range=[ANIO_MIN_HISTORICO - 30, ANIO_MAX_HISTORICO + 30],
        tickvals=[500, 1000, 1500, 1900, 2025],
        gridcolor=COLOR_GRID,
        title_text="Año (d.C.)",
    )
    fig.update_yaxes(visible=False, range=[-0.2, 1.5])
    fig.update_layout(
        height=160,
        margin=dict(l=40, r=20, t=30, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXTO),
        showlegend=False,
    )
    return fig


def grafico_explicativo_tesis(resultado: dict) -> go.Figure:
    """Diagrama polar explicativo con etiquetas en español llano.

    Misma idea que `grafico_polar_comparacion`, pero con anotaciones
    pensadas para alguien que abre la app por primera vez. Sobreimprime
    un arco que destaca el ángulo entre los dos vectores y lo etiqueta
    con el valor numérico.

    Args:
        resultado: dict plano de analizar_linea_nazca().

    Returns:
        plotly.graph_objects.Figure.
    """
    azimut = resultado["azimut_linea"]
    D = resultado["D"]
    angulo = resultado["angulo_linea_campo"]
    etiqueta = resultado.get("score_etiqueta", "")

    fig = go.Figure()

    # Trazas de los dos vectores (en ambas direcciones).
    fig.add_trace(go.Scatterpolar(
        r=[0, 1, None, 0, 1],
        theta=[0, azimut, None, 0, (azimut + 180.0) % 360.0],
        mode="lines",
        line=dict(color=COLOR_LINEA, width=5),
        name=f"Tu línea ({azimut:.1f}°)",
    ))
    fig.add_trace(go.Scatterpolar(
        r=[0, 1, None, 0, 1],
        theta=[0, D % 360.0, None, 0, (D + 180.0) % 360.0],
        mode="lines",
        line=dict(color=COLOR_CAMPO, width=4, dash="dash"),
        name=f"Norte magnético ({D:+.1f}°)",
    ))

    # Anotación central con el ángulo y la clasificación.
    fig.add_annotation(
        x=0.5, y=0.5, xref="paper", yref="paper",
        text=(
            f"<b style='font-size:28px;color:{COLOR_PRIMARIO}'>"
            f"{angulo:.1f}°</b><br>"
            f"<span style='color:{COLOR_TEXTO}'>Alineación {etiqueta}</span>"
        ),
        showarrow=False,
        bgcolor="rgba(14,17,23,0.85)",
        bordercolor=COLOR_PRIMARIO,
        borderwidth=1,
        borderpad=8,
    )

    fig.update_layout(
        title=(
            "¿Qué tan alineada está tu línea con el campo magnético?<br>"
            "<span style='font-size:12px;opacity:0.75'>"
            "Rojo = línea analizada · azul = norte magnético del año seleccionado"
            "</span>"
        ),
        polar=dict(
            angularaxis=dict(
                direction="clockwise",
                rotation=90,
                tickmode="array",
                tickvals=[0, 90, 180, 270],
                ticktext=["N", "E", "S", "W"],
                gridcolor=COLOR_GRID,
            ),
            radialaxis=dict(visible=False, range=[0, 1.05]),
            bgcolor="rgba(0,0,0,0)",
        ),
        height=480,
        margin=dict(l=40, r=40, t=80, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXTO),
        legend=dict(orientation="h", y=-0.05),
    )
    return fig
