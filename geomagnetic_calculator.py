"""
geomagnetic_calculator.py — Motor matemático del proyecto.

Este módulo concentra TODA la matemática del NAZCA GEOMAGNETIC SIGNAL
ANALYZER. Sólo depende de librerías externas (numpy, pandas, ppigrf,
pyproj). No conoce ni a Streamlit, ni a Folium, ni a Plotly — eso le
permite ser probado y reutilizado en otros contextos (scripts batch,
notebooks, tests).

Funciones principales:
    - calcular_azimut_geodesico(): azimut WGS-84 entre dos puntos.
    - calcular_punto_medio():      punto medio esférico (Bessel).
    - obtener_campo_magnetico():   vector B en (lat, lon, h, año) con IGRF-14.
    - calcular_declinacion_inclinacion(): D, I, H, F a partir de Be/Bn/Bu.
    - calcular_angulo_linea_campo():  reducción bidireccional en [0°, 90°].
    - analizar_linea_nazca():      pipeline completo (fachada pública).
    - calcular_serie_temporal():   DataFrame con D, I, H, F vs año.

Nota crítica sobre IGRF-14:
    El modelo IGRF-14 está oficialmente definido para 1900–2030. Para
    años anteriores, esta implementación NO extrapola hacia atrás
    (sería pura especulación): clampa el año a 1900-06-15, retorna los
    valores válidos en esa fecha, y marca el resultado con
    extrapolated=True. La UI debe avisar al usuario.

Nota crítica sobre pyproj:
    pyproj.Geod.inv(lon1, lat1, lon2, lat2) — el ORDEN es (lon, lat),
    NO (lat, lon). Es un error recurrente. Documentado en cada uso.
"""

# -------------------- Imports estándar --------------------
import math
from datetime import datetime
from typing import Any

# -------------------- Imports de terceros --------------------
import numpy as np
import pandas as pd
import ppigrf
import pyproj

# -------------------- Imports locales --------------------
from constants import clasificar_score


# =====================================================================
# CONSTANTES
# =====================================================================

# Año mínimo oficial de IGRF-14. Consultas anteriores serán clamped.
ANIO_MINIMO_IGRF: int = 1900

# Altitud media aproximada de la pampa de Nazca sobre el nivel del mar.
# IGRF requiere altura en KILÓMETROS.
ALTITUD_NAZCA_KM: float = 0.4

# Instancia única de pyproj.Geod reutilizada en todo el módulo.
# Construir un Geod tiene costo, así que lo creamos una sola vez.
_GEODESICO_WGS84 = pyproj.Geod(ellps="WGS84")


# =====================================================================
# Sub-bloque 1 — Geometría de la línea
# =====================================================================

