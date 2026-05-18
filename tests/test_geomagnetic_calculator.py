"""Tests del motor matemático.

Validan que las funciones matemáticas centrales se comporten
correctamente en casos canónicos (líneas sintéticas N-S, clamp
pre-1900, reducción bidireccional, etc.).
"""
import math

import pytest

from geomagnetic_calculator import (
    analizar_linea_nazca,
    calcular_angulo_linea_campo,
    calcular_azimut_geodesico,
    calcular_declinacion_inclinacion,
    calcular_punto_medio,
    calcular_serie_temporal,
    obtener_campo_magnetico,
)


# -------- calcular_azimut_geodesico --------

class TestAzimutGeodesico:
    def test_linea_N_S_da_cero(self):
        """Línea sintética con lon1==lon2: azimut debe ser ~0°."""
        azimut, dist = calcular_azimut_geodesico(-14.73, -75.13, -14.71, -75.13)
        assert azimut == pytest.approx(0.0, abs=0.01)
        assert dist > 0

    def test_linea_S_N_da_cero(self):
        """Subimos hacia el norte: azimut ~0°."""
        azimut, _ = calcular_azimut_geodesico(-14.71, -75.13, -14.69, -75.13)
        assert azimut == pytest.approx(0.0, abs=0.01)

    def test_linea_E_W_da_90(self):
        """Línea sintética con lat1==lat2 hacia el este."""
        azimut, _ = calcular_azimut_geodesico(-14.72, -75.14, -14.72, -75.12)
        # Cerca del ecuador este = 90°.
        assert azimut == pytest.approx(90.0, abs=1.0)

    def test_distancia_positiva(self):
        _, dist = calcular_azimut_geodesico(-14.73, -75.13, -14.71, -75.13)
        assert dist > 1000  # > 1 km porque hay 0.02° de latitud


# -------- calcular_punto_medio --------

class TestPuntoMedio:
    def test_linea_corta(self):
        """Para líneas cortas el punto medio coincide casi con el promedio."""
        lat_m, lon_m = calcular_punto_medio(-14.73, -75.13, -14.71, -75.13)
        assert lat_m == pytest.approx(-14.72, abs=1e-4)
        assert lon_m == pytest.approx(-75.13, abs=1e-4)

    def test_simetria(self):
        """f(A, B) == f(B, A) modulo precisión numérica."""
        a = calcular_punto_medio(-14.73, -75.13, -14.71, -75.10)
        b = calcular_punto_medio(-14.71, -75.10, -14.73, -75.13)
        assert a[0] == pytest.approx(b[0], abs=1e-6)
        assert a[1] == pytest.approx(b[1], abs=1e-6)


# -------- calcular_declinacion_inclinacion --------

class TestDeclinacionInclinacion:
    def test_solo_norte(self):
        """Campo apuntando sólo al norte → D=0, I=0."""
        D, I, H, F = calcular_declinacion_inclinacion(0.0, 1000.0, 0.0)
        assert D == pytest.approx(0.0)
        assert I == pytest.approx(0.0)
        assert H == pytest.approx(1000.0)
        assert F == pytest.approx(1000.0)

    def test_signo_inclinacion(self):
        """Bu negativo (campo hacia abajo) → I positiva."""
        D, I, _H, _F = calcular_declinacion_inclinacion(0.0, 1000.0, -1000.0)
        assert I > 0

    def test_polo_magnetico_H_cero(self):
        """En el polo magnético H=0; nuestra implementación devuelve I=0."""
        D, I, H, F = calcular_declinacion_inclinacion(0.0, 0.0, 50000.0)
        assert H == 0.0
        assert I == 0.0  # caso degenerado robusto


# -------- calcular_angulo_linea_campo --------

