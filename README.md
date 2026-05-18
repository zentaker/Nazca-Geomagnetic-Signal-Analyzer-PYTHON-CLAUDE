# NAZCA GEOMAGNETIC SIGNAL ANALYZER

Análisis especulativo de la alineación entre las **Líneas de Nazca** y
el **campo geomagnético terrestre histórico** (IGRF-14). Aplicación web
interactiva construida en Python + Streamlit con UI por pestañas,
visualizaciones para no-técnicos y reportes Markdown descargables.

> Inspirada en *Steins;Gate*, esta herramienta explora una hipótesis
> especulativa: ¿y si algunos geoglifos no apuntaran a cuerpos
> celestes, sino a anomalías locales del campo magnético terrestre
> grabadas hace ~1500 años? La hipótesis es narrativa; la matemática
> (Vincenty WGS-84 + IGRF-14) es rigurosa.

---

## Capturas de pantalla

| Vista | Imagen |
|---|---|
| 1. Mapa Folium con la línea y los vectores | ![Mapa](docs/img/nazca1.png) |
| 2. ¿Qué significa esto? (gauge + interpretación) | ![Interpretación](docs/img/nazca2.png) |
| 3. Variación temporal 500 d.C. – 2025 | ![Temporal](docs/img/nazca3.png) |

---

## Características destacadas

- **10 tabs temáticos**: Resumen, Entrada, Análisis, ¿Qué significa?,
  Mapa, Temporal, Matemática, Reportes, Documentación, Limitaciones.
- **Visualizaciones para no-técnicos**: gauge tipo velocímetro, score
  chart con bandas de color (Fuerte/Moderada/Débil/Nula),
  mini-timeline histórica con zona pre-1900 destacada.
- **Tres modos de entrada**: línea de muestra, coordenadas manuales,
  **CSV propio** del usuario.
- **Tres formatos de descarga**: JSON, CSV y **Markdown narrativo**
  legible (no sólo datos).
- **Geodesia rigurosa**: Vincenty WGS-84 (no Haversine) y punto medio
  de Bessel (no promedio aritmético).
- **Rango histórico 500–2025**: pre-1900 explícitamente marcado como
  extrapolación clamped a 1900.
- **Tests pytest** (64 tests).
- **Documentación leíble dentro de la app** (tab Documentación).
- **100% en español**: UI, comentarios, docstrings, docs.

---

## Tecnologías utilizadas

- **Lenguaje**: Python ≥ 3.11
- **Framework principal**: Streamlit ≥ 1.36

---

## Dependencias y su función en el proyecto

| Librería | Versión mínima | Función dentro del proyecto |
|---|---|---|
| `streamlit` | 1.36 | Framework web declarativo; UI, sidebar, tabs, descargas. |
| `ppigrf` | 2.0.0 | Implementación pure-Python del modelo IGRF-14 (campo geomagnético terrestre, 1900–2030). |
| `numpy` | 1.26 | Operaciones vectoriales, conversión de tipos para JSON. |
| `folium` | 0.16 | Mapas interactivos basados en Leaflet (tiles Esri WorldImagery). |
| `streamlit-folium` | 0.20 | Puente Streamlit ↔ Folium para embeber el mapa. |
| `plotly` | 5.20 | Gráficos interactivos: polar, doble eje Y, gauge, series. |
| `pyproj` | 3.6 | Geodesia WGS-84 (Vincenty inverso) — distancia + azimut. |
| `pandas` | 2.1 | DataFrames para serie temporal y exports CSV. |
| `pytest` | 8.0 | Tests unitarios (opt-dep). |

---

## Estructura de carpetas

