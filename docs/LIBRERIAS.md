# Librerías y su rol

| Librería | Rol en el proyecto | Por qué esta |
|---|---|---|
| `streamlit` | Framework web declarativo; UI completa. | Mejor integración con Plotly/Folium; sin necesidad de servidor extra. |
| `streamlit-folium` | Embeber Folium dentro de Streamlit. | Es la opción canónica. |
| `ppigrf` | Implementación pure-Python de IGRF-14. | Activa, sin deps compiladas, compatible cloud. |
| `pyproj` | Vincenty inverso sobre WGS-84 (`Geod.inv`). | Estándar de la industria cartográfica. |
| `folium` | Mapas interactivos basados en Leaflet. | Soporta tiles XYZ (Esri WorldImagery satelital). |
| `plotly` | Gráficos interactivos: polar, doble eje Y, gauges. | Hover/zoom nativo, doble eje limpio, integración Streamlit. |
| `pandas` | DataFrames para serie temporal y export CSV. | Estándar. |
| `numpy` | Operaciones vectoriales, conversión de tipos. | Estándar. |
| `pytest` | Tests unitarios. | Estándar de facto. |

## Soporte matemático aportado por cada librería

### `ppigrf`

Construye los polinomios de Legendre asociados semi-normalizados
(Schmidt) por recursión hacia adelante en $n$, evalúa coeficientes
de Gauss interpolados linealmente entre snapshots quinquenales, y
devuelve $(B_e, B_n, B_u)$ en nT vía $\mathbf{B} = -\nabla V$.

API:
```python
ppigrf.igrf(lon, lat, h_km, date) → (Be, Bn, Bu)
```

### `pyproj`

Wrapper Python de la librería PROJ (gold standard de cartografía).
Implementa el algoritmo de Vincenty inverso sobre WGS-84.

API usada:
```python
pyproj.Geod(ellps="WGS84").inv(lon1, lat1, lon2, lat2)
→ (azimut, backazimut, distancia_m)
```

⚠️ Orden **(lon, lat)**, no (lat, lon).

### `folium`

Genera HTML interactivo con Leaflet.js. Soporta:

- `TileLayer` con URL XYZ (`{z}/{y}/{x}`).
- `PolyLine`, `CircleMarker`, `Marker`.
- HTML/CSS personalizado vía `folium.Element`.

### `plotly`

Usado vía `plotly.graph_objects`:

- `Scatterpolar` para el polar comparativo.
- `Indicator(mode="gauge+number")` para el velocímetro.
- `make_subplots(specs=[[{"secondary_y": True}]])` para el doble
  eje Y de la serie temporal.
- `add_vline`, `add_vrect`, `add_shape`, `add_annotation` para
  marcadores y bandas.

### Decisión de no usar `matplotlib`

Aunque `matplotlib` es estándar científico, no lo usamos porque:

- Plotly da interactividad nativa sin código extra.
- La integración Streamlit es más limpia.
- Mantenemos UN solo motor gráfico → menos dependencias.
