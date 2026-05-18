"""
utils.py — Utilidades transversales del NAZCA GEOMAGNETIC SIGNAL ANALYZER.

Este módulo concentra todas las funciones auxiliares que NO dependen de
otros módulos del proyecto. Se construye primero porque el resto del
sistema (motor geomagnético, visualización y la app Streamlit) lo
consumen.

Responsabilidades:
    - Parsear coordenadas geográficas en distintos formatos.
    - Validar (de forma informativa, no bloqueante) si un punto cae
      dentro del polígono envolvente de la pampa de Nazca.
    - Formatear grados decimales en notación sexagesimal o cardinal.
    - Proveer un catálogo de líneas de muestra (geoglifos famosos +
      una línea sintética de validación).
    - Construir el DataFrame de resumen que se muestra al usuario.
    - Exportar el resultado del análisis a CSV y JSON, convirtiendo
      tipos numpy/pandas a tipos nativos antes de serializar.

Notas importantes:
    - Todo el texto orientado al usuario está en español.
    - Las funciones públicas reciben coordenadas en grados decimales
      (float). El parseo desde texto se hace explícitamente con
      parsear_coordenada().
"""

# -------------------- Imports estándar --------------------
import io
import json
import math
import re
from datetime import datetime, timezone
from typing import Any

# -------------------- Imports de terceros --------------------
import numpy as np
import pandas as pd

# -------------------- Imports locales --------------------
# Las constantes geográficas viven en `constants.py` para evitar
# duplicación. Re-exportamos aquí los nombres históricos para mantener
# compatibilidad con cualquier código externo que los importara.
from constants import (
    ADVERTENCIA_ZONA_NAZCA,
    CENTRO_NAZCA_LAT,
    CENTRO_NAZCA_LON,
    LATITUD_MAX_NAZCA,
    LATITUD_MIN_NAZCA,
    LONGITUD_MAX_NAZCA,
    LONGITUD_MIN_NAZCA,
)


# =====================================================================
# Sub-bloque 1 — Parseo de coordenadas
# =====================================================================

# Regex compilados a nivel de módulo para reusar y evitar recompilación.
# Se aceptan tres formatos en el siguiente orden de prioridad:
#   1. Sexagesimal: "14°43'00\"S" o "75°07'48\" W"
#   2. Decimal con hemisferio: "14.7167 S" o "75.13W"
#   3. Decimal con signo: "-14.7167" o "75.13"
_RE_SEXAGESIMAL = re.compile(
    r"""^\s*
        (?P<g>\d+(?:\.\d+)?)\s*[°ºd:]\s*       # grados
        (?:(?P<m>\d+(?:\.\d+)?)\s*['m:]\s*)?   # minutos (opcional)
        (?:(?P<s>\d+(?:\.\d+)?)\s*["s]?\s*)?   # segundos (opcional)
        (?P<hem>[NSEWnsew])?                   # hemisferio (opcional)
        \s*$""",
    re.VERBOSE,
)

_RE_DECIMAL_HEMISFERIO = re.compile(
    r"""^\s*
        (?P<val>[+-]?\d+(?:\.\d+)?)\s*
        (?P<hem>[NSEWnsew])
        \s*$""",
    re.VERBOSE,
)

_RE_DECIMAL_SIMPLE = re.compile(
    r"""^\s*(?P<val>[+-]?\d+(?:\.\d+)?)\s*$""",
    re.VERBOSE,
)


