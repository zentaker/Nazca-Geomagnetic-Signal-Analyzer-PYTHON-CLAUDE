# Narrativa del proyecto

## ¿Qué son las Líneas de Nazca?

Las **Líneas de Nazca** (Pampa de Nazca, departamento de Ica, Perú)
son un conjunto de geoglifos trazados entre los siglos V a.C. y VI
d.C. sobre una meseta desértica de unos 450 km². Comprenden líneas
rectas de hasta 30 km, figuras geométricas y representaciones de
animales y plantas (mono, colibrí, araña, perro, etc.).

Su propósito original es **desconocido**. Hipótesis publicadas:

| Hipótesis | Autor(es) | Estatus |
|---|---|---|
| Calendario astronómico | Maria Reiche | Parcialmente respaldada |
| Rutas rituales | Anthony Aveni | Mejor evidencia disponible |
| Líneas de agua subterránea | David Johnson | Hipótesis abierta |
| Pistas extraterrestres | Erich von Däniken | **Rechazada** |

## La hipótesis especulativa de este proyecto

> *¿Y si algunas Líneas de Nazca, en lugar de apuntar a cuerpos
> celestes, fueran "antenas" o "receptores" geomagnéticos grabados
> en el suelo apuntando a anomalías locales del campo magnético?*

La idea está inspirada en *Steins;Gate* (Mages, 2009), donde los
campos magnéticos terrestres juegan un rol narrativo central. La
referencia es **cultural / juguetona** — no implica respaldo
científico de la trama del anime.

## ¿Qué hace exactamente esta app?

Toma dos coordenadas, calcula el azimut de la línea entre ellas
(geodesia WGS-84), calcula el norte magnético local para el año
elegido (IGRF-14) y compara ambas direcciones. El resultado es un
ángulo `[0°, 90°]` que clasifica como Fuerte / Moderada / Débil /
Nula.

## Disclaimer (importante)

**La hipótesis NO está revisada por pares.** No existe evidencia
arqueológica ni geofísica publicada que respalde la idea de Nazca
como "antenas magnéticas". La **matemática** del cálculo sí es
estándar geofísica:

- Azimut: **Vincenty inverso** sobre el elipsoide WGS-84.
- Punto medio: **Bessel esférico** (vectores cartesianos).
- Campo: **IGRF-14** (armónicos esféricos, grado 13).

El proyecto se lee como un **simulador exploratorio**, no como una
prueba científica.
