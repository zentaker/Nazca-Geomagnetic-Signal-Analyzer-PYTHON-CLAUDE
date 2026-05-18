# Replit — NAZCA GEOMAGNETIC SIGNAL ANALYZER

## Resumen del proyecto

Aplicación Streamlit interactiva que calcula el ángulo entre una línea
geométrica (definida por dos coordenadas en la pampa de Nazca, Perú) y
la dirección del campo magnético terrestre local, para un año
histórico elegido por el usuario entre 500 d.C. y 2025 d.C.

La motivación es una hipótesis especulativa, inspirada en el anime
*Steins;Gate*: ¿y si algunas Líneas de Nazca, en lugar de apuntar a
cuerpos celestes como sostienen otras teorías, fueran “receptores” o
“antenas” grabadas en el suelo apuntando a anomalías geomagnéticas
locales? La hipótesis es narrativa y no ha sido revisada por pares,
pero el cálculo (azimut geodésico WGS-84 + modelo IGRF-14) es estándar
geofísica rigurosa.

La aplicación produce: un mapa satelital interactivo, un gráfico polar
comparativo línea-vs-campo, una serie temporal de la declinación 500
d.C.–2025 d.C., y exportación CSV / JSON.

## Estilo de comunicación

- Idioma: **todo en español** — UI, comentarios, docstrings, README,
  documentación técnica, nombres de funciones.
- Tono: **sobrio y técnico** al hablar de matemática, modelo IGRF-14
  o convenciones geofísicas; **juguetón y con disclaimers visibles**
  al referirse a la hipótesis especulativa. La frontera entre
  ciencia y especulación es siempre explícita.

## Arquitectura

```
Usuario  ──>  app.py (Streamlit)
                │
                ├──>  utils.py            (parseo, sample lines, exports)
                ├──>  geomagnetic_calculator.py  (math: azimut, IGRF, ángulo)
                └──>  visualization.py    (Folium map, Plotly charts)
                       │
                       ├──>  ppigrf       (IGRF-14, armónicos esféricos)
                       └──>  pyproj       (Vincenty WGS-84)
```

- **Frontend**: Streamlit + streamlit-folium + Plotly.
- **Backend**: módulos Python puros, sin estado global, sin clases —
  funciones planas con dicts como contrato.
- **Datos**: no se guarda nada en disco; el cálculo es síncrono y
  termina en milisegundos.

## Decisiones técnicas relevantes

| Decisión | Razón |
|---|---|
| `ppigrf` (IGRF-14) y NO `pyIGRF` | `ppigrf` es pure Python, mantenido, sin dependencias compiladas; `pyIGRF` está en IGRF-13. |
| NO usar `pymagglobal` | Arrastra `cartopy` y `PyQt5`: incompatibles con Streamlit Cloud y Replit. |
| Sin `st.session_state` | El pipeline pesado vive dentro de `if analizar:`. Simplifica el modelo mental y elimina bugs de estado. |
| Sin `matplotlib` | Plotly da interactividad nativa, doble eje Y y mejor integración con Streamlit. |
| `pyproj.Geod(ellps="WGS84").inv()` | Algoritmo de Vincenty inverso, precisión submétrica. Recordar: arg order `(lon, lat)`. |
| Clamp pre-1900 | IGRF-14 sólo es oficial 1900–2030. Pre-1900 se clamps a 1900-06-15 y se marca `extrapolated=True`. |
| Dict plano como contrato | Facilita pasar el resultado a pandas, CSV y JSON sin pelearse con anidamientos. |

## Tabla de componentes principales

| Archivo | Funciones clave | Responsabilidad |
|---|---|---|
| `app.py` | (script) | UI Streamlit, sidebar, orquestación, exports. |
| `geomagnetic_calculator.py` | `analizar_linea_nazca`, `calcular_serie_temporal`, `obtener_campo_magnetico` | Toda la matemática del proyecto. |
| `visualization.py` | `crear_mapa_nazca`, `grafico_polar_comparacion`, `grafico_variacion_temporal`, `grafico_componentes_campo` | Folium + Plotly. |
| `utils.py` | `parsear_coordenada`, `cargar_lineas_muestra`, `construir_dataframe_resumen`, `exportar_csv`, `exportar_json` | Utilidades auxiliares. |

## Verificación rápida (smoke tests)

```bash
# 1. Instalar dependencias
pip install "streamlit>=1.36" "ppigrf>=2.0.0" "numpy>=1.26,<2.1" \
            "pandas>=2.1" "folium>=0.16" "streamlit-folium>=0.20" \
            "plotly>=5.20" "pyproj>=3.6"

# 2. Importabilidad de cada módulo
python -c "import utils; print('utils ok')"
python -c "import geomagnetic_calculator; print('calc ok')"
python -c "import visualization; print('viz ok')"

# 3. Smoke test del núcleo matemático (sin UI)
python -c "from geomagnetic_calculator import analizar_linea_nazca; import json; \
           print(json.dumps(analizar_linea_nazca(-14.73,-75.13,-14.71,-75.13,2025), default=str, indent=2))"

# 4. Verificar el clamp pre-1900
python -c "from geomagnetic_calculator import analizar_linea_nazca; \
           r = analizar_linea_nazca(-14.73,-75.13,-14.71,-75.13,600); \
           assert r['extrapolated'] is True and r['anio_efectivo'] == 1900; print('clamp ok')"

# 5. Lanzar la app
streamlit run app.py --server.port 5000
```

## Rangos esperados para Nazca, año 2025

- Declinación `D` ∈ [-5°, -3°] (oeste — el norte magnético está
  ligeramente al oeste del norte geográfico en esa zona).
- Inclinación `I` ∈ [-4°, -1°] (cerca del ecuador magnético).
- Intensidad `F` ∈ [25 000, 28 000] nT.
- Para una línea sintética N–S (`lon1 == lon2`): azimut ≈ 0° y
  ángulo línea↔campo ≈ |D|.

## Cómo se despliega en Replit

El archivo `.replit` ya define el workflow `Streamlit App` que
ejecuta `streamlit run app.py --server.port 5000` y mapea el puerto
5000 al 80 externo. `replit.nix` añade `glibcLocales` para evitar
warnings de encoding en CSV.