def parsear_coordenada(texto: str) -> float:
    """Convierte una cadena con una coordenada geográfica a grados decimales.

    Acepta los siguientes formatos:
        - Decimal con signo:        "-14.7167"
        - Decimal con hemisferio:   "14.7167 S", "75.13 W"
        - Sexagesimal:              "14°43'00\\"S"

    Hemisferios S (sur) y W (oeste) producen un valor NEGATIVO.

    Args:
        texto: cadena de entrada (se ignora espacios alrededor).

    Returns:
        Coordenada en grados decimales (float).

    Raises:
        ValueError: si el texto no coincide con ningún formato conocido.

    Ejemplo:
        >>> parsear_coordenada("14°43'00\\" S")
        -14.716666666666667
        >>> parsear_coordenada("-75.13")
        -75.13
    """
    if texto is None:
        raise ValueError("La coordenada no puede ser None.")

    # Normalizamos antes de intentar match: quitamos espacios extra.
    texto_normalizado = str(texto).strip()
    if not texto_normalizado:
        raise ValueError("La coordenada no puede estar vacía.")

    # 1) Sexagesimal — el más complejo, lo probamos primero porque
    # contiene los símbolos ° ' " que descartan los otros formatos.
    m = _RE_SEXAGESIMAL.match(texto_normalizado)
    if m and m.group("g") is not None and ("°" in texto_normalizado
                                           or "º" in texto_normalizado
                                           or "d" in texto_normalizado.lower()):
        grados = float(m.group("g"))
        minutos = float(m.group("m")) if m.group("m") else 0.0
        segundos = float(m.group("s")) if m.group("s") else 0.0
        valor = grados + minutos / 60.0 + segundos / 3600.0
        hemisferio = (m.group("hem") or "").upper()
        if hemisferio in ("S", "W"):
            valor = -valor
        return valor

    # 2) Decimal con hemisferio: "14.7167 S"
    m = _RE_DECIMAL_HEMISFERIO.match(texto_normalizado)
    if m:
        valor = float(m.group("val"))
        hemisferio = m.group("hem").upper()
        # Si el usuario ya puso signo y luego un hemisferio sur/oeste,
        # respetamos el hemisferio y forzamos el signo final.
        valor = abs(valor)
        if hemisferio in ("S", "W"):
            valor = -valor
        return valor

    # 3) Decimal con signo (o sin signo)
    m = _RE_DECIMAL_SIMPLE.match(texto_normalizado)
    if m:
        return float(m.group("val"))

    raise ValueError(
        f"Formato de coordenada no reconocido: {texto!r}. "
        "Formatos aceptados: '-14.7167', '14.7167 S', '14°43'00\"S'."
    )


# =====================================================================
# Sub-bloque 2 — Validación informativa de rango Nazca
# =====================================================================

def validar_rango_nazca(lat: float, lon: float) -> tuple[bool, str]:
    """Verifica si un punto cae dentro de la bounding box de la pampa de Nazca.

    Es una validación INFORMATIVA, no bloqueante. La aplicación funciona
    perfectamente para cualquier coordenada del planeta — esta función
    sólo sirve para avisar al usuario si está consultando un punto que
    obviamente NO es Nazca.

    Args:
        lat: latitud en grados decimales (sur negativo).
        lon: longitud en grados decimales (oeste negativo).

    Returns:
        Tupla (ok, mensaje):
            ok=True  → el punto está dentro de la caja Nazca.
            ok=False → fuera de la caja; mensaje explica qué pasa.
    """
    dentro_lat = LATITUD_MIN_NAZCA <= lat <= LATITUD_MAX_NAZCA
    dentro_lon = LONGITUD_MIN_NAZCA <= lon <= LONGITUD_MAX_NAZCA

    if dentro_lat and dentro_lon:
        return True, "El punto está dentro de la zona aproximada de la pampa de Nazca."

    # Construimos un mensaje específico según qué eje cae fuera.
    razones = []
    if not dentro_lat:
        razones.append(
            f"latitud {lat:.4f}° fuera del rango "
            f"[{LATITUD_MIN_NAZCA}°, {LATITUD_MAX_NAZCA}°]"
        )
    if not dentro_lon:
        razones.append(
            f"longitud {lon:.4f}° fuera del rango "
            f"[{LONGITUD_MIN_NAZCA}°, {LONGITUD_MAX_NAZCA}°]"
        )
    detalle = " · ".join(razones)
    mensaje = f"{ADVERTENCIA_ZONA_NAZCA} ({detalle})."
    return False, mensaje


# =====================================================================
# Sub-bloque 3 — Formateadores de presentación
# =====================================================================

