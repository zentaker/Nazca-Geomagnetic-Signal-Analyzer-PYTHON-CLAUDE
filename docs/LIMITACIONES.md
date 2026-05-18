# Limitaciones y disclaimers

## Lo que ESTA aplicación NO es

- **No es prueba arqueológica** de que las Líneas de Nazca fueran
  antenas, receptores o dispositivos de cualquier tipo. Es un
  **simulador exploratorio de correspondencia angular**.
- **Una alineación fuerte no demuestra intención cultural.** Con
  suficientes líneas, alguna acabará alineada con cualquier
  dirección por azar (problema clásico de búsquedas post-hoc).
- **No reemplaza modelos paleomagnéticos** para análisis serios
  pre-1900.

## Cobertura temporal

- **IGRF-14 oficial**: 1900 – 2030.
- **Pre-1900** se clamps a `1900-06-15`. Esto NO es extrapolación
  matemática hacia atrás (no inventamos campo).
- Para rigor paleomagnético: **CALS10k.2**, **ArchKalmag14k.r**,
  **GUFM1**.

## Precisión espacial

- Coordenadas de muestra: ±100 m (extraídas de OpenStreetMap /
  Google Earth).
- Suficiente para ilustración.
- Insuficiente para publicación arqueológica.

## Clasificación cualitativa

- Las bandas (Fuerte/Moderada/Débil/Nula) son **convenciones
  útiles**, no umbrales con significado estadístico fijo.
- No usar para decidir si una línea es "geomagnéticamente
  intencional".
- Sirven para orientar la lectura de un resultado individual.

## Direccionalidad de la línea

- La reducción `[0°, 90°]` parte de que la línea es **bidireccional**:
  $A \to B$ y $B \to A$ son la misma línea.
- Si tu interés es **direccional** (ej. apuntamiento a la salida
  del sol), este análisis NO se aplica directamente — necesitarías
  retener la polaridad y comparar con `[0°, 180°]` o `[0°, 360°]`
  según el caso.

## Modelo de Tierra

- Geodesia: **WGS-84** (elipsoide).
- Punto medio: **esfera** (Bessel). Error < 1 m para líneas
  cortas; podría ser sustituido por una geodésica elipsoidal
  verdadera para líneas de cientos de km. Para Nazca, irrelevante.

## Errores en el campo IGRF

- Modelo de **campo principal** (núcleo externo): no incluye
  - corteza magnetizada local,
  - corrientes ionosféricas / magnetosféricas,
  - tormentas geomagnéticas.
- Para análisis local muy preciso habría que combinar IGRF con
  EMM (Enhanced Magnetic Model) o WMM (World Magnetic Model)
  más correcciones cortezales.

## Posibles mejoras futuras

- Integración de datos paleomagnéticos validados (CALS10k, etc.).
- Importación de GeoJSON / KML.
- Procesamiento por lotes de catálogos de líneas con análisis
  estadístico.
- Propagación de incertidumbre (Monte Carlo) sobre coordenadas y
  modelo magnético.
- Soporte de archaeomagnetic jerks para periodos específicos.
