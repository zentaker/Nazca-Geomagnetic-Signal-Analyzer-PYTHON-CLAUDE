# Modelo geomagnético — IGRF-14

## ¿Qué es IGRF?

**IGRF** (International Geomagnetic Reference Field) es el modelo
estándar de la **IAGA** (International Association of Geomagnetism
and Aeronomy) para representar el campo magnético principal de la
Tierra. Es generado por el núcleo externo terrestre y excluye
contribuciones cortezales, atmosféricas e ionosféricas.

La versión actual es **IGRF-14**, publicada en 2024.

## Cobertura temporal

- **Oficial**: 1900 – 2030 (incluye el SV — secular variation —
  predictivo hasta 2030).
- **Snapshots quinquenales** de coeficientes de Gauss tabulados.
- Interpolación lineal entre snapshots para fechas intermedias.

### Por qué este proyecto soporta 500–2025

La hipótesis original habla de líneas trazadas hace ~1500 años.
Limitarse a 1900–2030 (como hace `pyIGRF` o como hacen algunos
proyectos derivados) **mata la pregunta**. Por eso esta aplicación:

1. Acepta cualquier año entre **500 y 2025** en el slider.
2. Para años pre-1900, **clamps** al 1900-06-15 internamente.
3. Marca el resultado con `extrapolated=True`.
4. Muestra un warning visible al usuario.

> **No es extrapolación matemática hacia atrás**. Sería pura
> especulación sin base. Reutilizamos el campo de 1900 como
> aproximación honesta — y lo decimos.

## Para análisis paleomagnético rigurosa

Si necesitas valores reales pre-1900, usa modelos específicos:

| Modelo | Cobertura | Notas |
|---|---|---|
| **CALS10k.2** | 10 000 a.C. – presente | Reconstrucción global. |
| **ArchKalmag14k.r** | 12 000 a.C. – presente | Datos arqueomagnéticos. |
| **GUFM1** | 1590 – 1990 | Datos históricos navales. |

Esta app no integra ninguno. La hipótesis Nazca es exploratoria, no
publicable; para publicación habría que integrar alguno de estos.

## Valores típicos para Nazca, año 2025

| Magnitud | Valor aprox. | Observación |
|---|---|---|
| Declinación D | −4° | Norte magnético al oeste del geográfico. |
| Inclinación I | −7° | Cerca del ecuador magnético. |
| Intensidad H  | 23 600 nT | Componente horizontal dominante. |
| Intensidad F  | 23 800 nT | Total (similar a H porque I ≈ 0). |

## Implementación: `ppigrf`

`ppigrf` es una implementación **pure Python** del modelo IGRF,
mantenida por Karl Laundal y colaboradores. Construye los polinomios
de Legendre semi-normalizados (Schmidt) por recursión hacia delante
en $n$, evalúa los coeficientes de Gauss interpolados, y devuelve
$(B_e, B_n, B_u)$ en nT vía $\mathbf{B} = -\nabla V$.

Por qué `ppigrf` y no `pyIGRF`:

| | `ppigrf` | `pyIGRF` |
|---|---|---|
| Versión IGRF | **14** | 13 |
| Mantenimiento | Activo | Sin actualizaciones recientes |
| Compatibilidad Streamlit Cloud | ✅ Pure Python | Depende de wheels |

Por qué NO `pymagglobal`:

- Arrastra `cartopy` y `PyQt5`.
- Incompatible con despliegues cloud sin display server.

## Función principal usada

```python
ppigrf.igrf(lon, lat, h_km, date) → (Be, Bn, Bu)
```

- `lon`, `lat`: grados.
- `h_km`: altitud sobre el geoide en km.
- `date`: `datetime.datetime`.
- Devuelve arrays numpy incluso para entrada escalar — por eso
  hacemos `np.asarray(x).ravel()[0]` para desempaquetar.