def calcular_azimut_geodesico(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> tuple[float, float]:
    """Azimut geodésico WGS-84 y distancia entre dos puntos.

    Internamente delega en pyproj.Geod(ellps='WGS84').inv(), que
    implementa el algoritmo de Vincenty inverso sobre el elipsoide
    WGS-84.

    ⚠️  pyproj usa el orden (lon, lat) — el OPUESTO de la convención
    humana (lat, lon). Por eso pasamos lon1 antes que lat1.

    Args:
        lat1, lon1: punto de partida en grados decimales.
        lat2, lon2: punto de destino en grados decimales.

    Returns:
        Tupla (azimut_deg, distancia_m):
            azimut_deg ∈ [0, 360), 0° = norte, sentido horario.
            distancia_m en metros sobre el elipsoide WGS-84.

    Ejemplo:
        >>> calcular_azimut_geodesico(-14.73, -75.13, -14.71, -75.13)
        (0.0, 2212.0...)   # línea N-S sintética
    """
    # ¡ATENCIÓN! pyproj recibe (lon, lat). Es el error más común.
    azimut, _backazimut, distancia = _GEODESICO_WGS84.inv(
        lons1=lon1, lats1=lat1,
        lons2=lon2, lats2=lat2,
    )

    # pyproj devuelve el azimut en (-180, 180]; normalizamos a [0, 360).
    azimut_normalizado = azimut % 360.0
    return azimut_normalizado, float(distancia)


def calcular_punto_medio(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> tuple[float, float]:
    """Punto medio esférico entre dos coordenadas (fórmula de Bessel).

    Usa vectores cartesianos sobre la esfera unitaria. Para líneas
    cortas (<2 km), el error vs un cálculo elipsoidal verdadero es
    < 1 m, completamente despreciable para nuestro caso de uso.

    Args:
        lat1, lon1, lat2, lon2: extremos de la línea en grados.

    Returns:
        Tupla (lat_medio, lon_medio) en grados decimales. La longitud
        se normaliza al rango (-180, 180].

    Ejemplo:
        >>> calcular_punto_medio(-14.73, -75.13, -14.71, -75.13)
        (-14.72..., -75.13)
    """
    # Convertimos a radianes.
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    lam1 = math.radians(lon1)
    lam2 = math.radians(lon2)
    delta_lam = lam2 - lam1

    # Coordenadas cartesianas sobre la esfera unitaria del punto 2
    # vistas desde el punto 1 (sólo necesitamos Bx, By).
    bx = math.cos(phi2) * math.cos(delta_lam)
    by = math.cos(phi2) * math.sin(delta_lam)

    # Latitud del punto medio.
    phi_m = math.atan2(
        math.sin(phi1) + math.sin(phi2),
        math.sqrt((math.cos(phi1) + bx) ** 2 + by ** 2),
    )
    # Longitud del punto medio.
    lam_m = lam1 + math.atan2(by, math.cos(phi1) + bx)

    # Normalizamos lon a (-180, 180].
    lat_medio = math.degrees(phi_m)
    lon_medio = ((math.degrees(lam_m) + 540.0) % 360.0) - 180.0
    return lat_medio, lon_medio


# =====================================================================
# Sub-bloque 2 — Campo geomagnético (IGRF-14)
# =====================================================================

def _desempaquetar_escalar(valor: Any) -> float:
    """Convierte un escalar/array de ppigrf en un float nativo.

    ppigrf.igrf() devuelve arrays numpy incluso para inputs escalares
    (shape (1, 1) o similar). Necesitamos un float plano para guardarlo
    en el dict de resultado y poder exportar a JSON sin sustos.
    """
    return float(np.asarray(valor).ravel()[0])


def obtener_campo_magnetico(
    lat: float,
    lon: float,
    anio: int,
    altura_km: float = ALTITUD_NAZCA_KM,
) -> dict[str, Any]:
    """Calcula el vector del campo geomagnético terrestre en (lat, lon, h, año).

    Si `anio < 1900`, IGRF-14 NO está oficialmente definido. En lugar
    de extrapolar (lo que sería pura especulación sin respaldo
    científico), clampa el año a 1900-06-15, calcula los valores
    para esa fecha, y marca el resultado con extrapolated=True para
    que la UI pueda advertir al usuario.

    Args:
        lat: latitud en grados (sur negativo).
        lon: longitud en grados (oeste negativo).
        anio: año calendario solicitado por el usuario.
        altura_km: altitud sobre el geoide en kilómetros.

    Returns:
        Dict con las claves:
            Be, Bn, Bu: componentes del vector campo en nT
                (este, norte, vertical+arriba).
            D: declinación en grados (+E).
            I: inclinación en grados (+abajo).
            H: intensidad horizontal en nT.
            F: intensidad total en nT.
            extrapolated: bool — True si el año fue clamped.
            anio_efectivo: int — el año realmente usado en el cálculo.

    Ejemplo:
        >>> r = obtener_campo_magnetico(-14.7167, -75.13, 2025)
        >>> -5 < r['D'] < -3
        True
    """
    # ---- Clamp pre-1900 ----
    if anio < ANIO_MINIMO_IGRF:
        anio_efectivo = ANIO_MINIMO_IGRF
        extrapolated = True
    else:
        anio_efectivo = int(anio)
        extrapolated = False

    # Mid-year: usamos junio 15 como representante del año.
    fecha = datetime(anio_efectivo, 6, 15)

    # Llamada al motor IGRF-14. ppigrf espera (lon, lat, h, date) y
    # devuelve (Be, Bn, Bu) en nT — incluso con inputs escalares
    # retorna arrays, por eso desempaquetamos con _desempaquetar_escalar.
    Be_arr, Bn_arr, Bu_arr = ppigrf.igrf(lon, lat, altura_km, fecha)
    Be = _desempaquetar_escalar(Be_arr)
    Bn = _desempaquetar_escalar(Bn_arr)
    Bu = _desempaquetar_escalar(Bu_arr)

    # Derivamos D, I, H, F a partir de las componentes.
    D, I, H, F = calcular_declinacion_inclinacion(Be, Bn, Bu)

    return {
        "Be": Be, "Bn": Bn, "Bu": Bu,
        "D": D, "I": I, "H": H, "F": F,
        "extrapolated": extrapolated,
        "anio_efectivo": anio_efectivo,
    }


def calcular_declinacion_inclinacion(
    Be: float, Bn: float, Bu: float
) -> tuple[float, float, float, float]:
    """Calcula declinación, inclinación e intensidades a partir de Be/Bn/Bu.

    Convenciones (estándar IAGA):
        - Be > 0  : componente este.
        - Bn > 0  : componente norte.
        - Bu > 0  : componente HACIA ARRIBA (zenit local).
        - D  > 0  : norte magnético al ESTE del norte geográfico.
        - I  > 0  : el vector apunta HACIA ABAJO (hemisferio magnético norte).

    Fórmulas:
        H = √(Be² + Bn²)
        F = √(H² + Bu²)
        D = atan2(Be, Bn)         (en grados)
        I = atan2(-Bu, H)         (en grados)
                  ^^^
                  El signo menos es necesario porque Bu apunta arriba
                  pero la inclinación se mide positiva hacia abajo.

    Args:
        Be, Bn, Bu: componentes del campo en nanoTeslas.

    Returns:
        Tupla (D, I, H, F).
    """
    H = math.sqrt(Be * Be + Bn * Bn)
    F = math.sqrt(H * H + Bu * Bu)
    D = math.degrees(math.atan2(Be, Bn))

    # Si H = 0 estaríamos exactamente en un polo magnético; evitamos
    # el atan2(x, 0) ambiguo retornando 0 — caso impracticable para
    # Nazca pero matemáticamente robusto.
    I = math.degrees(math.atan2(-Bu, H)) if H > 0.0 else 0.0

    return D, I, H, F


# =====================================================================
# Sub-bloque 3 — Núcleo de la hipótesis
# =====================================================================

def calcular_angulo_linea_campo(
    azimut_linea: float, declinacion: float
) -> float:
    """Ángulo entre una línea geométrica y la dirección del campo magnético.

    El núcleo de la hipótesis Nazca-geomagnética. Una LÍNEA (no un
    rayo) no tiene polaridad: la línea de A a B es la misma que la
    línea de B a A. Por eso reducimos el ángulo al rango [0°, 90°].

    Procedimiento:
        1. Diferencia bruta entre azimut de la línea y declinación.
        2. Módulo 180° (no 360°, porque la línea es bidireccional).
        3. Plegado a [0°, 90°] tomando min(δ, 180°-δ).

    Resultado:
        0°  → la línea apunta exactamente al norte magnético local.
        45° → línea diagonal al campo.
        90° → la línea es perpendicular al campo magnético.

    Args:
        azimut_linea: azimut de la línea en grados (0–360).
        declinacion:  declinación magnética en grados (D).

    Returns:
        Ángulo en grados, en el rango [0, 90].

    Ejemplo:
        >>> calcular_angulo_linea_campo(0.0, -4.0)
        4.0
        >>> calcular_angulo_linea_campo(90.0, -4.0)
        86.0
    """
    delta = (azimut_linea - declinacion) % 180.0
    # min(δ, 180-δ) reduce al rango [0, 90] aprovechando la
    # simetría: 170° y 10° representan el mismo ángulo geométrico
    # cuando la línea no tiene dirección preferente.
    return min(delta, 180.0 - delta)


# =====================================================================
# Sub-bloque 4 — Fachada pública (pipeline completo)
# =====================================================================

def analizar_linea_nazca(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    anio: int,
    altura_km: float = ALTITUD_NAZCA_KM,
) -> dict[str, Any]:
    """Pipeline completo: geometría + campo + ángulo final.

    Combina las funciones anteriores en un solo call:
        1. Calcula azimut y distancia de la línea.
        2. Calcula el punto medio (donde se evalúa el campo).
        3. Consulta IGRF-14 en (punto_medio, año, altura).
        4. Calcula el ángulo línea ↔ campo (reducción bidireccional).
        5. Empaqueta TODO en un dict PLANO (sin niveles anidados) para
           facilitar exportación a CSV / DataFrame.

    Args:
        lat1, lon1, lat2, lon2: extremos de la línea (grados decimales).
        anio: año calendario (500–2025; pre-1900 será clamped).
        altura_km: altitud sobre el geoide en kilómetros.

    Returns:
        Dict plano con las siguientes claves:
            lat1, lon1, lat2, lon2:        entrada original
            lat_medio, lon_medio:          punto medio
            azimut_linea:                  azimut geodésico en grados
            distancia_m:                   distancia en metros
            altura_km:                     altura usada (eco)
            anio_solicitado:               año pedido por el usuario
            anio_efectivo:                 año realmente consultado a IGRF
            extrapolated:                  True si se clampó a 1900
            Be, Bn, Bu:                    componentes del campo (nT)
            D, I, H, F:                    valores derivados
            angulo_linea_campo:            ángulo final en [0°, 90°]
    """
    # Paso 1: azimut + distancia.
    azimut, distancia = calcular_azimut_geodesico(lat1, lon1, lat2, lon2)

    # Paso 2: punto medio sobre el que evaluamos el campo.
    lat_m, lon_m = calcular_punto_medio(lat1, lon1, lat2, lon2)

    # Paso 3: campo geomagnético en ese punto y año.
    campo = obtener_campo_magnetico(lat_m, lon_m, anio, altura_km)

    # Paso 4: ángulo final (la métrica clave del proyecto).
    angulo = calcular_angulo_linea_campo(azimut, campo["D"])

    # Paso 4b: clasificación cualitativa para la UI (Fuerte/Moderada/...).
    score_etiqueta, score_color = clasificar_score(angulo)

    # Paso 5: dict plano. Devolver una estructura plana evita el típico
    # dolor de pd.DataFrame con dicts anidados y facilita el export CSV.
    return {
        # Geometría de entrada
        "lat1": float(lat1), "lon1": float(lon1),
        "lat2": float(lat2), "lon2": float(lon2),
        # Geometría derivada
        "lat_medio": lat_m, "lon_medio": lon_m,
        "azimut_linea": azimut,
        "distancia_m": distancia,
        "altura_km": float(altura_km),
        # Año / extrapolación
        "anio_solicitado": int(anio),
        "anio_efectivo": campo["anio_efectivo"],
        "extrapolated": campo["extrapolated"],
        # Campo geomagnético
        "Be": campo["Be"], "Bn": campo["Bn"], "Bu": campo["Bu"],
        "D": campo["D"], "I": campo["I"],
        "H": campo["H"], "F": campo["F"],
        # Métrica clave de la hipótesis + clasificación cualitativa
        "angulo_linea_campo": angulo,
        "score_etiqueta": score_etiqueta,
        "score_color": score_color,
    }


# =====================================================================
# Sub-bloque 5 — Serie temporal
# =====================================================================

def calcular_serie_temporal(
    lat: float,
    lon: float,
    anio_inicio: int,
    anio_fin: int,
    paso: int = 10,
    altura_km: float = ALTITUD_NAZCA_KM,
) -> pd.DataFrame:
    """Calcula la evolución del campo geomagnético en un punto fijo.

    Itera años desde `anio_inicio` hasta `anio_fin` con el paso dado.
    Si `(anio_fin - anio_inicio)` no es múltiplo del paso, asegura
    que `anio_fin` se incluya como último punto para que el eje del
    gráfico llegue hasta el año seleccionado por el usuario.

    Args:
        lat, lon: punto de evaluación (típicamente el punto medio).
        anio_inicio: primer año del barrido (puede ser pre-1900).
        anio_fin:    último año del barrido.
        paso:        salto entre años consecutivos.
        altura_km:   altitud para IGRF.

    Returns:
        pandas.DataFrame con columnas:
            anio, anio_efectivo, extrapolated, D, I, H, F, Be, Bn, Bu
    """
    if anio_inicio > anio_fin:
        raise ValueError("anio_inicio debe ser ≤ anio_fin.")
    if paso <= 0:
        raise ValueError("paso debe ser > 0.")

    # Construimos la lista de años. Aseguramos anio_fin como último
    # punto aunque no sea múltiplo del paso (clave para el gráfico).
    anios = list(range(anio_inicio, anio_fin + 1, paso))
    if anios[-1] != anio_fin:
        anios.append(anio_fin)

    filas: list[dict[str, Any]] = []
    for a in anios:
        campo = obtener_campo_magnetico(lat, lon, a, altura_km)
        filas.append({
            "anio": int(a),
            "anio_efectivo": campo["anio_efectivo"],
            "extrapolated": bool(campo["extrapolated"]),
            "D": campo["D"],
            "I": campo["I"],
            "H": campo["H"],
            "F": campo["F"],
            "Be": campo["Be"],
            "Bn": campo["Bn"],
            "Bu": campo["Bu"],
        })

    return pd.DataFrame(filas)
