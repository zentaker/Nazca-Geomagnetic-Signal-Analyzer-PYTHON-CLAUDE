"""Tests de visualization.py.

No comparamos píxeles. Verificamos que cada función devuelve el tipo
correcto y que se ejecuta sin lanzar excepciones para entradas
representativas.
"""
import folium
import plotly.graph_objects as go
import pytest

from geomagnetic_calculator import analizar_linea_nazca, calcular_serie_temporal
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


@pytest.fixture
def resultado():
    return analizar_linea_nazca(-14.7064, -75.1389, -14.7050, -75.1376, 2025)


@pytest.fixture
def serie(resultado):
    return calcular_serie_temporal(
        resultado["lat_medio"], resultado["lon_medio"],
        500, 2025, paso=100,
    )


class TestMapa:
    def test_devuelve_folium_map(self, resultado):
        m = crear_mapa_nazca(resultado, nombre_linea="El Mono")
        assert isinstance(m, folium.Map)


class TestGraficosPlotly:
    def test_polar_comparacion(self, resultado):
        f = grafico_polar_comparacion(resultado)
        assert isinstance(f, go.Figure)
        assert len(f.data) >= 2  # línea + norte magnético

    def test_variacion_temporal(self, resultado, serie):
        f = grafico_variacion_temporal(serie, resultado["azimut_linea"], 2025)
        assert isinstance(f, go.Figure)

    def test_componentes(self, serie):
        f = grafico_componentes_campo(serie)
        assert isinstance(f, go.Figure)
        # 4 trazas: Be, Bn, Bu, F.
        assert len(f.data) == 4


class TestVisualizacionesNoTecnicas:
    def test_gauge(self):
        f = gauge_alineacion(4.2, "Fuerte")
        assert isinstance(f, go.Figure)

    def test_score_chart_valor_pequeno(self):
        f = score_chart_bandas(3.0)
        assert isinstance(f, go.Figure)

    def test_score_chart_valor_grande(self):
        # Aunque pasen un ángulo > 45° debe renderizar sin lanzar.
        f = score_chart_bandas(80.0)
        assert isinstance(f, go.Figure)

    def test_timeline_historica_post1900(self):
        f = timeline_historica(2025)
        assert isinstance(f, go.Figure)

    def test_timeline_historica_pre1900(self):
        f = timeline_historica(800)
        assert isinstance(f, go.Figure)

    def test_grafico_explicativo(self, resultado):
        f = grafico_explicativo_tesis(resultado)
        assert isinstance(f, go.Figure)
