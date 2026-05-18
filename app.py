"""
app.py — Punto de entrada Streamlit del NAZCA GEOMAGNETIC SIGNAL ANALYZER.

Arquitectura de la UI:
    Sidebar (entrada) + 9 tabs temáticos en el área principal:
        1. 🏛️  Resumen del proyecto
        2. 📍 Entrada y geometría de la línea
        3. 🛰️  Análisis geomagnético
        4. 🤔 ¿Qué significa esto?  (interpretación para no-técnicos)
        5. 🗺️  Mapa interactivo
        6. 📈 Variación temporal
        7. 🧮 Modelo matemático
        8. 💾 Reportes y descargas
        9. 📚 Documentación y limitaciones

Decisiones clave (heredadas de la v1):
    - Sin st.session_state. El pipeline corre cada vez que se pulsa
      "Analizar"; las tabs sólo reorganizan la visualización del
      resultado.
    - Idioma 100% español.
    - Sin matplotlib (todo Plotly + Folium).
    - Rango histórico 500–2025 (clamping explícito a 1900 pre-1900).
    - Geodesia rigurosa: Vincenty WGS-84 + punto medio Bessel
      (no aritmético).
"""

from __future__ import annotations

# -------------------- Imports estándar --------------------
import traceback
from pathlib import Path
from typing import Any

# -------------------- Imports de terceros --------------------
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

# -------------------- Imports locales --------------------
from constants import (
    ALTITUD_NAZCA_KM_DEFECTO,
    ANIO_DEFECTO,
    ANIO_MAX_HISTORICO,
    ANIO_MIN_HISTORICO,
    ANIO_MIN_IGRF_OFICIAL,
    AVISO_EXTRAPOLACION_PRE_1900,
    BANDAS_SCORE,
    DISCLAIMER_HIPOTESIS_CORTO,
    DISCLAIMER_HIPOTESIS_LARGO,
    PASO_SERIE_DEFECTO,
    PASO_SERIE_MAX,
    PASO_SERIE_MIN,
)
from geomagnetic_calculator import (
    analizar_linea_nazca,
    calcular_serie_temporal,
)
from report_generator import generar_reporte_markdown
from utils import (
    cargar_lineas_muestra,
    construir_dataframe_resumen,
    exportar_csv,
    exportar_json,
    linea_desde_dataframe,
    parsear_csv_lineas,
    validar_rango_nazca,
)
from visualization import (
    crear_mapa_nazca,
    gauge_alineacion,
    grafico_componentes_campo,
    grafico_explicativo_tesis,
    grafico_polar_comparacion,
    grafico_variacion_temporal,
    score_chart_bandas,
    timeline_historica,
)


