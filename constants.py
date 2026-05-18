"""
constants.py — Constantes compartidas del proyecto.

Centraliza valores que se reutilizan en varios módulos: límites
geográficos, configuración por defecto, etiquetas de clasificación
del score, textos de disclaimer y paleta de colores. Tener todo en
un solo lugar facilita ajustes rápidos sin tocar lógica.
"""

from __future__ import annotations


# =====================================================================
# Bounding box informativa de la pampa de Nazca
# =====================================================================
LATITUD_MIN_NAZCA: float = -15.2
LATITUD_MAX_NAZCA: float = -14.2
LONGITUD_MIN_NAZCA: float = -75.6
LONGITUD_MAX_NAZCA: float = -74.6

CENTRO_NAZCA_LAT: float = -14.7167
CENTRO_NAZCA_LON: float = -75.1300

ZOOM_MAPA_DEFECTO: int = 16


# =====================================================================
# Rango temporal soportado
# =====================================================================
# La aplicación SOPORTA consultas desde 500 d.C. para mantener la
# coherencia narrativa con la hipótesis (líneas trazadas hace ~1500
# años). Internamente, IGRF-14 sólo es válido a partir de 1900, de modo
# que cualquier año < 1900 se clamps a 1900-06-15 y se marca como
# extrapolación. La UI muestra esto explícitamente al usuario.
ANIO_MIN_HISTORICO: int = 500
ANIO_MAX_HISTORICO: int = 2025
ANIO_MIN_IGRF_OFICIAL: int = 1900
ANIO_MAX_IGRF_OFICIAL: int = 2030
ANIO_DEFECTO: int = 2025

ALTITUD_NAZCA_KM_DEFECTO: float = 0.4
PASO_SERIE_DEFECTO: int = 25
PASO_SERIE_MIN: int = 1
PASO_SERIE_MAX: int = 200


# =====================================================================
# Clasificación del ángulo línea ↔ campo magnético
# =====================================================================
# Bandas para comunicar visualmente la "fuerza" de la alineación.
# La fuente teórica es arbitraria pero ampliamente usada en estudios
# de orientación: < 5° es ya difícilmente atribuible al azar para una
# línea individual; > 30° se considera no alineada.
#
# Cada tupla: (límite_superior_exclusivo, etiqueta, color_hex).
# El primer rango que incluya el ángulo determina la clasificación.
BANDAS_SCORE: list[tuple[float, str, str]] = [
    (5.0,  "Fuerte",   "#166534"),  # verde oscuro
    (15.0, "Moderada", "#65A30D"),  # verde lima
    (30.0, "Débil",    "#CA8A04"),  # ámbar
    (90.0, "Nula",     "#991B1B"),  # rojo oscuro
]

# Ancho del eje X del score chart (recortado para que las bandas se
# vean cómodas; un ángulo > 45° ya se consideraría "nada alineado").
SCORE_CHART_X_MAX: float = 45.0


def clasificar_score(angulo_deg: float | None) -> tuple[str, str]:
    """Devuelve la etiqueta y color para un ángulo línea↔campo.

    Args:
        angulo_deg: ángulo en grados (∈ [0, 90]) o None.

    Returns:
        Tupla (etiqueta, color_hex). Si la entrada es None devuelve
        ("No disponible", color gris).
    """
    if angulo_deg is None:
        return ("No disponible", "#6B7280")
    for limite, etiqueta, color in BANDAS_SCORE:
        if angulo_deg < limite:
            return (etiqueta, color)
    return ("Nula", "#991B1B")


# =====================================================================
# Textos reutilizables
# =====================================================================
DISCLAIMER_HIPOTESIS_CORTO: str = (
    "Esta es una hipótesis especulativa y narrativa. La matemática "
    "(WGS-84 + IGRF-14) es estándar geofísica; la conexión Nazca-"
    "geomagnética NO está revisada por pares."
)

DISCLAIMER_HIPOTESIS_LARGO: str = (
    "Hipótesis especulativa (inspirada en *Steins;Gate*): algunas "
    "Líneas de Nazca podrían estar alineadas con el campo "
    "geomagnético local, como si fueran 'antenas' o 'receptores' "
    "grabados en el suelo hace ~1500 años. Esta aplicación calcula "
    "el ángulo entre una línea de tu elección y la dirección del "
    "norte magnético en el año que selecciones (500 d.C. – 2025). "
    "**La hipótesis es narrativa, no académica.** Lo único riguroso "
    "aquí es la matemática del cálculo: azimut geodésico WGS-84 "
    "(Vincenty) + modelo IGRF-14 (armónicos esféricos)."
)

AVISO_EXTRAPOLACION_PRE_1900: str = (
    "El año seleccionado es **anterior a 1900**, fuera del rango "
    "oficial de IGRF-14 (1900–2030). El motor usará los coeficientes "
    "de 1900-06-15 (clamping). Las componentes del campo "
    "**NO representan la realidad pre-1900** — es una "
    "**extrapolación artística**, no científica. Para rigor "
    "paleomagnético usa modelos específicos como CALS10k.2 o "
    "ArchKalmag14k."
)

ADVERTENCIA_ZONA_NAZCA: str = (
    "El centroide de la línea cae fuera de la zona habitual de la "
    "pampa de Nazca. El análisis sigue siendo matemáticamente "
    "válido, pero la hipótesis del proyecto pierde su sentido "
    "narrativo fuera del sitio arqueológico."
)


# =====================================================================
# Paleta visual (consistente con .streamlit/config.toml)
# =====================================================================
COLOR_PRIMARIO: str = "#E25822"           # naranja ocre Nazca
COLOR_LINEA: str = "#E63946"              # rojo línea geoglifo
COLOR_CAMPO: str = "#457B9D"              # azul norte magnético
COLOR_PUNTO_MEDIO: str = "#264653"        # azul oscuro punto medio
COLOR_PUNTO_INICIO: str = "#2A9D8F"       # verde turquesa
COLOR_PUNTO_FIN: str = "#E76F51"          # naranja tostado
COLOR_TEXTO: str = "#F5E6D3"              # marfil
COLOR_FONDO_TRANSPARENTE: str = "rgba(0,0,0,0)"
COLOR_GRID: str = "rgba(245, 230, 211, 0.15)"
