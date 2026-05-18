"""
report_generator.py — Generador de reportes legibles.

Convierte el dict plano del análisis en tres formatos descargables:
    - JSON estructurado (datos completos).
    - CSV con metadatos + tabla + serie temporal.
    - **Markdown narrativo**: la novedad — un documento legible que
      explica el resultado en español llano, no sólo cifras.

El Markdown está pensado para no-técnicos: cuenta la historia del
análisis (qué se hizo, qué salió, qué significa), incluye los
disclaimers visibles y se puede compartir por email o pegar en un
documento.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

from constants import (
    ANIO_MIN_IGRF_OFICIAL,
    BANDAS_SCORE,
    DISCLAIMER_HIPOTESIS_CORTO,
    clasificar_score,
)


# =====================================================================
# Generación de reportes
# =====================================================================

def generar_reporte_markdown(
    resultado: dict[str, Any],
    serie: pd.DataFrame | None = None,
    nombre_linea: str = "",
) -> str:
    """Crea un reporte Markdown narrativo del análisis.

    El reporte sigue una estructura humana: contexto → datos →
    interpretación → disclaimers. Está diseñado para que un usuario
    no técnico pueda leerlo y entender el resultado completo sin
    tener que abrir CSVs.

    Args:
        resultado: dict plano de analizar_linea_nazca().
        serie: DataFrame opcional con la serie temporal.
        nombre_linea: nombre humano de la línea (ej. "El Mono").

    Returns:
        Cadena Markdown lista para descargar o mostrar.
    """
    etiqueta_score, _color = clasificar_score(resultado.get("angulo_linea_campo"))
    nombre = nombre_linea or "Línea sin nombre"
    fecha_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # ---- Narrativa interpretativa según la clasificación ----
    interpretacion = _interpretar_resultado(resultado, etiqueta_score)

    # ---- Aviso de extrapolación si aplica ----
    aviso_extrapolacion = ""
    if resultado.get("extrapolated"):
        aviso_extrapolacion = (
            f"\n> ⚠️ **Aviso de extrapolación**: el año solicitado "
            f"({resultado['anio_solicitado']}) es anterior a "
            f"{ANIO_MIN_IGRF_OFICIAL}. El motor usó los coeficientes "
            f"de {resultado['anio_efectivo']}-06-15. Los valores del "
            f"campo magnético **no representan la realidad histórica**.\n"
        )

    # ---- Tabla rápida de valores del campo ----
    tabla_campo = (
        "| Magnitud | Valor | Unidad |\n"
        "|---|---|---|\n"
        f"| Declinación D | {resultado['D']:+.3f} | grados (+E) |\n"
        f"| Inclinación I | {resultado['I']:+.3f} | grados (+abajo) |\n"
        f"| Intensidad horizontal H | {resultado['H']:.1f} | nT |\n"
        f"| Intensidad total F | {resultado['F']:.1f} | nT |\n"
        f"| Componente este Be | {resultado['Be']:+.1f} | nT |\n"
        f"| Componente norte Bn | {resultado['Bn']:+.1f} | nT |\n"
        f"| Componente vertical Bu | {resultado['Bu']:+.1f} | nT (+arriba) |\n"
    )

    # ---- Resumen de la serie temporal, si está ----
    seccion_temporal = ""
    if serie is not None and not serie.empty:
        d_min = serie["D"].min()
        d_max = serie["D"].max()
        anio_d_min = int(serie.loc[serie["D"].idxmin(), "anio"])
        anio_d_max = int(serie.loc[serie["D"].idxmax(), "anio"])
        seccion_temporal = (
            "\n## Variación temporal (en este punto)\n\n"
            f"La declinación magnética en el punto medio de la línea "
            f"varía entre **{d_min:+.2f}°** (año {anio_d_min}) y "
            f"**{d_max:+.2f}°** (año {anio_d_max}) en el rango "
            f"{int(serie['anio'].min())}–{int(serie['anio'].max())} d.C. "
            "Esto significa que una línea aparentemente alineada al "
            "norte magnético en una época puede no estarlo en otra: "
            "la deriva del polo magnético es lenta pero continua.\n"
        )

    # ---- Composición final ----
    return f"""# Reporte de análisis — {nombre}

**Generado**: {fecha_iso}
**Proyecto**: NAZCA GEOMAGNETIC SIGNAL ANALYZER (v1.0)

---

## Resumen ejecutivo

Una línea geométrica de **{resultado['distancia_m']:.1f} m** entre los
puntos `({resultado['lat1']:.5f}, {resultado['lon1']:.5f})` y
`({resultado['lat2']:.5f}, {resultado['lon2']:.5f})` apunta con un
azimut de **{resultado['azimut_linea']:.2f}°** respecto al norte
geográfico.

En el año **{resultado['anio_solicitado']} d.C.**, el norte magnético
local en ese punto se desviaba **{resultado['D']:+.2f}°** del norte
geográfico (declinación D).

**El ángulo entre la línea y el campo magnético es de
`{resultado['angulo_linea_campo']:.2f}°`**, lo que clasificamos como
**alineación {etiqueta_score.upper()}**.

