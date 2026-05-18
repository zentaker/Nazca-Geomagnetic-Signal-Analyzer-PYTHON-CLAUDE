# Referencia de funciones

## `constants.py`

Constantes compartidas, paleta de colores, bandas de clasificación
del score y textos reutilizables. Sin lógica.

Funciones:

- `clasificar_score(angulo_deg)` → `(etiqueta, color_hex)`

## `utils.py`

### `parsear_coordenada(texto)`
Convierte una coordenada textual (decimal, decimal+hemisferio o
sexagesimal) a grados decimales.

### `validar_rango_nazca(lat, lon)`
Comprueba (informativamente) si un punto cae en la bbox de la pampa.

### `formatear_grados(valor, tipo)`
Decimal → sexagesimal con hemisferio.

### `formatear_azimut(deg)`
Decimal → cardinal de 16 puntos: `"045.00° (NE)"`.

### `cargar_lineas_muestra()`
Catálogo de 5 líneas precargadas.

### `construir_dataframe_resumen(resultado)`
DataFrame de 2 columnas (Parámetro, Valor).

### `exportar_csv(resultado, serie)` / `exportar_json(resultado, serie)`
Exportadores estructurados.

### `parsear_csv_lineas(archivo)`
Parser del CSV subido por el usuario. Acepta también nombres de
columna en inglés (`name`, `start_lat`, ...) como sinónimos.

### `linea_desde_dataframe(df, nombre)`
Extrae una línea por nombre del DataFrame de catálogo.

## `geomagnetic_calculator.py`

### `calcular_azimut_geodesico(lat1, lon1, lat2, lon2)`
Azimut WGS-84 + distancia, vía `pyproj.Geod.inv()`.

### `calcular_punto_medio(lat1, lon1, lat2, lon2)`
Punto medio esférico (Bessel).

### `obtener_campo_magnetico(lat, lon, anio, altura_km)`
Vector del campo en `(lat, lon, h, año)` vía IGRF-14.
Clamps pre-1900 con `extrapolated=True`.

### `calcular_declinacion_inclinacion(Be, Bn, Bu)`
Derivadas D, I, H, F.

### `calcular_angulo_linea_campo(azimut_linea, declinacion)`
Reducción bidireccional al rango `[0°, 90°]`.

### `analizar_linea_nazca(...)`
**Función fachada**. Pipeline completo. Devuelve dict plano con
todas las claves útiles + `score_etiqueta` y `score_color`.

### `calcular_serie_temporal(...)`
DataFrame de D, I, H, F vs año. Incluye siempre el año final.

## `visualization.py`

### Mapa
- `crear_mapa_nazca(resultado, nombre_linea)` → `folium.Map`

### Gráficos Plotly clásicos
- `grafico_polar_comparacion(resultado)`
- `grafico_variacion_temporal(df_serie, azimut, anio)`
- `grafico_componentes_campo(df_serie)`

### Visualizaciones para no-técnicos (nuevas)
- `gauge_alineacion(angulo, etiqueta)` — velocímetro semáforo.
- `score_chart_bandas(angulo)` — barra horizontal con bandas
  Fuerte/Moderada/Débil/Nula.
- `timeline_historica(anio)` — barra 500–2025 con pre-1900
  sombreado en naranja.
- `grafico_explicativo_tesis(resultado)` — polar con anotación
  central del ángulo + clasificación.

## `report_generator.py`

### `generar_reporte_markdown(resultado, serie, nombre_linea)`
Crea un **reporte narrativo Markdown** con resumen ejecutivo,
interpretación según la clasificación, tabla de valores y
disclaimers. Pensado para compartir, no sólo para datos.

## `app.py`

Entry point Streamlit. Estructura: sidebar + 10 tabs.

- `renderizar_sidebar()` — entradas del usuario.
- `construir_estado(inputs)` — pipeline completo.
- `tab_resumen / tab_entrada / tab_analisis / tab_que_significa /
  tab_mapa / tab_temporal / tab_matematica / tab_reporte /
  tab_documentacion / tab_limitaciones` — una por pestaña.
- `main()` — orquesta todo.