def formatear_grados(valor: float, tipo: str = "lat") -> str:
    """Convierte un grado decimal a notación sexagesimal con hemisferio.

    Args:
        valor: coordenada en grados decimales.
        tipo:  'lat' produce sufijo N/S; 'lon' produce sufijo E/W.

    Returns:
        Cadena como "14°43'00.12\" S".

    Ejemplo:
        >>> formatear_grados(-14.7167, "lat")
        '14°43\\'00.12" S'
    """
    if tipo not in ("lat", "lon"):
        raise ValueError("tipo debe ser 'lat' o 'lon'.")

    # Determinamos hemisferio según signo y eje.
    if tipo == "lat":
        hemisferio = "N" if valor >= 0 else "S"
    else:
        hemisferio = "E" if valor >= 0 else "W"

    # Trabajamos siempre con la magnitud absoluta.
    absoluto = abs(valor)
    grados = int(math.floor(absoluto))
    resto_min = (absoluto - grados) * 60.0
    minutos = int(math.floor(resto_min))
    segundos = (resto_min - minutos) * 60.0

    return f"{grados:02d}°{minutos:02d}'{segundos:05.2f}\" {hemisferio}"


# Lista de los 16 puntos cardinales para formatear el azimut.
# Empieza en Norte (0°) y avanza en sentido horario cada 22.5°.
_PUNTOS_CARDINALES_16 = [
    "N", "NNE", "NE", "ENE",
    "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW",
    "W", "WNW", "NW", "NNW",
]


