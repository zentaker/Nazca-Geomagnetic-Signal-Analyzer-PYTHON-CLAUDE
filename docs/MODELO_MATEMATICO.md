# Modelo matemático

## 1. Azimut geodésico (Vincenty inverso, WGS-84)

Dada una pareja de coordenadas $(\phi_1, \lambda_1), (\phi_2,
\lambda_2)$ sobre el elipsoide WGS-84 (semieje mayor $a = 6\,378\,137$
m, achatamiento $f = 1/298.257223563$), el **algoritmo de Vincenty
inverso** (1975) calcula iterativamente:

- La distancia geodésica $s$ (longitud del arco más corto sobre el
  elipsoide).
- El azimut inicial $\alpha_1$ y final $\alpha_2$.

Convergencia típica en 4–6 iteraciones, precisión submétrica para
distancias arbitrarias (excepto puntos casi antípodas).

Implementación: `pyproj.Geod(ellps="WGS84").inv(lon1, lat1, lon2,
lat2)`.

> ⚠️ **Atención al orden**: `pyproj` recibe `(lon, lat)` — al revés
> de la convención humana — porque sigue la convención cartográfica
> `(x, y)`.

### ¿Por qué Vincenty en lugar de Haversine?

| Aspecto | Haversine | Vincenty |
|---|---|---|
| Modelo de Tierra | Esfera perfecta | Elipsoide WGS-84 |
| Error típico | Hasta ~0.5% (centenares de metros) | Submétrico |
| Para líneas cortas | Aceptable | Mejor pero similar |
| Para líneas largas | Pierde precisión | Mantiene precisión |

Para los geoglifos cortos de Nazca la diferencia práctica es
pequeña, pero Vincenty es la opción **correcta**.

## 2. Punto medio esférico (Bessel)

Sobre la esfera unitaria con vectores cartesianos:

$$B_x = \cos\phi_2 \cos\Delta\lambda$$

$$B_y = \cos\phi_2 \sin\Delta\lambda$$

$$\phi_m = \text{atan2}\bigl(\sin\phi_1 + \sin\phi_2,\
   \sqrt{(\cos\phi_1 + B_x)^2 + B_y^2}\bigr)$$

$$\lambda_m = \lambda_1 + \text{atan2}(B_y,\ \cos\phi_1 + B_x)$$

con $\Delta\lambda = \lambda_2 - \lambda_1$.

Para líneas cortas (< 2 km), el error vs cálculo elipsoidal es < 1 m.

### ¿Por qué no `(lat1+lat2)/2, (lon1+lon2)/2`?

El promedio aritmético:

- Es **incorrecto** sobre una esfera/elipsoide (no produce el punto
  geodésicamente medio).
- **Rompe al cruzar el antimeridiano** ($\pm 180°$).
- Acumula error grande en latitudes altas.

Para líneas de decenas de metros como las nazquenses la diferencia
es despreciable, pero la fórmula correcta no cuesta más y nos da
robustez para cualquier entrada.

## 3. Modelo IGRF-14 (armónicos esféricos)

El **International Geomagnetic Reference Field** describe el campo
magnético principal de la Tierra como gradiente negativo de un
potencial escalar:

$$V(r, \theta, \varphi, t) = a \cdot \sum_{n=1}^{N} \sum_{m=0}^{n}
\left(\frac{a}{r}\right)^{n+1}
\bigl[g_n^m(t)\cos(m\varphi) + h_n^m(t)\sin(m\varphi)\bigr]
P_n^m(\cos\theta)$$

con:

- $a = 6\,371.2$ km (radio terrestre de referencia).
- $r, \theta, \varphi$: coordenadas esféricas geocéntricas.
- $N = 13$ para IGRF-14 (grado máximo).
- $g_n^m(t), h_n^m(t)$: **coeficientes de Gauss** tabulados cada 5
  años por la IAGA, interpolados linealmente en $t$.
- $P_n^m(\cos\theta)$: polinomios de Legendre asociados,
  **semi-normalizados según Schmidt**.

El campo magnético se obtiene como $\mathbf{B} = -\nabla V$.

`ppigrf` hace internamente la rotación a coordenadas locales NED
(North/East/Down). Por convención del proyecto las exponemos como
$(B_e, B_n, B_u)$ con $B_u = -B_d$ (positivo hacia arriba).

## 4. Declinación e inclinación

A partir de las componentes locales:

$$H = \sqrt{B_e^2 + B_n^2}, \quad F = \sqrt{H^2 + B_u^2}$$

$$D = \text{atan2}(B_e, B_n), \quad I = \text{atan2}(-B_u, H)$$

**Convenciones de signo**:

| Variable | Signo positivo significa |
|---|---|
| $B_u$ | hacia arriba (zenit) |
| $D$ | norte magnético al este del geográfico |
| $I$ | el vector apunta hacia abajo |

> **El signo menos en $I$**: $B_u$ es positivo hacia arriba, pero
> $I$ se mide positiva hacia abajo. De ahí el menos.

## 5. Ángulo línea ↔ campo

Una línea geométrica no tiene polaridad: $A \to B$ y $B \to A$ son
la misma línea. Por tanto el ángulo con cualquier dirección externa
debe reducirse al rango $[0°, 90°]$.

```python
delta  = (azimut_linea - D) % 180.0     # primero módulo 180 (no 360!)
angulo = min(delta, 180.0 - delta)      # luego plegamos a [0, 90]
```

**Por qué `% 180` y no `% 360`**: porque la línea es bidireccional.
Una línea con azimut 10° y otra con azimut 190° apuntan en
direcciones opuestas pero son **la misma línea**. El módulo 180°
identifica esos dos casos.

| Ángulo final | Interpretación |
|---|---|
| 0° | Línea paralela al norte magnético. |
| 45° | Línea diagonal al campo. |
| 90° | Línea perpendicular al campo. |

## 6. Clasificación cualitativa

| Rango | Etiqueta | Significado |
|---|---|---|
| 0° – 5°   | Fuerte    | La línea apunta casi exactamente al norte magnético. |
| 5° – 15°  | Moderada  | Alineación notable pero no exacta. |
| 15° – 30° | Débil     | Hay ángulo apreciable; alineación probablemente casual. |
| > 30°     | Nula      | No hay alineación significativa. |

Las bandas son convenciones útiles, no umbrales estadísticos. Sirven
para orientar la lectura del resultado.