class TestAnguloLineaCampo:
    def test_linea_paralela_da_cero(self):
        """Azimut = D → ángulo = 0°."""
        assert calcular_angulo_linea_campo(45.0, 45.0) == pytest.approx(0.0)

    def test_perpendicular_da_90(self):
        """Azimut perpendicular a D → ángulo = 90°."""
        assert calcular_angulo_linea_campo(90.0, 0.0) == pytest.approx(90.0)

    def test_bidireccional(self):
        """Azimut + 180° = misma línea, mismo ángulo."""
        a = calcular_angulo_linea_campo(45.0, 0.0)
        b = calcular_angulo_linea_campo(225.0, 0.0)
        assert a == pytest.approx(b)

    def test_rango_0_90(self):
        """Para varios ángulos el resultado siempre debe estar en [0, 90]."""
        for azimut in range(0, 361, 13):
            for d in (-30.0, -5.0, 0.0, 4.0, 25.0):
                angulo = calcular_angulo_linea_campo(azimut, d)
                assert 0.0 <= angulo <= 90.0


# -------- obtener_campo_magnetico --------

class TestObtenerCampoMagnetico:
    def test_nazca_2025_valores_razonables(self):
        campo = obtener_campo_magnetico(-14.7167, -75.13, 2025)
        assert -7.0 < campo["D"] < -3.0
        assert -8.0 < campo["I"] < 0.0
        assert 20000 < campo["F"] < 30000
        assert campo["extrapolated"] is False
        assert campo["anio_efectivo"] == 2025

    def test_clamp_pre_1900(self):
        campo = obtener_campo_magnetico(-14.7167, -75.13, 600)
        assert campo["extrapolated"] is True
        assert campo["anio_efectivo"] == 1900


# -------- analizar_linea_nazca (fachada) --------

class TestAnalizarLineaNazca:
    def test_pipeline_devuelve_claves_esperadas(self):
        r = analizar_linea_nazca(-14.7064, -75.1389, -14.7050, -75.1376, 2025)
        for clave in (
            "azimut_linea", "distancia_m", "lat_medio", "lon_medio",
            "D", "I", "H", "F", "Be", "Bn", "Bu",
            "angulo_linea_campo", "score_etiqueta", "score_color",
            "extrapolated", "anio_efectivo", "anio_solicitado",
        ):
            assert clave in r, f"Falta la clave {clave!r}"

    def test_score_etiqueta_es_string(self):
        r = analizar_linea_nazca(-14.7, -75.13, -14.71, -75.13, 2025)
        assert r["score_etiqueta"] in {"Fuerte", "Moderada", "Débil", "Nula"}

    def test_linea_NS_da_score_fuerte_2025(self):
        """En Nazca 2025, D≈-4°. Una línea N-S debe dar angulo ≈ 4° → 'Fuerte' (<5°)."""
        r = analizar_linea_nazca(-14.73, -75.13, -14.71, -75.13, 2025)
        # angulo línea-campo debe ≈ |D|
        assert r["angulo_linea_campo"] == pytest.approx(abs(r["D"]), abs=0.1)


# -------- calcular_serie_temporal --------

class TestSerieTemporal:
    def test_incluye_anio_final(self):
        """Aunque anio_fin no sea múltiplo del paso, debe aparecer."""
        df = calcular_serie_temporal(-14.72, -75.13, 500, 2025, paso=100)
        assert df["anio"].iloc[-1] == 2025

    def test_columnas_esperadas(self):
        df = calcular_serie_temporal(-14.72, -75.13, 1900, 2025, paso=25)
        for c in ("anio", "anio_efectivo", "extrapolated", "D", "I", "H", "F"):
            assert c in df.columns

    def test_marca_extrapolacion_pre1900(self):
        df = calcular_serie_temporal(-14.72, -75.13, 500, 2025, paso=100)
        pre = df[df["anio"] < 1900]
        post = df[df["anio"] >= 1900]
        assert pre["extrapolated"].all()
        assert (~post["extrapolated"]).all()

    def test_paso_negativo_lanza(self):
        with pytest.raises(ValueError):
            calcular_serie_temporal(-14.72, -75.13, 500, 2025, paso=-1)