# =====================================================================
# CONFIGURACIÓN DE PÁGINA
# =====================================================================
st.set_page_config(
    page_title="Nazca Geomagnetic Signal Analyzer",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =====================================================================
# SIDEBAR
# =====================================================================
def renderizar_sidebar() -> dict[str, Any]:
    """Construye el sidebar y devuelve un dict con todas las entradas."""
    st.sidebar.header("⚙️ Configuración")

    modo = st.sidebar.radio(
        "Fuente de la línea",
        options=["Línea de muestra", "Coordenadas manuales", "CSV subido"],
        index=0,
        help="3 modos: catálogo precargado, coordenadas a mano, o un "
             "CSV propio con varias líneas.",
    )

    nombre_linea = ""
    descripcion = ""
    lat1, lon1, lat2, lon2 = -14.7064, -75.1389, -14.7050, -75.1376

    # --- Modo: muestra precargada ---
    if modo == "Línea de muestra":
        muestras = cargar_lineas_muestra()
        nombres = [m["nombre"] for m in muestras]
        indice = st.sidebar.selectbox(
            "Geoglifo / línea",
            options=range(len(nombres)),
            format_func=lambda i: nombres[i],
            index=0,
        )
        seleccion = muestras[indice]
        nombre_linea = seleccion["nombre"]
        descripcion = seleccion["descripcion"]
        lat1, lon1 = seleccion["lat1"], seleccion["lon1"]
        lat2, lon2 = seleccion["lat2"], seleccion["lon2"]
        st.sidebar.caption(descripcion)

    # --- Modo: CSV subido por el usuario ---
    elif modo == "CSV subido":
        archivo = st.sidebar.file_uploader(
            "Subir CSV con líneas",
            type=["csv"],
            help="Columnas obligatorias: nombre, lat1, lon1, lat2, lon2. "
                 "Opcional: descripcion.",
        )
        df_csv, mensaje = parsear_csv_lineas(archivo)
        if df_csv is None:
            st.sidebar.info(mensaje)
        else:
            st.sidebar.success(mensaje)
            nombre_linea = st.sidebar.selectbox(
                "Línea del CSV", df_csv["nombre"].tolist()
            )
            try:
                linea = linea_desde_dataframe(df_csv, nombre_linea)
                lat1, lon1 = linea["lat1"], linea["lon1"]
                lat2, lon2 = linea["lat2"], linea["lon2"]
                descripcion = linea["descripcion"]
                if descripcion:
                    st.sidebar.caption(descripcion)
            except Exception as exc:
                st.sidebar.error(f"No se pudo seleccionar la línea: {exc}")

    # --- Modo: coordenadas manuales ---
    else:
        st.sidebar.markdown("**Punto 1**")
        c1, c2 = st.sidebar.columns(2)
        lat1 = c1.number_input("Lat 1", value=lat1, format="%.6f", step=0.0001)
        lon1 = c2.number_input("Lon 1", value=lon1, format="%.6f", step=0.0001)
        st.sidebar.markdown("**Punto 2**")
        c3, c4 = st.sidebar.columns(2)
        lat2 = c3.number_input("Lat 2", value=lat2, format="%.6f", step=0.0001)
        lon2 = c4.number_input("Lon 2", value=lon2, format="%.6f", step=0.0001)
        nombre_linea = "Línea manual"

    # --- Año y configuración avanzada ---
    anio = st.sidebar.slider(
        "Año (d.C.)",
        min_value=ANIO_MIN_HISTORICO, max_value=ANIO_MAX_HISTORICO,
        value=ANIO_DEFECTO, step=5,
        help="500–2025. Pre-1900 se clamps a 1900 (extrapolación).",
    )

    with st.sidebar.expander("Configuración avanzada"):
        altura_km = st.number_input(
            "Altitud sobre el geoide (km)",
            value=ALTITUD_NAZCA_KM_DEFECTO,
            min_value=0.0, max_value=10.0, step=0.1, format="%.2f",
        )
        paso_serie = st.number_input(
            "Paso de la serie temporal (años)",
            value=PASO_SERIE_DEFECTO,
            min_value=PASO_SERIE_MIN, max_value=PASO_SERIE_MAX, step=1,
        )

    analizar = st.sidebar.button(
        "🔍 Analizar", type="primary", use_container_width=True
    )

    return {
        "modo": modo,
        "nombre_linea": nombre_linea or "Línea sin nombre",
        "descripcion": descripcion,
        "lat1": float(lat1), "lon1": float(lon1),
        "lat2": float(lat2), "lon2": float(lon2),
        "anio": int(anio),
        "altura_km": float(altura_km),
        "paso_serie": int(paso_serie),
        "analizar": analizar,
    }


# =====================================================================
# RENDERIZADO DE TABS
# =====================================================================

def tab_resumen() -> None:
    """Tab 1 — descripción del proyecto, hipótesis, disclaimers."""
    st.subheader("🏛️ El proyecto")
    st.markdown(
        """
        **NAZCA GEOMAGNETIC SIGNAL ANALYZER** combina geometría
        terrestre rigurosa con el modelo IGRF-14 del campo
        geomagnético para explorar — desde un ángulo especulativo —
        si las Líneas de Nazca tienen alguna relación con el norte
        magnético histórico.

        ### ¿Qué hace exactamente?

        1. Tomas dos coordenadas (un par de extremos de una línea).
        2. Eliges un año entre 500 d.C. y 2025 d.C.
        3. La app calcula:
           - El **azimut geodésico** de tu línea (precisión WGS-84,
             algoritmo de Vincenty).
           - El **norte magnético local** en ese punto y año
             (IGRF-14, armónicos esféricos hasta grado 13).
           - El **ángulo entre ambas direcciones**, reducido a
             `[0°, 90°]` (la línea es bidireccional).
        4. Te muestra el resultado en mapas, gráficos, gauges y
           reportes descargables.

        ### Hipótesis (especulativa)
        """
    )
    st.info(DISCLAIMER_HIPOTESIS_LARGO)

    st.markdown(
        """
        ### Por qué este analizador

        - **Geodesia correcta**: usamos Vincenty sobre WGS-84
          (elipsoide real), no Haversine (esfera).
        - **Punto medio esférico (Bessel)**: ni promedios aritméticos
          ingenuos que rompen en latitudes altas.
        - **Rango histórico real (500–2025)**: la hipótesis es sobre
          líneas de hace ~1500 años — restringir a 1900–2030 mata la
          pregunta. Pre-1900 lo marcamos explícitamente como
          extrapolación.
        - **Clasificación cualitativa** (Fuerte/Moderada/Débil/Nula)
          además del ángulo numérico.
        """
    )


def tab_entrada(inputs: dict[str, Any], resultado: dict[str, Any]) -> None:
    """Tab 2 — coordenadas y geometría básica."""
    st.subheader("📍 Línea de entrada")
    if inputs.get("descripcion"):
        st.caption(inputs["descripcion"])

    col1, col2 = st.columns(2)
    col1.markdown("**Punto 1**")
    col1.write(f"`lat = {resultado['lat1']:.6f}, lon = {resultado['lon1']:.6f}`")
    col2.markdown("**Punto 2**")
    col2.write(f"`lat = {resultado['lat2']:.6f}, lon = {resultado['lon2']:.6f}`")

    st.markdown("**Geometría derivada**")
    m1, m2, m3 = st.columns(3)
    m1.metric("Azimut de la línea", f"{resultado['azimut_linea']:.2f}°")
    m2.metric("Distancia", f"{resultado['distancia_m']:.2f} m")
    m3.metric("Año seleccionado", str(resultado["anio_solicitado"]))

    st.markdown(
        f"""
        El **punto medio esférico** de la línea está en
        `({resultado['lat_medio']:.6f}, {resultado['lon_medio']:.6f})`.
        Ahí es donde se evalúa el campo magnético, no en uno de los
        extremos: esto importa para líneas largas o en latitudes
        medias.
        """
    )


def tab_analisis(resultado: dict[str, Any]) -> None:
    """Tab 3 — resultados geomagnéticos completos."""
    st.subheader("🛰️ Análisis geomagnético")
    if resultado.get("extrapolated"):
        st.warning("⚠️ " + AVISO_EXTRAPOLACION_PRE_1900)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Declinación D", f"{resultado['D']:+.3f}°")
    m2.metric("Inclinación I", f"{resultado['I']:+.3f}°")
    m3.metric("Intensidad total F", f"{resultado['F']:.0f} nT")
    m4.metric(
        "Ángulo línea ↔ campo",
        f"{resultado['angulo_linea_campo']:.2f}°",
        delta=f"{resultado['score_etiqueta']}",
        delta_color="off",
    )

    st.markdown("### Score de alineación")
    st.plotly_chart(
        score_chart_bandas(resultado["angulo_linea_campo"]),
        use_container_width=True,
    )

    st.markdown("### Detalle de las componentes del campo")
    detalle = pd.DataFrame([
        {"Componente": "Be (este)",       "Valor (nT)": resultado["Be"]},
        {"Componente": "Bn (norte)",      "Valor (nT)": resultado["Bn"]},
        {"Componente": "Bu (+arriba)",    "Valor (nT)": resultado["Bu"]},
        {"Componente": "H (horizontal)",  "Valor (nT)": resultado["H"]},
        {"Componente": "F (total)",       "Valor (nT)": resultado["F"]},
    ])
    st.dataframe(detalle, use_container_width=True, hide_index=True)


def tab_que_significa(resultado: dict[str, Any]) -> None:
    """Tab 4 — interpretación visual para no-técnicos."""
    st.subheader("🤔 ¿Qué significa esto?")
    st.markdown(
        """
        Esta pestaña traduce el resultado a lenguaje llano. Si te
        interesa el detalle matemático, ve a la pestaña **Modelo
        matemático**. Si te interesa la documentación completa, ve a
        **Documentación**.
        """
    )

    # ---- Gauge + clasificación ----
    col_gauge, col_explicacion = st.columns([1, 1.2])
    with col_gauge:
        st.plotly_chart(
            gauge_alineacion(
                resultado["angulo_linea_campo"],
                resultado["score_etiqueta"],
            ),
            use_container_width=True,
        )
    with col_explicacion:
        etiqueta = resultado["score_etiqueta"]
        explicaciones = {
            "Fuerte": (
                "🎯 **La línea apunta casi exactamente al norte "
                "magnético** del año que elegiste. Esto es lo que "
                "predeciría la hipótesis del proyecto si fuera "
                "cierta. Es una observación curiosa — pero recuerda "
                "que **una alineación fuerte no demuestra "
                "intencionalidad**. Una línea sola con buen ángulo "
                "puede ser casualidad."
            ),
            "Moderada": (
                "📐 **La línea está bastante alineada con el campo, "
                "pero no exactamente**. La diferencia es pequeña "
                "pero no despreciable. Podría ser casualidad o un "
                "dato consistente con la hipótesis. Un único punto "
                "de datos no decide nada."
            ),
            "Débil": (
                "🔸 **La línea y el campo magnético apuntan a "
                "direcciones notablemente distintas**. La hipótesis "
                "de un alineamiento intencional pierde fuerza aquí."
            ),
            "Nula": (
                "❌ **La línea y el norte magnético están casi "
                "perpendiculares**. No hay ninguna alineación "
                "significativa para este año y este punto."
            ),
        }
        st.markdown(explicaciones.get(etiqueta, ""))
        st.info(
            f"**Resultado**: ángulo de "
            f"{resultado['angulo_linea_campo']:.2f}° → "
            f"alineación **{etiqueta}**."
        )

    # ---- Gráfico polar explicativo ----
    st.markdown("### Comparación visual")
    st.plotly_chart(
        grafico_explicativo_tesis(resultado),
        use_container_width=True,
    )

    # ---- Timeline histórica ----
    st.markdown("### ¿En qué momento de la historia estás?")
    st.plotly_chart(
        timeline_historica(resultado["anio_solicitado"]),
        use_container_width=True,
    )
    if resultado.get("extrapolated"):
        st.warning(
            "Estás en la zona **naranja** (pre-1900). El modelo "
            "IGRF-14 no cubre oficialmente esa época: usamos los "
            "datos de 1900 como aproximación. Trata el resultado "
            "como narrativa, no como ciencia."
        )
    else:
        st.success(
            "Estás en la zona **verde** (1900–2025): cobertura "
            "oficial de IGRF-14. El resultado es matemáticamente "
            "fiable."
        )


def tab_mapa(resultado: dict[str, Any], nombre_linea: str) -> None:
    """Tab 5 — mapa Folium interactivo."""
    st.subheader("🗺️ Mapa interactivo")
    st.caption(
        "Línea roja = tu línea · línea roja discontinua = eje de la "
        "línea extendido · línea azul discontinua = dirección del "
        "norte magnético del año elegido."
    )
    mapa = crear_mapa_nazca(resultado, nombre_linea=nombre_linea)
    st_folium(mapa, height=560, use_container_width=True, returned_objects=[])


def tab_temporal(resultado: dict[str, Any], df_serie: pd.DataFrame) -> None:
    """Tab 6 — variación temporal IGRF."""
    st.subheader("📈 Variación temporal 500 d.C. – 2025 d.C.")
    st.markdown(
        """
        El polo magnético terrestre **se mueve lentamente**. Una
        línea aparentemente alineada con el norte magnético en una
        época puede no estarlo siglos después. Esta sección muestra
        cómo evoluciona la declinación local entre 500 d.C. y 2025
        d.C. (zona pre-1900 = extrapolación, marcada en naranja).
        """
    )
    st.plotly_chart(
        grafico_variacion_temporal(
            df_serie,
            azimut_linea=resultado["azimut_linea"],
            anio_seleccionado=resultado["anio_solicitado"],
        ),
        use_container_width=True,
    )
    st.markdown("### Componentes del vector geomagnético")
    st.plotly_chart(
        grafico_componentes_campo(df_serie),
        use_container_width=True,
    )


def tab_matematica(resultado: dict[str, Any]) -> None:
    """Tab 7 — fórmulas LaTeX renderizadas dentro de la app."""
    st.subheader("🧮 Modelo matemático")
    st.markdown(
        r"""
        ### 1. Azimut geodésico (Vincenty inverso, WGS-84)

        Sobre el elipsoide WGS-84 (semieje mayor $a = 6\,378\,137$ m,
        achatamiento $f = 1/298.257223563$), el algoritmo de
        **Vincenty inverso** calcula iterativamente la distancia
        geodésica $s$ y los azimuts $\alpha_1, \alpha_2$:

        $$\tan U_i = (1 - f)\tan\phi_i$$

        $$\sigma = \text{iter}(\sigma; \lambda, U_1, U_2)$$

        $$\alpha_1 = \text{atan2}(\cos U_2\sin\lambda,\ \cos U_1\sin U_2 - \sin U_1\cos U_2\cos\lambda)$$

        Convergencia submétrica en 4–6 vueltas. Implementado en
        `pyproj.Geod(ellps="WGS84").inv(lon1, lat1, lon2, lat2)`.

        ### 2. Punto medio esférico (Bessel)

        Usando vectores cartesianos sobre la esfera unitaria:

        $$B_x = \cos\phi_2 \cos\Delta\lambda$$
        $$B_y = \cos\phi_2 \sin\Delta\lambda$$
        $$\phi_m = \text{atan2}\bigl(\sin\phi_1 + \sin\phi_2,\ \sqrt{(\cos\phi_1 + B_x)^2 + B_y^2}\bigr)$$
        $$\lambda_m = \lambda_1 + \text{atan2}(B_y,\ \cos\phi_1 + B_x)$$

        Error < 1 m vs cálculo elipsoidal para líneas < 2 km.
        **Por qué no usamos `(lat1+lat2)/2`**: el promedio aritmético
        falla en líneas largas, en latitudes altas y al cruzar el
        antimeridiano.

        ### 3. Modelo IGRF-14 (armónicos esféricos)

        El campo principal se modela como gradiente negativo de un
        potencial escalar:

        $$V(r,\theta,\varphi,t) = a \sum_{n=1}^{N} \sum_{m=0}^{n} \left(\frac{a}{r}\right)^{n+1}
        \bigl[g_n^m(t)\cos(m\varphi) + h_n^m(t)\sin(m\varphi)\bigr] P_n^m(\cos\theta)$$

        con $a = 6\,371.2$ km, $N=13$ (grado máximo de IGRF-14),
        polinomios de Legendre asociados $P_n^m$ con normalización
        de **Schmidt semi-normalizada**, y coeficientes de Gauss
        $g_n^m(t), h_n^m(t)$ tabulados cada 5 años por la IAGA e
        interpolados linealmente entre snapshots. El campo es
        $\mathbf{B} = -\nabla V$. Implementado en `ppigrf`.

        ### 4. Declinación e inclinación

        A partir de las componentes locales (Be este, Bn norte, Bu
        +arriba):

        $$H = \sqrt{B_e^2 + B_n^2} \qquad F = \sqrt{H^2 + B_u^2}$$
        $$D = \text{atan2}(B_e, B_n) \qquad I = \text{atan2}(-B_u, H)$$

        El signo menos en $I$ es porque $B_u$ es positivo hacia
        arriba pero la inclinación se mide positiva hacia abajo.

        ### 5. Ángulo línea ↔ campo (núcleo de la hipótesis)

        Una línea geométrica no tiene polaridad ($A \to B$ y
        $B \to A$ son la misma línea), así que reducimos al rango
        $[0°, 90°]$:

        $$\delta = (\alpha_\text{linea} - D) \mod 180°$$
        $$\theta_\text{linea \leftrightarrow campo} = \min(\delta,\ 180° - \delta)$$

        **No es `mod 360°`** — ese es el bug más común.
        """
    )

    st.info(
        "Estos cálculos están implementados en "
        "`geomagnetic_calculator.py`. Para tu línea actual el "
        f"resultado es: ángulo = `{resultado['angulo_linea_campo']:.4f}°`."
    )


def tab_reporte(
    resultado: dict[str, Any],
    df_serie: pd.DataFrame,
    nombre_linea: str,
) -> None:
    """Tab 8 — exportaciones CSV / JSON / Markdown."""
    st.subheader("💾 Reportes descargables")
    st.markdown(
        "Tres formatos: **JSON** (datos completos), **CSV** "
        "(metadatos + tabla + serie temporal) y **Markdown** "
        "(narrativa legible, ideal para compartir o pegar en un doc)."
    )

    bytes_csv = exportar_csv(resultado, serie=df_serie)
    bytes_json = exportar_json(resultado, serie=df_serie)
    texto_md = generar_reporte_markdown(
        resultado, serie=df_serie, nombre_linea=nombre_linea
    )

    anio = resultado["anio_solicitado"]
    nombre_base = nombre_linea.replace(" ", "_").replace("/", "_").lower()
    nombre_archivo = f"nazca_{nombre_base}_{anio}"

    c1, c2, c3 = st.columns(3)
    c1.download_button(
        "⬇️ JSON", data=bytes_json,
        file_name=f"{nombre_archivo}.json",
        mime="application/json",
        use_container_width=True,
    )
    c2.download_button(
        "⬇️ CSV", data=bytes_csv,
        file_name=f"{nombre_archivo}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    c3.download_button(
        "⬇️ Markdown", data=texto_md.encode("utf-8"),
        file_name=f"{nombre_archivo}.md",
        mime="text/markdown",
        use_container_width=True,
    )

    with st.expander("📄 Vista previa del reporte Markdown", expanded=True):
        st.markdown(texto_md)

    with st.expander("🔍 Tabla completa de detalles técnicos"):
        st.table(construir_dataframe_resumen(resultado))


def tab_documentacion() -> None:
    """Tab 9 — selector de documentos internos."""
    st.subheader("📚 Documentación")
    st.markdown(
        "La documentación técnica completa vive en archivos `.md` "
        "dentro de `docs/`. Selecciona uno para leerlo aquí mismo."
    )

    docs = {
        "Índice general": Path("docs/DOCUMENTATION.md"),
        "Narrativa del proyecto": Path("docs/NARRATIVA_PROYECTO.md"),
        "Modelo matemático": Path("docs/MODELO_MATEMATICO.md"),
        "Modelo geomagnético (IGRF-14)": Path("docs/MODELO_GEOMAGNETICO.md"),
        "Referencia de funciones": Path("docs/REFERENCIA_FUNCIONES.md"),
        "Librerías y su rol": Path("docs/LIBRERIAS.md"),
        "Limitaciones": Path("docs/LIMITACIONES.md"),
    }
    elegido = st.selectbox("Documento", list(docs.keys()))
    ruta = docs[elegido]
    if ruta.exists():
        st.markdown(ruta.read_text(encoding="utf-8"))
    else:
        st.warning(f"Archivo no encontrado: {ruta}")

    with st.expander("Formato CSV esperado (modo 'CSV subido')"):
        st.code(
            "nombre,lat1,lon1,lat2,lon2,descripcion\n"
            "Línea de prueba,-14.7064,-75.1389,-14.7050,-75.1376,"
            "Ejemplo sintético para validar la carga.",
            language="csv",
        )


def tab_limitaciones() -> None:
    """Tab 10 — limitaciones científicas explícitas."""
    st.subheader("⚠️ Limitaciones")
    st.warning(DISCLAIMER_HIPOTESIS_CORTO)
    st.markdown(
        f"""
        ### Lo que ESTA aplicación NO es

        - **No es prueba arqueológica** de que las Líneas de Nazca
          fueran antenas, receptores o dispositivos de cualquier
          tipo. Es un simulador de correspondencia angular.
        - **Una alineación fuerte ≠ intención cultural.** Con
          suficientes líneas, alguna acabará alineada con cualquier
          dirección por azar.

        ### Cobertura del modelo IGRF-14

        - Oficial: **{ANIO_MIN_IGRF_OFICIAL}–2030**.
        - Pre-{ANIO_MIN_IGRF_OFICIAL}: la app usa los coeficientes
          de {ANIO_MIN_IGRF_OFICIAL} (clamping). No es extrapolación
          matemática; es honestidad: no inventamos campo magnético
          pre-1900.
        - Para análisis paleomagnético rigurosa usa **CALS10k.2**,
          **ArchKalmag14k.r** o **GUFM1** (1590–1990).

        ### Precisión de las coordenadas

        - Líneas de muestra: ±100 m (mapas abiertos).
        - Suficiente para ilustrar la idea; insuficiente para
          publicación.

        ### Clasificación cualitativa

        Las bandas **Fuerte / Moderada / Débil / Nula** son
        convenciones útiles, no umbrales con significado estadístico
        fijo. Sirven para orientar la lectura; no para concluir.

        ### Cómo se construyó el ángulo final

        La reducción `[0°, 90°]` viene de que la línea es
        bidireccional ($A \\to B$ y $B \\to A$ son la misma línea).
        Si tu interés es algo direccional (ej. apuntamiento al sol),
        este análisis NO se aplica directamente.
        """
    )


# =====================================================================
# PIPELINE PRINCIPAL
# =====================================================================

def construir_estado(inputs: dict[str, Any]) -> dict[str, Any]:
    """Ejecuta el pipeline de análisis y devuelve estado consolidado."""
    resultado = analizar_linea_nazca(
        lat1=inputs["lat1"], lon1=inputs["lon1"],
        lat2=inputs["lat2"], lon2=inputs["lon2"],
        anio=inputs["anio"],
        altura_km=inputs["altura_km"],
    )

    # Validación informativa (centroide de la línea vs bbox Nazca).
    lat_c = (inputs["lat1"] + inputs["lat2"]) / 2.0
    lon_c = (inputs["lon1"] + inputs["lon2"]) / 2.0
    en_zona, mensaje_zona = validar_rango_nazca(lat_c, lon_c)

    # Serie temporal usando el punto medio (más representativo que
    # cualquiera de los extremos).
    df_serie = calcular_serie_temporal(
        lat=resultado["lat_medio"], lon=resultado["lon_medio"],
        anio_inicio=ANIO_MIN_HISTORICO, anio_fin=ANIO_MAX_HISTORICO,
        paso=inputs["paso_serie"],
        altura_km=inputs["altura_km"],
    )

    return {
        "resultado": resultado,
        "en_zona": en_zona,
        "mensaje_zona": mensaje_zona,
        "df_serie": df_serie,
    }


# =====================================================================
# MAIN
# =====================================================================

def main() -> None:
    """Construye toda la UI."""
    st.title("🛰️ NAZCA GEOMAGNETIC SIGNAL ANALYZER")
    st.caption(
        "Análisis especulativo de la alineación entre las Líneas de "
        "Nazca y el campo geomagnético histórico (IGRF-14 · WGS-84)."
    )

    inputs = renderizar_sidebar()

    # Si aún no se ha pulsado "Analizar", pantalla de bienvenida.
    if not inputs["analizar"]:
        st.info(
            "👈 Elige una línea, un año y pulsa **Analizar** para "
            "explorar el resultado en las 9 pestañas."
        )
        st.markdown(
            """
            ### Vistas disponibles tras el análisis

            | Tab | Para quién |
            |---|---|
            | 🏛️ Resumen | Si abres por primera vez. |
            | 📍 Entrada | Los datos crudos que metiste. |
            | 🛰️ Análisis geomagnético | Todos los valores del campo. |
            | 🤔 ¿Qué significa esto? | **Si no eres técnico, empieza aquí.** |
            | 🗺️ Mapa | Visual interactivo satelital. |
            | 📈 Temporal | Cómo cambió el campo de 500 a 2025. |
            | 🧮 Matemática | LaTeX para los curiosos. |
            | 💾 Reportes | Descarga JSON / CSV / Markdown. |
            | 📚 Documentación | Lee todos los `.md` aquí mismo. |
            | ⚠️ Limitaciones | Honestidad científica. |
            """
        )
        st.stop()

    # ----- Pipeline con manejo amplio de errores -----
    try:
        estado = construir_estado(inputs)
    except Exception as exc:  # noqa: BLE001
        st.error(f"❌ Error al procesar el análisis: {exc}")
        with st.expander("Traceback completo"):
            st.code(traceback.format_exc(), language="python")
        return

    resultado = estado["resultado"]
    df_serie = estado["df_serie"]

    # Avisos generales que se ven en CUALQUIER tab (banner superior).
    if not estado["en_zona"]:
        st.warning("⚠️ " + estado["mensaje_zona"])

    # ----- 10 tabs -----
    tabs = st.tabs([
        "🏛️ Resumen",
        "📍 Entrada",
        "🛰️ Análisis",
        "🤔 ¿Qué significa?",
        "🗺️ Mapa",
        "📈 Temporal",
        "🧮 Matemática",
        "💾 Reportes",
        "📚 Documentación",
        "⚠️ Limitaciones",
    ])
    with tabs[0]: tab_resumen()
    with tabs[1]: tab_entrada(inputs, resultado)
    with tabs[2]: tab_analisis(resultado)
    with tabs[3]: tab_que_significa(resultado)
    with tabs[4]: tab_mapa(resultado, inputs["nombre_linea"])
    with tabs[5]: tab_temporal(resultado, df_serie)
    with tabs[6]: tab_matematica(resultado)
    with tabs[7]: tab_reporte(resultado, df_serie, inputs["nombre_linea"])
    with tabs[8]: tab_documentacion()
    with tabs[9]: tab_limitaciones()

    # Footer global.
    st.markdown("---")
    st.caption(
        "Modelo geomagnético: **IGRF-14** · Geodesia: **WGS-84** "
        "(Vincenty) · Punto medio: **Bessel esférico**. "
        "Hipótesis especulativa; matemática rigurosa. "
        "Inspirado en *Steins;Gate*."
    )


if __name__ == "__main__":
    main()