```
NazcaClaude2do/
├── app.py                       # Streamlit (10 tabs), orquestación
├── constants.py                 # Valores, colores, bandas de score
├── geomagnetic_calculator.py    # Math: Vincenty, Bessel, IGRF, ángulo
├── visualization.py             # Folium + Plotly (incluye gauge, score bar, timeline)
├── utils.py                     # Parseo coords, sample, CSV upload, export
├── report_generator.py          # Reporte Markdown narrativo
├── docs/
│   ├── DOCUMENTATION.md         # Índice
│   ├── NARRATIVA_PROYECTO.md
│   ├── MODELO_MATEMATICO.md
│   ├── MODELO_GEOMAGNETICO.md
│   ├── REFERENCIA_FUNCIONES.md
│   ├── LIBRERIAS.md
│   ├── LIMITACIONES.md
│   └── img/                     # Capturas
├── sample_data/
│   └── lineas_nazca_muestra.csv # CSV ejemplo para upload
├── tests/
│   ├── conftest.py
│   ├── test_utils.py
│   ├── test_geomagnetic_calculator.py
│   ├── test_report_generator.py
│   └── test_visualization.py
├── .streamlit/config.toml       # Tema oscuro, puerto 5000
├── pyproject.toml               # Deps + pytest config
├── replit.md / replit.nix / .replit
├── .gitignore
└── README.md
```

---

## Cómo ejecutarlo localmente

### Requisitos previos

- Python ≥ 3.11
- `pip` actualizado

### Instalación

```bash
pip install "streamlit>=1.36" "ppigrf>=2.0.0" "numpy>=1.26" \
            "pandas>=2.1" "folium>=0.16" "streamlit-folium>=0.20" \
            "plotly>=5.20" "pyproj>=3.6"
```

(O bien: `pip install -e .` desde la raíz del proyecto.)

### Ejecución

```bash
streamlit run app.py --server.port 5000
```

### Tests

```bash
pip install "pytest>=8.0"
pytest -v
```

---

## Cómo usar la aplicación

1. **Sidebar → elegir modo**: Línea de muestra, Coordenadas manuales
   o CSV subido.
2. **Elegir año** (slider 500–2025 d.C.).
3. **(Opcional) Configuración avanzada**: altitud + paso de la serie
   temporal.
4. **Botón "🔍 Analizar"** → se desbloquean las 10 tabs.
5. **Recorrido recomendado**:
   - Si **no eres técnico**: empieza por la pestaña **🤔 ¿Qué significa
     esto?** Ahí está el gauge, la interpretación en español llano y
     la timeline histórica.
   - Si **eres técnico**: ve directo a **🛰️ Análisis** y **🧮 Modelo
     matemático**.
6. **Descarga** el resultado en CSV, JSON o Markdown desde **💾
   Reportes**.

---

## Datos de muestra incluidos

| Nombre | Lat 1 | Lon 1 | Lat 2 | Lon 2 | Descripción |
|---|---|---|---|---|---|
| El Mono | −14.7064 | −75.1389 | −14.7050 | −75.1376 | Geoglifo del mono (~93×58 m). |
| El Colibrí | −14.6921 | −75.1489 | −14.6929 | −75.1479 | Geoglifo del colibrí (~93 m). |
| La Araña | −14.6943 | −75.1224 | −14.6947 | −75.1220 | Geoglifo de la araña (~47 m). |
| El Astronauta | −14.7456 | −75.0794 | −14.7452 | −75.0794 | Figura antropomorfa en ladera. |
| Pista Larga (N-S sintética) | −14.7300 | −75.1300 | −14.7100 | −75.1300 | Línea de validación: azimut ≈ 0°. |

Adicionalmente, `sample_data/lineas_nazca_muestra.csv` contiene estas
mismas líneas en formato CSV para probar el modo de upload.

---

## Limitaciones (resumen)

- **IGRF-14 cubre 1900–2030 oficialmente**. Pre-1900 se clamps a
  `1900-06-15` (extrapolación honesta, no inventada).
- **La hipótesis es especulativa**, no revisada por pares.
- **Coordenadas de muestra**: precisión ±100 m.
- **Una alineación fuerte ≠ intencionalidad cultural.**

Detalles completos en [`docs/LIMITACIONES.md`](docs/LIMITACIONES.md).

---

## Documentación técnica completa

Ver el índice en [`docs/DOCUMENTATION.md`](docs/DOCUMENTATION.md), o
abrir cualquiera de los archivos hijo directamente desde la
aplicación (tab **📚 Documentación**).

---

## Licencia

MIT — ver el campo `[project].license` en `pyproject.toml`.
