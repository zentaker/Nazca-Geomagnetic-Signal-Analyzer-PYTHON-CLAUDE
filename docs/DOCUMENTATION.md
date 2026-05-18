# NAZCA GEOMAGNETIC SIGNAL ANALYZER — Documentación

Índice general de la documentación técnica. Cada sección es un
archivo independiente para facilitar lectura focalizada.

## Para empezar

- [📖 Narrativa del proyecto](NARRATIVA_PROYECTO.md) — contexto
  histórico, la hipótesis especulativa, disclaimers, qué hace
  exactamente la app.

## Detalle técnico

- [🧮 Modelo matemático](MODELO_MATEMATICO.md) — Vincenty, Bessel,
  IGRF (armónicos esféricos), declinación/inclinación, ángulo
  línea↔campo, bandas de clasificación.
- [🛰️  Modelo geomagnético (IGRF-14)](MODELO_GEOMAGNETICO.md) — qué
  es IGRF, cobertura temporal, por qué soportamos 500–2025,
  `ppigrf` vs alternativas.

## Referencia

- [🔧 Referencia de funciones](REFERENCIA_FUNCIONES.md) — todas las
  funciones públicas del proyecto, por archivo.
- [📚 Librerías y su rol](LIBRERIAS.md) — qué aporta cada
  dependencia.

## Disclaimers

- [⚠️ Limitaciones](LIMITACIONES.md) — qué la app NO es, cobertura,
  precisiones, mejoras futuras.

---

## Estructura del proyecto

```
NazcaClaude2do/
├── app.py                       # Streamlit (10 tabs)
├── constants.py                 # Valores compartidos
├── geomagnetic_calculator.py    # Matemática
├── visualization.py             # Folium + Plotly
├── utils.py                     # Parseo, sample, export
├── report_generator.py          # Reporte Markdown narrativo
├── docs/                        # Documentación (este árbol)
├── sample_data/                 # CSV de muestra para upload
├── tests/                       # pytest
├── .streamlit/config.toml
├── pyproject.toml
├── replit.md / replit.nix / .replit
├── .gitignore
└── README.md
```