def formatear_azimut(deg: float) -> str:
    """Convierte un azimut en grados (0–360) a representación cardinal.

    Args:
        deg: azimut geográfico en grados (0° = norte, sentido horario).

    Returns:
        Cadena como "045.00° (NE)".
    """
    # Normalizamos a [0, 360) por si entra un valor fuera de rango.
    deg_normalizado = deg % 360.0
    # Cada sector cardinal cubre 22.5°; sumamos la mitad para redondear
    # al sector más cercano cuando dividimos por 22.5.
    indice = int((deg_normalizado + 11.25) // 22.5) % 16
    return f"{deg_normalizado:06.2f}° ({_PUNTOS_CARDINALES_16[indice]})"


# =====================================================================
# Sub-bloque 4 — Catálogo de líneas de muestra
# =====================================================================

def cargar_lineas_muestra() -> list[dict]:
    """Devuelve un catálogo de líneas/geoglifos de muestra.

    Las coordenadas son aproximaciones públicas tomadas de mapas
    abiertos (OpenStreetMap, Google Earth) con precisión del orden
    de ±100 m. Sirven como entrada lista-para-usar y como casos de
    prueba para que el usuario explore la aplicación sin tener que
    investigar coordenadas.

    El último elemento ("Pista Larga sintética") es un caso de
    validación: una línea perfectamente norte-sur cuyo azimut
    geodésico debe ser ≈ 0°.

    Returns:
        Lista de dicts con claves: nombre, descripcion, lat1, lon1,
        lat2, lon2.
    """
    return [
        {
            "nombre": "El Mono",
            "descripcion": "Geoglifo del mono (~93×58 m). Eje cola → cabeza.",
            "lat1": -14.7064, "lon1": -75.1389,
            "lat2": -14.7050, "lon2": -75.1376,
        },
        {
            "nombre": "El Colibrí",
            "descripcion": "Geoglifo del colibrí (~93 m). Eje pico → cola.",
            "lat1": -14.6921, "lon1": -75.1489,
            "lat2": -14.6929, "lon2": -75.1479,
        },
        {
            "nombre": "La Araña",
            "descripcion": "Geoglifo de la araña (~47 m). Eje cabeza → abdomen.",
            "lat1": -14.6943, "lon1": -75.1224,
            "lat2": -14.6947, "lon2": -75.1220,
        },
        {
            "nombre": "El Astronauta (Hombre Búho)",
            "descripcion": "Figura antropomorfa en ladera. Eje pies → cabeza.",
            "lat1": -14.7456, "lon1": -75.0794,
            "lat2": -14.7452, "lon2": -75.0794,
        },
        {
            "nombre": "Pista Larga (Línea recta N-S, sintética)",
            "descripcion": "Línea de validación: debe dar azimut ≈ 0°.",
            "lat1": -14.7300, "lon1": -75.1300,
            "lat2": -14.7100, "lon2": -75.1300,
        },
    ]


# =====================================================================
# Sub-bloque 5 — DataFrame de resumen
# =====================================================================

def construir_dataframe_resumen(resultado: dict) -> pd.DataFrame:
    """Construye un DataFrame de 2 columnas (Parámetro, Valor) con el resultado.

    Orden de filas:
        1) Geometría (puntos, punto medio, azimut, distancia)
        2) Configuración (año solicitado/efectivo, extrapolación, altitud)
        3) Campo magnético (Be, Bn, Bu, H, F, D, I)
        4) Interpretación (ángulo línea ↔ campo)

    Args:
        resultado: dict plano producido por analizar_linea_nazca().

    Returns:
        pandas.DataFrame con columnas ['Parámetro', 'Valor'].
    """
    filas: list[tuple[str, str]] = []

    # ---- (1) Geometría ----
    filas.append(("Punto 1 (lat)", formatear_grados(resultado["lat1"], "lat")))
    filas.append(("Punto 1 (lon)", formatear_grados(resultado["lon1"], "lon")))
    filas.append(("Punto 2 (lat)", formatear_grados(resultado["lat2"], "lat")))
    filas.append(("Punto 2 (lon)", formatear_grados(resultado["lon2"], "lon")))
    filas.append(
        ("Punto medio (lat)", formatear_grados(resultado["lat_medio"], "lat"))
    )
    filas.append(
        ("Punto medio (lon)", formatear_grados(resultado["lon_medio"], "lon"))
    )
    filas.append(
        ("Azimut geodésico de la línea", formatear_azimut(resultado["azimut_linea"]))
    )
    filas.append(
        ("Distancia entre puntos", f"{resultado['distancia_m']:.2f} m")
    )

    # ---- (2) Configuración ----
    filas.append(("Año solicitado", str(resultado["anio_solicitado"])))
    filas.append(("Año efectivo IGRF", str(resultado["anio_efectivo"])))
    filas.append(
        ("¿Extrapolación pre-1900?",
         "Sí (datos clamped a 1900)" if resultado["extrapolated"] else "No")
    )
    filas.append(("Altitud usada (km)", f"{resultado['altura_km']:.3f}"))

    # ---- (3) Campo magnético ----
    filas.append(("B este (Be)", f"{resultado['Be']:.2f} nT"))
    filas.append(("B norte (Bn)", f"{resultado['Bn']:.2f} nT"))
    filas.append(("B vertical (Bu, + arriba)", f"{resultado['Bu']:.2f} nT"))
    filas.append(("Intensidad horizontal (H)", f"{resultado['H']:.2f} nT"))
    filas.append(("Intensidad total (F)", f"{resultado['F']:.2f} nT"))
    filas.append(("Declinación (D)", f"{resultado['D']:+.3f}°"))
    filas.append(("Inclinación (I)", f"{resultado['I']:+.3f}°"))

    # ---- (4) Interpretación ----
    filas.append(
        ("Ángulo línea ↔ campo magnético",
         f"{resultado['angulo_linea_campo']:.3f}° (rango [0°, 90°])")
    )

    return pd.DataFrame(filas, columns=["Parámetro", "Valor"])


# =====================================================================
# Sub-bloque 6 — Helpers de serialización
# =====================================================================

def _serializar_valor(valor: Any) -> Any:
    """Convierte tipos numpy/pandas/datetime a tipos nativos serializables.

    Función auxiliar privada usada por exportar_json() y por la
    serialización de la serie temporal. Cubre los casos que el
    JSON encoder estándar de Python NO sabe manejar.

    Args:
        valor: cualquier valor escalar o contenedor sencillo.

    Returns:
        Versión equivalente compuesta únicamente de tipos JSON-safe.
    """
    # Booleanos numpy → bool nativo (debe ir antes de int, porque
    # np.bool_ también es subclase numérica en algunas versiones).
    if isinstance(valor, (np.bool_, bool)):
        return bool(valor)
    # Enteros numpy → int nativo.
    if isinstance(valor, (np.integer,)):
        return int(valor)
    # Flotantes numpy → float nativo (con manejo de NaN).
    if isinstance(valor, (np.floating,)):
        return float(valor) if not np.isnan(valor) else None
    # Arrays numpy → lista Python.
    if isinstance(valor, np.ndarray):
        return [_serializar_valor(x) for x in valor.tolist()]
    # Timestamps pandas → ISO 8601.
    if isinstance(valor, pd.Timestamp):
        return valor.isoformat()
    # datetime estándar → ISO 8601.
    if isinstance(valor, datetime):
        return valor.isoformat()
    # Diccionarios y listas → recursión.
    if isinstance(valor, dict):
        return {k: _serializar_valor(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_serializar_valor(x) for x in valor]
    # Floats nativos con NaN explícito.
    if isinstance(valor, float) and math.isnan(valor):
        return None
    # Resto de tipos nativos (str, int, None, bool) pasan tal cual.
    return valor


# =====================================================================
# Sub-bloque 7 — Exportadores CSV / JSON
# =====================================================================

def exportar_csv(resultado: dict, serie: pd.DataFrame | None = None) -> bytes:
    """Exporta el análisis a CSV con formato híbrido (metadatos + tabla).

    Estructura del archivo:
        # NAZCA GEOMAGNETIC SIGNAL ANALYZER — Exportación CSV
        # Generado: <ISO 8601>
        # Año solicitado: 2025
        # Año efectivo: 2025
        ...
        <línea en blanco>
        Parámetro,Valor
        ...filas del resumen...
        <línea en blanco>
        # Serie temporal (si se proporcionó)
        anio,anio_efectivo,extrapolated,D,I,H,F,Be,Bn,Bu
        ...

    Args:
        resultado: dict producido por analizar_linea_nazca().
        serie:     DataFrame opcional con la serie temporal completa.

    Returns:
        Bytes del CSV codificados en UTF-8 (con BOM para compatibilidad
        con Excel en Windows).
    """
    buffer = io.StringIO()

    # ---- Encabezado de metadatos como comentarios ----
    buffer.write("# NAZCA GEOMAGNETIC SIGNAL ANALYZER — Exportación CSV\n")
    buffer.write(f"# Generado: {datetime.now(timezone.utc).isoformat()}\n")
    buffer.write(f"# Año solicitado: {resultado['anio_solicitado']}\n")
    buffer.write(f"# Año efectivo IGRF: {resultado['anio_efectivo']}\n")
    buffer.write(f"# Extrapolación pre-1900: {bool(resultado['extrapolated'])}\n")
    buffer.write(
        f"# Punto 1: ({resultado['lat1']:.6f}, {resultado['lon1']:.6f})\n"
    )
    buffer.write(
        f"# Punto 2: ({resultado['lat2']:.6f}, {resultado['lon2']:.6f})\n"
    )
    buffer.write("\n")

    # ---- Tabla de resumen ----
    df_resumen = construir_dataframe_resumen(resultado)
    df_resumen.to_csv(buffer, index=False)

    # ---- Serie temporal opcional ----
    if serie is not None and not serie.empty:
        buffer.write("\n# Serie temporal\n")
        serie.to_csv(buffer, index=False)

    # BOM UTF-8 para que Excel detecte el encoding automáticamente.
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def exportar_json(resultado: dict, serie: pd.DataFrame | None = None) -> bytes:
    """Exporta el análisis a JSON estructurado.

    Estructura:
        {
            "meta": { generado, version, fuente },
            "resultado": { ...todo el dict plano... },
            "serie_temporal": [ {anio, D, I, F, ...}, ... ]   (opcional)
        }

    Convierte todos los tipos numpy/pandas a tipos nativos vía
    _serializar_valor() antes de pasar al json.dumps().

    Args:
        resultado: dict producido por analizar_linea_nazca().
        serie:     DataFrame opcional con la serie temporal completa.

    Returns:
        Bytes del JSON codificados en UTF-8.
    """
    payload: dict[str, Any] = {
        "meta": {
            "generado": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "fuente": "NAZCA GEOMAGNETIC SIGNAL ANALYZER — IGRF-14 / WGS-84",
        },
        "resultado": _serializar_valor(resultado),
    }

    if serie is not None and not serie.empty:
        # to_dict(orient='records') produce una lista de filas-diccionario;
        # luego _serializar_valor() limpia los tipos numpy.
        payload["serie_temporal"] = _serializar_valor(
            serie.to_dict(orient="records")
        )

    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


# =====================================================================
# Sub-bloque 8 — Carga de CSV del usuario
# =====================================================================

# Columnas mínimas que un CSV de líneas debe contener.
COLUMNAS_CSV_REQUERIDAS: tuple[str, ...] = (
    "nombre", "lat1", "lon1", "lat2", "lon2",
)
COLUMNAS_CSV_OPCIONALES: tuple[str, ...] = ("descripcion",)


def parsear_csv_lineas(archivo) -> tuple[pd.DataFrame | None, str]:
    """Parsea un CSV subido por el usuario con un catálogo de líneas.

    Formato esperado (columnas mínimas):
        nombre, lat1, lon1, lat2, lon2
    Columna opcional:
        descripcion

    Args:
        archivo: file-like object (typically `st.file_uploader`'s return).

    Returns:
        Tupla (df, mensaje):
            df = DataFrame normalizado con las columnas esperadas.
            df = None si hay error; mensaje describe el problema.
    """
    if archivo is None:
        return None, "Aún no se ha subido ningún archivo CSV."

    try:
        df = pd.read_csv(archivo)
    except Exception as exc:  # pragma: no cover — pandas tiene muchas variantes
        return None, f"No se pudo leer el CSV: {exc}"

    # Normalizamos nombres de columnas para tolerar mayúsculas/espacios.
    df.columns = [c.strip().lower() for c in df.columns]

    # Aceptamos también nombres en inglés (compat con el repo GPT).
    sinonimos = {
        "name": "nombre",
        "start_lat": "lat1", "start_lon": "lon1",
        "end_lat": "lat2",   "end_lon": "lon2",
        "description": "descripcion",
    }
    df.rename(columns=sinonimos, inplace=True)

    faltantes = [c for c in COLUMNAS_CSV_REQUERIDAS if c not in df.columns]
    if faltantes:
        return None, (
            "Faltan columnas obligatorias en el CSV: "
            f"{', '.join(faltantes)}. Esperadas: "
            f"{', '.join(COLUMNAS_CSV_REQUERIDAS)} "
            "(la columna 'descripcion' es opcional)."
        )

    # Rellena descripcion si no estaba.
    if "descripcion" not in df.columns:
        df["descripcion"] = ""

    # Coerciona los tipos numéricos para evitar sustos en number_input.
    for columna in ("lat1", "lon1", "lat2", "lon2"):
        df[columna] = pd.to_numeric(df[columna], errors="coerce")

    # Descarta filas con coordenadas inválidas tras coerción.
    antes = len(df)
    df = df.dropna(subset=["lat1", "lon1", "lat2", "lon2"]).reset_index(drop=True)
    descartadas = antes - len(df)

    if df.empty:
        return None, "Tras validar, no quedó ninguna línea utilizable."

    mensaje = f"CSV cargado: {len(df)} líneas válidas."
    if descartadas:
        mensaje += f" Se descartaron {descartadas} filas con coordenadas inválidas."
    return df[list(COLUMNAS_CSV_REQUERIDAS) + ["descripcion"]], mensaje


def linea_desde_dataframe(df: pd.DataFrame, nombre: str) -> dict:
    """Extrae una línea (por nombre) del DataFrame de catálogo.

    Args:
        df: DataFrame con columnas nombre, lat1, lon1, lat2, lon2, descripcion.
        nombre: valor exacto de la columna 'nombre' a localizar.

    Returns:
        dict con las claves nombre, descripcion, lat1, lon1, lat2, lon2.

    Raises:
        ValueError: si `nombre` no existe en el DataFrame.
    """
    matches = df[df["nombre"] == nombre]
    if matches.empty:
        raise ValueError(f"No se encontró la línea {nombre!r} en el catálogo.")
    fila = matches.iloc[0]
    return {
        "nombre": str(fila["nombre"]),
        "descripcion": str(fila.get("descripcion", "")),
        "lat1": float(fila["lat1"]),
        "lon1": float(fila["lon1"]),
        "lat2": float(fila["lat2"]),
        "lon2": float(fila["lon2"]),
    }
