"""Tests de utils.py: parseo de coordenadas, sample lines, CSV upload."""
import io

import pandas as pd
import pytest

from utils import (
    cargar_lineas_muestra,
    formatear_azimut,
    formatear_grados,
    linea_desde_dataframe,
    parsear_coordenada,
    parsear_csv_lineas,
    validar_rango_nazca,
)


# -------- parsear_coordenada --------

class TestParsearCoordenada:
    def test_decimal_con_signo(self):
        assert parsear_coordenada("-14.7167") == pytest.approx(-14.7167)

    def test_decimal_positivo(self):
        assert parsear_coordenada("75.13") == 75.13

    def test_decimal_con_hemisferio_sur(self):
        assert parsear_coordenada("14.7167 S") == pytest.approx(-14.7167)

    def test_decimal_con_hemisferio_oeste(self):
        assert parsear_coordenada("75.13W") == -75.13

    def test_sexagesimal_sur(self):
        valor = parsear_coordenada("14°43'00\" S")
        assert valor == pytest.approx(-14.716666, abs=1e-4)

    def test_string_vacio_lanza(self):
        with pytest.raises(ValueError):
            parsear_coordenada("")

    def test_basura_lanza(self):
        with pytest.raises(ValueError):
            parsear_coordenada("no soy una coordenada")


# -------- validar_rango_nazca --------

class TestValidarRangoNazca:
    def test_centro_nazca_dentro(self):
        ok, _ = validar_rango_nazca(-14.7167, -75.13)
        assert ok is True

    def test_lima_fuera(self):
        ok, mensaje = validar_rango_nazca(-12.0464, -77.0428)
        assert ok is False
        assert "fuera" in mensaje.lower()

    def test_no_es_bloqueante(self):
        # Validar nunca lanza; siempre devuelve (bool, str).
        ok, mensaje = validar_rango_nazca(0.0, 0.0)
        assert isinstance(ok, bool)
        assert isinstance(mensaje, str)


# -------- formateadores --------

class TestFormateadores:
    def test_formatear_grados_lat_sur(self):
        out = formatear_grados(-14.7167, "lat")
        assert "S" in out
        assert "14°" in out

    def test_formatear_grados_lon_este(self):
        out = formatear_grados(75.0, "lon")
        assert "E" in out

    def test_formatear_grados_tipo_invalido(self):
        with pytest.raises(ValueError):
            formatear_grados(0.0, "blah")

    def test_formatear_azimut_norte(self):
        assert "N" in formatear_azimut(0.0)

    def test_formatear_azimut_este(self):
        assert "E" in formatear_azimut(90.0)

    def test_formatear_azimut_normaliza(self):
        # 360° debería tratarse como 0° (norte).
        assert "N" in formatear_azimut(360.0)


# -------- cargar_lineas_muestra --------

class TestCargarLineasMuestra:
    def test_devuelve_lista_no_vacia(self):
        muestras = cargar_lineas_muestra()
        assert len(muestras) >= 5

    def test_cada_linea_tiene_campos(self):
        muestras = cargar_lineas_muestra()
        for m in muestras:
            assert {"nombre", "lat1", "lon1", "lat2", "lon2"} <= set(m.keys())

    def test_pista_larga_es_NS(self):
        # La línea sintética N-S debe tener lon1 == lon2.
        muestras = cargar_lineas_muestra()
        ns = next(m for m in muestras if "N-S" in m["nombre"])
        assert ns["lon1"] == ns["lon2"]


# -------- parsear_csv_lineas --------

class TestParsearCsvLineas:
    def test_archivo_none(self):
        df, mensaje = parsear_csv_lineas(None)
        assert df is None
        assert "csv" in mensaje.lower()

    def test_csv_correcto_espanol(self):
        contenido = (
            "nombre,lat1,lon1,lat2,lon2,descripcion\n"
            "Test,-14.7,-75.1,-14.71,-75.11,linea de prueba\n"
        )
        df, mensaje = parsear_csv_lineas(io.StringIO(contenido))
        assert df is not None
        assert len(df) == 1
        assert df.iloc[0]["nombre"] == "Test"

    def test_csv_columnas_inglesas(self):
        # Compat con el formato del repo GPT.
        contenido = (
            "name,start_lat,start_lon,end_lat,end_lon,description\n"
            "Foo,-14.7,-75.1,-14.71,-75.11,bar\n"
        )
        df, mensaje = parsear_csv_lineas(io.StringIO(contenido))
        assert df is not None
        # Las columnas internas son las españolas.
        assert "lat1" in df.columns

    def test_csv_faltan_columnas(self):
        contenido = "lat1,lon1\n-14.7,-75.1\n"
        df, mensaje = parsear_csv_lineas(io.StringIO(contenido))
        assert df is None
        assert "obligator" in mensaje.lower()


# -------- linea_desde_dataframe --------

class TestLineaDesdeDataframe:
    def _df(self):
        return pd.DataFrame([{
            "nombre": "X", "lat1": -14.7, "lon1": -75.1,
            "lat2": -14.71, "lon2": -75.11, "descripcion": "foo",
        }])

    def test_extrae_correctamente(self):
        linea = linea_desde_dataframe(self._df(), "X")
        assert linea["lat1"] == -14.7

    def test_nombre_inexistente_lanza(self):
        with pytest.raises(ValueError):
            linea_desde_dataframe(self._df(), "Inexistente")