{aviso_extrapolacion}
---

## Interpretación

{interpretacion}

---

## Datos geométricos

| Parámetro | Valor |
|---|---|
| Punto 1 (lat, lon) | ({resultado['lat1']:.6f}, {resultado['lon1']:.6f}) |
| Punto 2 (lat, lon) | ({resultado['lat2']:.6f}, {resultado['lon2']:.6f}) |
| Punto medio (lat, lon) | ({resultado['lat_medio']:.6f}, {resultado['lon_medio']:.6f}) |
| Distancia geodésica | {resultado['distancia_m']:.2f} m |
| Azimut geográfico | {resultado['azimut_linea']:.4f}° |
| Altitud usada | {resultado['altura_km']:.3f} km |

Método: punto medio **esférico (Bessel)**, azimut **Vincenty inverso
sobre WGS-84** vía `pyproj`.

---

## Campo geomagnético

Modelo: **IGRF-14** (vía `ppigrf`).
Año solicitado: **{resultado['anio_solicitado']}** ·
Año efectivo: **{resultado['anio_efectivo']}** ·
Extrapolado pre-1900: **{"Sí" if resultado.get('extrapolated') else "No"}**.

{tabla_campo}
{seccion_temporal}
---

## Cómo se clasifica el ángulo línea↔campo

| Rango | Etiqueta | Significado |
|---|---|---|
{_tabla_bandas_markdown()}

---

## Disclaimers

{DISCLAIMER_HIPOTESIS_CORTO}

- **Coordenadas de geoglifos**: precisión ±100 m (mapas abiertos).
- **IGRF-14**: cobertura oficial 1900–2030. Pre-1900 se clamps.
- **Línea bidireccional**: el ángulo se reduce a `[0°, 90°]` porque
  la línea no tiene polaridad (A→B = B→A).

---

*Reporte generado automáticamente por NAZCA GEOMAGNETIC SIGNAL ANALYZER.*
"""


# =====================================================================
# Helpers internos
# =====================================================================

def _tabla_bandas_markdown() -> str:
    """Construye las filas Markdown de la tabla de bandas de score."""
    descripciones = {
        "Fuerte":   "La línea apunta casi al norte magnético del año analizado.",
        "Moderada": "Alineación notable pero no exacta.",
        "Débil":    "Hay ángulo apreciable; la alineación es casual.",
        "Nula":     "No hay alineación significativa con el campo.",
    }
    limite_anterior = 0.0
    filas = []
    for limite, etiqueta, _color in BANDAS_SCORE:
        filas.append(
            f"| {limite_anterior:.0f}° – {limite:.0f}° | "
            f"**{etiqueta}** | {descripciones.get(etiqueta, '')} |"
        )
        limite_anterior = limite
    return "\n".join(filas)


def _interpretar_resultado(resultado: dict[str, Any], etiqueta: str) -> str:
    """Narrativa interpretativa según la fuerza de la alineación."""
    angulo = resultado.get("angulo_linea_campo", 90.0)
    azimut = resultado.get("azimut_linea", 0.0)
    D = resultado.get("D", 0.0)
    anio = resultado.get("anio_solicitado", 0)
    extrapolated = bool(resultado.get("extrapolated"))

    if etiqueta == "Fuerte":
        base = (
            f"La línea forma un ángulo de **sólo {angulo:.2f}°** con la "
            f"dirección del norte magnético en el año {anio}. Esto es "
            "una coincidencia llamativa: la línea está prácticamente "
            "alineada con el campo geomagnético de ese momento."
        )
    elif etiqueta == "Moderada":
        base = (
            f"La línea forma un ángulo de **{angulo:.2f}°** con el "
            f"norte magnético del año {anio}. Hay una alineación "
            "notable, aunque no exacta. Podría ser casualidad o un "
            "dato consistente con una hipótesis de orientación "
            "geomagnética intencional."
        )
    elif etiqueta == "Débil":
        base = (
            f"La línea forma un ángulo de **{angulo:.2f}°** con el "
            f"campo magnético del año {anio}. La diferencia es "
            "apreciable; cualquier alineación es probablemente "
            "casual a este nivel de tolerancia."
        )
    else:  # Nula
        base = (
            f"La línea está separada **{angulo:.2f}°** del norte "
            f"magnético del año {anio}. No hay alineación "
            "significativa con el campo geomagnético en este punto y "
            "este momento histórico."
        )

    contexto = (
        f"\n\nEn términos absolutos, la línea apunta a "
        f"{azimut:.2f}° desde el norte geográfico, mientras que el "
        f"norte magnético en ese año estaba a {D:+.2f}°. La hipótesis "
        "Nazca-geomagnética predeciría ángulos pequeños — pero recuerda "
        "que la hipótesis NO está validada científicamente."
    )

    if extrapolated:
        contexto += (
            "\n\n⚠️ Este resultado usa el campo magnético de "
            f"{ANIO_MIN_IGRF_OFICIAL} porque IGRF-14 no cubre el año "
            f"{anio} de forma oficial. Tómalo como referencia "
            "narrativa, no como dato científico."
        )

    return base + contexto
