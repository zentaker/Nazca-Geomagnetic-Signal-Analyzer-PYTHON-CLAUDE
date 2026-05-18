"""Tests del generador de reportes Markdown."""
import pandas as pd
import pytest

from geomagnetic_calculator import analizar_linea_nazca, calcular_serie_temporal
from report_generator import generar_reporte_markdown


@pytest.fixture
def resultado_basico():
    return analizar_linea_nazca(-14.7064, -75.1389, -14.7050, -75.1376, 2025)


@pytest.fixture
def serie_basica(resultado_basico):
    return calcular_serie_temporal(
        resultado_basico["lat_medio"],
        resultado_basico["lon_medio"],
        500, 2025, paso=100,
    )


class TestGenerarReporteMarkdown:
    def test_devuelve_string_no_vacio(self, resultado_basico):
        md = generar_reporte_markdown(resultado_basico)
        assert isinstance(md, str)
        assert len(md) > 500  # no es trivial

    def test_incluye_nombre_linea(self, resultado_basico):
        md = generar_reporte_markdown(resultado_basico, nombre_linea="El Mono")
        assert "El Mono" in md

    def test_incluye_secciones_principales(self, resultado_basico):
        md = generar_reporte_markdown(resultado_basico)
        for seccion in (
            "Resumen ejecutivo",
            "Interpretación",
            "Datos geométricos",
            "Campo geomagnético",
            "Disclaimers",
        ):
            assert seccion in md, f"Falta sección {seccion}"

    def test_incluye_score(self, resultado_basico):
        md = generar_reporte_markdown(resultado_basico)
        # Una de las etiquetas debe aparecer en mayúsculas en el resumen.
        assert any(et.upper() in md for et in ("FUERTE", "MODERADA", "DÉBIL", "NULA"))

    def test_aviso_extrapolacion_aparece_para_pre1900(self):
        r = analizar_linea_nazca(-14.7, -75.13, -14.71, -75.13, 600)
        md = generar_reporte_markdown(r)
        assert "Extrapolación" in md or "extrapolación" in md

    def test_serie_temporal_anade_seccion(self, resultado_basico, serie_basica):
        md = generar_reporte_markdown(resultado_basico, serie=serie_basica)
        assert "Variación temporal" in md

    def test_sin_serie_no_anade_seccion(self, resultado_basico):
        md = generar_reporte_markdown(resultado_basico, serie=None)
        assert "Variación temporal" not in md
